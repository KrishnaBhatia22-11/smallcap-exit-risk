"""The `jumps` command: find the jumps, try to prove them wrong, and write the report.

Every number in the report is counted here. The report holds nothing that happened after a jump, and
of the test period only its number of jumps and of different stocks.
"""

import hashlib
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import polars as pl
import typer

from exitrisk.checks.after_first_run import (
    MarketLine,
    adjusted_inside,
    market_line,
    price_bands,
    sure_locked_jumps,
)
from exitrisk.checks.agreement import Agreement, compare
from exitrisk.checks.charts import pick_jumps, write_charts
from exitrisk.checks.evidence import (
    MatchQuality,
    Spread,
    by_month,
    by_year,
    market_by_year,
    market_extremes,
    match_quality,
    spread,
)
from exitrisk.checks.false_jumps import add_doubts, group_counts, groups, reasons
from exitrisk.checks.future import FutureTest, future_test
from exitrisk.checks.limits import (
    Verdict,
    all_groups,
    beyond_the_limit,
    bunching,
    daily_moves,
    verdict,
)
from exitrisk.checks.provenance import committed_version, first_run
from exitrisk.checks.second_method import recount
from exitrisk.config import DEFINITIONS_PATH, Definitions, load_definitions
from exitrisk.ingest.download import JumpCheckSettings, load_data_config
from exitrisk.ingest.markdown import to_markdown
from exitrisk.jumps.build import (
    NEEDED,
    TEST_COUNTS,
    OpenResult,
    build_jumps,
    heavy_name,
    last_open_date,
)
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import jump_period, period_table

CONFIG_PATH = Path("config/data.yaml")
REPORT = Path("reports/phase3_jumps.md")
CHARTS = Path("reports/phase3_charts")
MANUAL = Path("reports/phase3_manual_check.csv")
FIRST_RUN = Path("reports/phase3_first_run.json")
FORBIDDEN = ("exitrisk.outcomes", "exitrisk.evaluate")
PERCENT = ("share", "luck", "return", "move", "excess")


@dataclass
class Findings:
    """Every number the report needs."""

    first_commit: str
    commit: str
    counts: pl.DataFrame
    test: pl.DataFrame
    doubted: pl.DataFrame
    second: Agreement
    future: FutureTest | None
    builds_match: bool
    files: int
    bunch: pl.DataFrame
    fake_bunch: pl.DataFrame
    rates: pl.DataFrame
    limits: Verdict
    beyond: pl.DataFrame
    known_days: int
    spread: Spread
    sensitivity: pl.DataFrame
    quality: MatchQuality
    line: MarketLine
    bands: pl.DataFrame
    adjusted: pl.DataFrame
    locked: tuple[int, int]
    charts: list[str]
    sampled: pl.DataFrame


def percent(value: float | None, digits: int = 1) -> str:
    """Write a share as a percentage. A missing one is [X], never 0."""
    return "[X]" if value is None else f"{value:.{digits}%}"


def share_of(rows: pl.DataFrame, column: str) -> float:
    """The share of rows for which a column is true. Unknown counts as not true."""
    return int(rows[column].fill_null(False).sum()) / max(rows.height, 1)


def table(rows: pl.DataFrame) -> str:
    """Write a table. Shares become percentages, and years stay plain."""
    shown = []
    for name in rows.columns:
        column = pl.col(name)
        if name == "year":
            shown.append(column.cast(pl.String))
        elif rows.schema[name].is_float() and any(word in name for word in PERCENT):
            shown.append((column * 100).round(1).cast(pl.String).add("%").alias(name))
        elif rows.schema[name].is_float():
            shown.append(column.round(2))
        else:
            shown.append(column)
    return to_markdown(rows.select(shown))


def hashes(folder: Path) -> dict[str, str]:
    """The checksum of every file in a folder."""
    return {
        file.name: hashlib.sha256(file.read_bytes()).hexdigest()
        for file in sorted(folder.iterdir())
    }


def sensitivity_counts(
    result: OpenResult, calendar: pl.DataFrame, rules: Definitions
) -> pl.DataFrame:
    """Count usable train and tune jumps for each threshold. Counts only."""
    periods = period_table(calendar, rules)
    rows = []
    for level in rules.sensitivity.excess_threshold:
        found = jumps_in(result.table, rules, level)
        kept = [day for day in found["day"].to_list() if jump_period(day, periods)[1]]
        rows.append({"jump threshold": f"{level:.2f}", "train and tune jumps": len(kept)})
    return pl.DataFrame(rows)


def write_manual(picked: pl.DataFrame, settings: JumpCheckSettings, path: Path) -> str:
    """Write the owner's list once. It is never overwritten, because it may hold notes."""
    if path.exists():
        return f"kept {path.as_posix()}, which may hold your notes"
    rows = [
        {
            "symbol": row["symbol"],
            "start_date": row["start_date"],
            "jump_date": row["date"],
            "stock_return": round(row["stock_return"], 4),
            "market_return": round(row["market_period_return"], 4),
            "excess_return": round(row["excess_return"], 4),
            "reason_to_doubt": reasons(row, settings),
            "my_result": None,
            "my_notes": None,
        }
        for row in picked.iter_rows(named=True)
    ]
    pl.DataFrame(rows).write_csv(path, line_terminator="\n")
    return f"wrote {path.as_posix()}"


def outcome_modules() -> list[str]:
    """Names of loaded modules that work out what happened after a jump. This must be empty."""
    return [name for name in sys.modules if name.startswith(FORBIDDEN)]


def gate_lines(found: Findings, settings: JumpCheckSettings) -> list[tuple[str, bool]]:
    """Every condition of the gate that code can check."""
    gate, spread_ = settings.gate, found.spread
    years = (
        by_year(found.doubted)
        .group_by("year")
        .agg(pl.col("jumps").sum())
        .filter(pl.col("jumps") >= gate.jumps_in_a_year)
        .height
    )
    future = found.future
    return [
        (
            f"at least {gate.jumps} train and tune jumps: {spread_.jumps:,}",
            spread_.jumps >= gate.jumps,
        ),
        (f"from at least {gate.stocks} stocks: {spread_.stocks:,}", spread_.stocks >= gate.stocks),
        (
            f"at least {gate.years} years with {gate.jumps_in_a_year} or more jumps: {years}",
            years >= gate.years,
        ),
        ("the second method agrees", found.second.agrees(1e-9)),
        ("the future test passes", future is not None and not future.changed),
        ("two builds are identical", found.builds_match),
        ("no code for outcomes was loaded", not outcome_modules()),
    ]


def distrust_table(found: Findings, settings: JumpCheckSettings) -> pl.DataFrame:
    """Compare the shares with the limits that were written down before the first run."""
    share = {name: share_of(found.doubted, name) for name in ("has_problem", "one_day", "quiet")}
    measured = {
        "problem": ("a problem inside the 30 days", share["has_problem"]),
        "one_day": ("one day gave most of the rise", share["one_day"]),
        "quiet": ("many days without a trade", share["quiet"]),
        "busiest_months": (
            f"in the busiest {settings.busiest_months} months",
            found.spread.busiest_share,
        ),
        "frequent_stocks": (
            f"from the {settings.frequent_stocks} most frequent stocks",
            found.spread.frequent_share,
        ),
    }
    return pl.DataFrame(
        [
            {
                "warning sign": measured[name][0],
                "share of jumps": measured[name][1],
                "largest share allowed": limit,
                "result": "WARNING" if measured[name][1] > limit else "fine",
            }
            for name, limit in settings.distrust.items()
        ]
    )


def as_text(value: float, kind: str) -> str:
    """Write a guess or a result as a share, a year or a count."""
    if kind == "share":
        return percent(value)
    return f"{value:.0f}" if kind == "year" else f"{value:,.0f}"


def guess_table(found: Findings, rules: Definitions, settings: JumpCheckSettings) -> str:
    """Put the guesses next to the results."""
    per_period = dict(found.doubted.group_by("period").len().iter_rows())
    matched = 1 - int(found.quality.counts.filter(pl.col("matches") == "0")["jumps"].sum()) / max(
        found.spread.jumps, 1
    )
    years = by_year(found.doubted).group_by("year").agg(pl.col("jumps").sum())
    everything = found.rates.filter(pl.col("group") == "all days").row(0, named=True)
    heavy = share_of(found.doubted, heavy_name(rules.activity.turnover_multiple))
    results: list[tuple[str, str, float, str]] = [
        ("train_jumps", "jumps in train", per_period.get("train", 0), "count"),
        ("tune_jumps", "jumps in tune", per_period.get("tune", 0), "count"),
        ("test_jumps", "jumps in test", int(found.test["jumps"].sum()), "count"),
        ("open_stocks", "different stocks in train and tune", found.spread.stocks, "count"),
        (
            "busiest_year",
            "busiest year of train and tune",
            years.sort(["jumps", "year"], descending=[True, False])["year"][0],
            "year",
        ),
        (
            "heavy_share",
            f"heavy activity at {rules.activity.turnover_multiple:g} times",
            heavy,
            "share",
        ),
        ("matched_share", "jumps with at least one match", matched, "share"),
        (
            "real_match_share",
            "one-price days that match a limit",
            everything["real share"],
            "share",
        ),
        ("luck", "limit matches that are only luck", found.limits.luck, "share"),
    ]
    rows = []
    for name, text, value, kind in results:
        low, high = settings.guesses[name]
        guess = (
            as_text(low, kind) if low == high else f"{as_text(low, kind)} to {as_text(high, kind)}"
        )
        hit = "right" if low <= value <= high else "too high" if value < low else "too low"
        rows.append(
            {"question": text, "our guess": guess, "found": as_text(value, kind), "guess was": hit}
        )
    return to_markdown(pl.DataFrame(rows))


def summary(found: Findings, rules: Definitions, settings: JumpCheckSettings) -> str:
    """The first page, in simple words."""
    s, second, future = found.spread, found.second, found.future
    warnings = distrust_table(found, settings).filter(pl.col("result") == "WARNING")
    passed = all(ok for _, ok in gate_lines(found, settings))
    clean = found.doubted.filter(~pl.any_horizontal(list(groups(settings)))).height
    tested = (
        "**Not run: [X].**"
        if future is None
        else f"We cut the data after {future.cuts:,} days and worked out {future.jump_days:,} "
        f"jumps and "
        f"{future.ordinary_days:,} ordinary stock-days again. {len(future.changed):,} answers "
        f"changed."
    )
    return "\n".join(
        [
            f"**Automatic checks: {'all passed' if passed else 'NOT all passed'}.** The owner "
            f"still has "
            "to look at the charts and to do the price check.",
            "",
            f"1. The locked rule finds **{s.jumps:,} jumps from {s.stocks:,} different stocks** "
            f"in train "
            f"and tune, 2012 to 2021. The test period holds {int(found.test['jumps'].sum()):,} "
            f"more. "
            "They are sealed, and only their number is shown.",
            f"2. **A second program**, written separately, finds {second.theirs:,} jumps. Only in "
            f"the "
            f"first list: {len(second.only_ours):,}. Only in the second: "
            f"{len(second.only_theirs):,}.",
            f"3. **No look into the future.** {tested}",
            f"4. **Worked-out price limits: {found.limits.word}.** Fake limits match "
            f"{percent(found.limits.luck)} as often as real ones. In the worst group, "
            f"{found.limits.worst_group}, it is {percent(found.limits.worst_luck)}.",
            f"5. **Doubtful jumps.** {s.jumps - s.after_problems:,} jumps have a problem inside "
            f"their 30 "
            f"days and will stay out of the main rates. {clean:,} jumps carry no doubt mark at "
            f"all.",
            f"6. **Not as much evidence as it looks.** The busiest {settings.busiest_months} "
            f"months hold "
            f"{percent(s.busiest_share)} of the jumps. 100 jumps in one hot month are not 100 "
            f"separate "
            "pieces of evidence: one wave of the market moved them together.",
            f"7. **Warning signs set in advance: {warnings.height} of {len(settings.distrust)} "
            f"went off.**"
            + (
                ""
                if not warnings.height
                else " " + "; ".join(warnings["warning sign"].to_list()) + "."
            ),
            "",
            "We found out nothing about what happened after a jump. That is Phase 4.",
        ]
    )


def counts_section(found: Findings, rules: Definitions) -> str:
    """Jumps by period and year. The test period shows counts only."""
    dropped = found.counts
    test_dropped = int(found.test["dropped_at_the_end"][0]) if found.test.height else 0
    drop = rules.periods.drop_last_days
    dropped_text = ", ".join(f"{name} {number:,}" for name, number in dropped.iter_rows())
    heavy = [heavy_name(multiple) for multiple in rules.activity.report_multiples]
    kinds = pl.DataFrame(
        [
            {
                "kind": text,
                "jumps": int(found.doubted[column].fill_null(False).sum()),
                "share": share_of(found.doubted, column),
                "unknown": found.doubted[column].null_count(),
            }
            for column, text in [
                *((name, f"heavy activity at {name[6:-1]} times") for name in heavy),
                (
                    "heavy_by_locked_days",
                    f"{rules.activity.upper_locked_days} or more upper-locked days",
                ),
            ]
        ]
    )
    return "\n\n".join(
        [
            table(by_year(found.doubted)),
            "Test period, counts only:",
            table(found.test.select("year", "jumps", "stocks")),
            f"Jumps in the last {drop} trading days of a period are dropped, because their "
            f"outcome could "
            f"reach into the next period. Dropped: {dropped_text}, test {test_dropped:,}. They "
            f"still "
            "start the 61-day wait.",
            "Heavy activity in train and tune:",
            table(kinds),
        ]
    )


def second_section(found: Findings) -> str:
    """The second method."""
    s = found.second
    return (
        "`checks/second_method.py` uses pyarrow and plain Python. It imports nothing from the "
        "project, "
        "and a test makes sure of that. It includes the dropped jumps.\n\n"
        + to_markdown(
            pl.DataFrame(
                {
                    "question": [
                        "jumps in our list",
                        "jumps in the second list",
                        "only in ours",
                        "only in the second",
                        "different dates",
                        "largest difference in the excess return",
                        "market days compared",
                        "days known in only one of them",
                        "days with another number of stocks",
                        "largest difference in the market return",
                    ],
                    "answer": [
                        f"{s.ours:,}",
                        f"{s.theirs:,}",
                        f"{len(s.only_ours):,}",
                        f"{len(s.only_theirs):,}",
                        f"{s.wrong_dates:,}",
                        f"{s.largest_excess_gap:.1e}",
                        f"{s.market_days:,}",
                        f"{s.market_days_unknown_in_one:,}",
                        f"{s.different_stock_counts:,}",
                        f"{s.largest_market_gap:.1e}",
                    ],
                }
            )
        )
        + "\n\nBoth methods start from the same clean dataset. So this proves the rule, not the "
        "prices."
    )


def future_section(found: Findings) -> str:
    """The future test and what it cannot see."""
    f = found.future
    if f is None:
        return "Not run: [X]."
    return (
        f"With a fixed seed we took {f.jump_days:,} jumps and {f.ordinary_days:,} days on which a "
        f"stock "
        f"could have jumped but did not. For each of the {f.cuts:,} different days we cut the "
        f"whole "
        "dataset after that day and worked everything out again: small, market return, excess "
        "return, "
        "locked days, activity, problems, matches and the jump itself.\n\n"
        f"- answers that changed: **{len(f.changed):,}**\n"
        f"- largest difference in any number: {f.largest_gap:.1e}\n\n"
        "**What this cannot test.** The publisher filled in some values later, and they already "
        "sit in "
        "the rows before the cut:\n\n"
        "- the adjustment factors. Only ratios of prices are used, so a later split does not "
        "matter, but "
        "a factor that was corrected later would\n"
        "- the top-500 lists, if they were made or corrected later\n"
        "- prices that were corrected later\n"
        "- the link between old and new names. It has its own future test in Phase 2"
    )


def limits_section(found: Findings, settings: JumpCheckSettings) -> str:
    """Everything about the worked-out price limits."""
    causes = (
        found.beyond.group_by("cause")
        .agg(
            pl.len().cast(pl.Int64).alias("days"),
            (pl.col("move") > 0).sum().cast(pl.Int64).alias("up"),
            (pl.col("move") < 0).sum().cast(pl.Int64).alias("down"),
        )
        .sort(["days", "cause"], descending=[True, False])
    )
    strange = (
        found.beyond.filter(pl.col("cause") == "not explained")
        .sort(pl.col("move").abs(), descending=True)
        .head(settings.examples)
        .drop("stock_id", "day", "cause")
    )
    return "\n\n".join(
        [
            f"**Verdict: {found.limits.word}.** The words were fixed before the first run. Strong "
            f"means "
            f"that luck is at most {settings.strong_luck:.0%} in every group with "
            f"{settings.min_group_matches} or more matches. Weak means more than "
            f"{settings.weak_luck:.0%} for all days together.",
            "**Do moves bunch at the limits?** How many closes sit within 0.1 points of a level, "
            "against "
            "the number that the moves beside it would suggest. 1 means nothing special.",
            table(found.bunch),
            "The same for fake limits. These should be near 1:",
            table(found.fake_bunch),
            "**Real against fake.** A one-price day has the same high and low, and closed away "
            "from the "
            "previous close. `luck` is the number of fake matches divided by the number of real "
            "ones.",
            table(found.rates),
            f"**Moves beyond 20%.** {found.beyond.height:,} of {found.known_days:,} trades with a "
            f"known "
            "limit closed more than 20.5% away from the previous close. A 20% limit cannot have "
            "applied "
            "there. The first cause that fits is shown:",
            table(causes),
            "The largest moves without an explanation:",
            table(strange),
        ]
    )


def market_section(result: OpenResult, settings: JumpCheckSettings) -> str:
    """The return of the typical small stock."""
    up, down = market_extremes(result.market, settings.extreme_days)
    crash = result.market.filter(pl.col("date").dt.strftime("%Y-%m") == "2020-03")
    march = crash.select(pl.col("market_return").log1p().sum().exp() - 1).item()
    worst = crash.sort("market_return").head(1)
    text = "March 2020 is not in the data: [X]."
    if crash.height:
        text = (
            f"**March 2020.** The typical small stock lost {percent(-march)} in the month. The "
            f"worst day "
            f"was {worst['date'][0]} with {percent(worst['market_return'][0])}. Falls of the whole "
            "market are what we expect in the month the pandemic closed the country."
        )
    return "\n\n".join(
        [
            table(market_by_year(result.market)),
            "The unknown days at the start of 2012 are the warm-up: no stock has 60 days of "
            "history yet.",
            "Five biggest rises:",
            table(up),
            "Five biggest falls:",
            table(down),
            text,
        ]
    )


def false_section(found: Findings, settings: JumpCheckSettings) -> str:
    """Groups of doubtful jumps, with examples from train and tune."""
    meaning = {
        "has_problem": "The rise may be a missing adjustment and not a gain. These jumps stay out "
        "of the "
        "main rates. If we kept them, false rises could be followed by anything, and the rates "
        "would "
        "mean less.",
        "one_day": "One big day is often news, a relisting or a data error, and not a slow "
        "build-up. "
        "Nobody could buy during such a rise.",
        "quiet": "The price is old. The jump may show weeks of news in one trade, and selling is "
        "hard "
        "anyway. These jumps can raise the share of holders who cannot sell.",
        "beyond_limit": "A move that a 20% limit does not allow. It can be a real relisting or a "
        "missing "
        "adjustment.",
        "low_price": "One price step is a big move, and locked days can be accidents of rounding.",
        "early": "The stock is new here. Early rises after a listing are special, and in 2012 "
        "every "
        "stock is new because the data starts there.",
    }
    columns = ["symbol", "start_date", "date", "stock_return", "excess_return", "one_day_share"]
    shown = [*columns, "no_trade_days", "last_raw_close"]
    parts = [
        table(group_counts(found.doubted, settings).select("group", "jumps", "share", "stocks"))
    ]
    parts.append("One jump can be in several groups. No jump was removed.")
    for column, text in groups(settings).items():
        some = (
            found.doubted.filter(pl.col(column))
            .sort(["excess_return", "stock_id"], descending=[True, False])
            .head(settings.examples)
            .select(shown)
        )
        parts += [f"**{text[0].upper()}{text[1:]}.** {meaning[column]}", table(some)]
    kinds = [
        name for name in found.doubted.columns if name.startswith("has_") and name != "has_problem"
    ]
    parts.append("Problems inside the 30 days, by kind. A jump can have more than one:")
    parts.append(
        to_markdown(
            pl.DataFrame(
                {
                    "problem": [name[4:].replace("_", " ") for name in kinds],
                    "jumps": [int(found.doubted[name].sum()) for name in kinds],
                }
            )
        )
    )
    largest = found.doubted.sort(["excess_return", "stock_id"], descending=[True, False]).head(
        settings.largest
    )
    flags = pl.Series("marks", [reasons(row, settings) for row in largest.iter_rows(named=True)])
    parts += [
        f"**The {settings.largest} largest jumps:**",
        table(
            largest.select("symbol", "date", "stock_return", "excess_return").with_columns(flags)
        ),
    ]
    return "\n\n".join(parts)


def evidence_section(found: Findings, rules: Definitions, settings: JumpCheckSettings) -> str:
    """How much the jumps really tell us."""
    s = found.spread
    months = ", ".join(f"{month} ({number:,})" for month, number in s.busiest)
    stocks = ", ".join(f"{name} ({number:,})" for name, number in s.frequent)
    start = rules.periods.trapped_main_from
    top = by_month(found.doubted).head(12)
    return "\n\n".join(
        [
            f"- jumps: {s.jumps:,} from {s.stocks:,} stocks, in {s.months_with_jumps:,} different "
            f"months\n"
            f"- busiest {settings.busiest_months} months: {months}. Together "
            f"{percent(s.busiest_share)}\n"
            f"- most frequent {settings.frequent_stocks} stocks: {stocks}. Together "
            f"{percent(s.frequent_share)}\n"
            f"- left after the problems in the 30 days: {s.after_problems:,} jumps from "
            f"{s.after_problems_stocks:,} stocks\n"
            f"- from {start} on, when the main trapped results start: {s.since_trapped_start:,} "
            f"jumps, "
            f"{s.since_trapped_start_clean:,} without a problem",
            "**100 jumps in one hot month are not 100 separate pieces of evidence.** They share "
            "the same "
            "news and the same buyers. If the market then falls, they fall together. So the real "
            f"amount of evidence lies closer to the number of separate months "
            f"({s.months_with_jumps:,}) "
            "than to the number of jumps. Phase 4 must show how much its rates change when whole "
            "months "
            "are left out.",
            "The 12 busiest months:",
            table(top),
            "Counts at other thresholds. These are counts only, and no reason to change the rule:",
            table(found.sensitivity),
        ]
    )


def match_section(found: Findings, rules: Definitions) -> str:
    """The comparison group."""
    q = found.quality
    shares = q.counts.with_columns(share=pl.col("jumps") / max(found.spread.jumps, 1))
    return "\n\n".join(
        [
            table(shares.select("matches", "jumps", "share", *q.counts.columns[2:])),
            f"On a middle jump day, {q.candidates_per_jump:,.0f} stocks could be a match before "
            f"turnover "
            "and price are compared.",
            f"How alike are they? 1 means equal, and the rule allows "
            f"{1 / rules.comparison.max_factor:g} "
            f"to {rules.comparison.max_factor:g}:",
            table(q.ratios),
            "Jumps without any match:",
            table(q.without),
            "Two alike values do not make two alike stocks. The rule does not look at the kind of "
            "business, the size of the company or earlier rises.",
        ]
    )


def later_section(found: Findings, rules: Definitions, settings: JumpCheckSettings) -> str:
    """Questions that nobody planned. They came up when the first results were read."""
    line, level = found.line, rules.jump.excess_threshold
    unknown = found.beyond.filter(pl.col("cause") == "not explained")
    tiny = unknown.filter(pl.col("prev_close") <= settings.tiny_price).height
    all_locked, sure = found.locked
    return "\n\n".join(
        [
            "These checks were not planned. They came up when the first results were read. They "
            "change no rule and no jump.",
            f"**A. The market line runs too low.** The rule links the middle return of each day. "
            f"Over {rules.jump.return_days} days this gives {percent(line.linked)} on average. The "
            f"middle {rules.jump.return_days}-day return of the same kind of stocks was "
            f"{percent(line.direct)}. The linked line was the lower one on "
            f"{percent(line.linked_too_low)} of {line.days:,} days. Why: on most days a few stocks "
            "rise a lot and many fall a little. The middle stock of each day misses the big rises, "
            "and linking adds up that miss. So the yearly returns in section 5 are not what an "
            "owner of small stocks earned.",
            to_markdown(
                pl.DataFrame(
                    {
                        "question": [
                            "jumps with the locked rule",
                            "of these, the stock itself rose less than " + percent(level, 0),
                            "jumps if the middle 30-day return were used",
                            "same stock and same day in both",
                        ],
                        "train and tune jumps": [
                            f"{line.jumps:,}",
                            f"{line.own_rise_below:,}",
                            f"{line.jumps_direct:,}",
                            f"{line.in_both:,}",
                        ],
                    }
                )
            ),
            "The rule is unchanged. It is locked, and a change is the owner's decision. See "
            "`docs/open_decisions.md`.",
            "**B. Where the lucky limit matches come from.** The same test as in section 4, split "
            "finer by price. This split was chosen after the first run, so it does not change the "
            "verdict.",
            table(found.bands),
            f"Of the {unknown.height:,} moves beyond 20% without an explanation, {tiny:,} started "
            f"from Rs {settings.tiny_price:.2f} or less, where one price step of Rs 0.05 is 10% or "
            "more.",
            f"**C. Jumps that count as heavy because of locked days.** {all_locked:,} jumps have "
            f"{rules.activity.upper_locked_days} or more upper-locked days. {sure:,} still have "
            f"them if days under Rs {rules.price_limit.low_confidence_below_rupees:g} are left "
            "out.",
            f"**D. Large adjustments inside the 30 days.** A wrong adjustment for a split would "
            f"look like a jump. These jumps have an adjustment above "
            f"{settings.large_adjustment:.0%}. The last column is the largest one-day move left "
            "after the adjustment. Near 20% or less is normal.",
            table(found.adjusted),
        ]
    )


def build_report(
    found: Findings, result: OpenResult, rules: Definitions, settings: JumpCheckSettings
) -> str:
    """Put the report together."""
    gate = "\n".join(
        f"- {'yes' if ok else '**NO**'}: {text}" for text, ok in gate_lines(found, settings)
    )
    charts = "\n".join(
        f"- [{name[:-4].replace('_', ', ')}](phase3_charts/{name})" for name in found.charts
    )
    parts = [
        "# Phase 3: can we trust the list of jumps?",
        f"Made by `uv run exitrisk jumps` with rules version {rules.version}. Code commit "
        f"`{found.commit}`. The first run on real data used commit `{found.first_commit}`, so the "
        f"method "
        "was in Git before any jump was seen.",
        "## Summary",
        summary(found, rules, settings),
        "## Our guesses against the results",
        guess_table(found, rules, settings),
        "## Gate",
        gate,
        "## Warning signs",
        "The limits were written down before the first run.",
        table(distrust_table(found, settings)),
        "## 1. Jumps by period and year",
        counts_section(found, rules),
        "## 2. The second method",
        second_section(found),
        "## 3. The future test",
        future_section(found),
        "## 4. Price limits",
        limits_section(found, settings),
        "## 5. Market return",
        market_section(result, settings),
        "## 6. Hunt for false jumps",
        false_section(found, settings),
        "## 7. Are there really enough?",
        evidence_section(found, rules, settings),
        "## 8. Comparison group",
        match_section(found, rules),
        "## 9. Two builds",
        f"The {found.files} result files were built twice. Identical: "
        f"**{'yes' if found.builds_match else 'NO'}**.",
        "## 10. Charts for the owner",
        "Ten train jumps, picked at random with a fixed seed. Each chart ends on the jump day. "
        "They are "
        "**not checked yet**: that is the owner's job, in `phase3_manual_check.csv`.",
        charts,
        "## 11. Questions added after the first run",
        later_section(found, rules, settings),
    ]
    return "\n\n".join(parts) + "\n"


def investigate(
    result: OpenResult,
    data_dir: Path,
    folder: Path,
    rules: Definitions,
    settings: JumpCheckSettings,
    commit: str,
    with_future: bool,
) -> Findings:
    """Run every check. The second build is compared and deleted."""
    metadata = {"code_commit": commit, "rules_version": rules.version}
    again = folder.with_name(folder.name + "_again")
    build_jumps(data_dir, again, rules, metadata)
    first, second_build = hashes(folder), hashes(again)
    shutil.rmtree(again)
    typer.echo(f"built twice, identical: {first == second_build}")

    calendar = pl.read_parquet(data_dir / "calendar.parquet").select("date", "day")
    until = last_open_date(calendar, rules)
    open_calendar = calendar.filter(pl.col("date") <= until)
    events = pl.read_parquet(data_dir / "events.parquet").filter(pl.col("date") <= until)
    actions = pl.read_parquet(data_dir / "actions.parquet").filter(
        pl.col("effective_date") <= until
    )
    files = [
        file
        for file in (data_dir / "panel").glob("panel_*.parquet")
        if int(file.stem[-4:]) <= until.year
    ]
    second = compare(result.every_jump, result.market, recount(files, DEFINITIONS_PATH, until))
    typer.echo(f"second method agrees: {second.agrees(1e-9)}")

    moves = daily_moves(result.table, rules)
    rates = all_groups(moves, rules, settings)
    doubted = add_doubts(result.jumps, result.table, rules, settings)
    picked = pick_jumps(doubted, settings.charts, settings.seed)
    names = write_charts(picked, result.table, result.market, CHARTS, rules, commit)
    typer.echo(f"drew {len(names)} charts")
    future = None
    if with_future:
        panel = result.table.select(NEEDED)
        future = future_test(
            panel, events, result, rules, settings.future_samples, settings.seed, typer.echo
        )
    return Findings(
        first_commit=first_run(FIRST_RUN, commit),
        commit=commit,
        counts=result.dropped.group_by("period").len("dropped").sort("period", descending=False),
        test=pl.read_parquet(folder / f"{TEST_COUNTS}.parquet"),
        doubted=doubted,
        second=second,
        future=future,
        builds_match=first == second_build,
        files=len(first),
        bunch=bunching(moves, rules.price_limit.levels, settings),
        fake_bunch=bunching(moves, settings.fake_levels, settings),
        rates=rates,
        limits=verdict(rates, settings),
        beyond=beyond_the_limit(moves, actions, open_calendar, rules, settings),
        known_days=moves.height,
        spread=spread(doubted, rules, settings),
        sensitivity=sensitivity_counts(result, open_calendar, rules),
        quality=match_quality(result.jumps, result.every_jump, result.matches, result.table, rules),
        line=market_line(result.table, open_calendar, rules),
        bands=price_bands(moves, rules, settings),
        adjusted=adjusted_inside(
            result.jumps, result.table, actions, rules, settings.large_adjustment
        ),
        locked=sure_locked_jumps(result.jumps, result.table, rules),
        charts=names,
        sampled=picked,
    )


def jumps(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
    future: Annotated[
        bool, typer.Option(help="Also cut the data after each sampled day. This takes long.")
    ] = True,
) -> None:
    """Find the jumps with the locked rule, check them, and write the report."""
    commit = committed_version()
    settings, rules = load_data_config(CONFIG_PATH).jumps, load_definitions()
    folder = data_dir / "jumps"
    first_run(FIRST_RUN, commit)
    metadata = {"code_commit": commit, "rules_version": rules.version}
    result = build_jumps(data_dir, folder, rules, metadata)
    typer.echo(f"found {result.jumps.height:,} train and tune jumps; the test period is sealed")
    found = investigate(result, data_dir, folder, rules, settings, commit, future)
    REPORT.write_text(build_report(found, result, rules, settings), encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()}")
    typer.echo(write_manual(found.sampled, settings, MANUAL))
    if not all(ok for _, ok in gate_lines(found, settings)):
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
