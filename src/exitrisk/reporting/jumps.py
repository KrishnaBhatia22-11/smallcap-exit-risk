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

from exitrisk.checks.affected import Affected, affected_jumps
from exitrisk.checks.after_first_run import (
    adjusted_inside,
    price_bands,
    started_cheap,
    sure_locked_jumps,
)
from exitrisk.checks.agreement import Agreement, compare
from exitrisk.checks.charts import pick_jumps, write_charts
from exitrisk.checks.evidence import (
    MatchQuality,
    Spread,
    by_month,
    by_result_group,
    by_year,
    market_by_year,
    market_extremes,
    match_quality,
    matches_in_group,
    spread,
    usable_days,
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
from exitrisk.checks.old_rules import SavedRun, VersionComparison, compare_versions
from exitrisk.checks.provenance import committed_version, first_run
from exitrisk.checks.second_method import recount
from exitrisk.clean.build_mark import check_built_with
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
FIRST_RUN = Path("reports/phase3_first_runs.json")
OLD_RUNS = {name: Path(f"reports/phase3_rules_{name}") for name in ("1.0.0", "1.1.0-rc1")}
FORBIDDEN = ("exitrisk.outcomes", "exitrisk.evaluate")
PERCENT = ("share", "luck", "return", "move", "excess")


@dataclass
class Findings:
    """Every number the report needs."""

    first: dict[str, str]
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
    versions: VersionComparison
    affected: Affected
    days: pl.DataFrame
    groups: pl.DataFrame
    group_matches: tuple[int, int, int, int]
    bands: pl.DataFrame
    adjusted: pl.DataFrame
    locked: tuple[int, int, dict[str, int]]
    started_cheap: int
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


@dataclass(frozen=True)
class Sign:
    """One condition that was written down in advance as a reason to distrust the list.

    `line` is the exact line of docs/expected_results.md. A test makes sure that none is missing.
    """

    line: str
    found: str
    went_off: bool


def warning_signs(found: Findings, rules: Definitions, settings: JumpCheckSettings) -> list[Sign]:
    """Every reason for distrust in docs/expected_results.md, with what was measured."""
    limit, spread_, gate, second = settings.distrust, found.spread, settings.gate, found.second
    problem, one_day, quiet = (
        share_of(found.doubted, name) for name in ("has_problem", "one_day", "quiet")
    )
    own, luck = own_rise_share(found, rules), found.limits.luck
    either = found.affected.either / max(found.doubted.height, 1)
    future = found.future
    only_one = len(second.only_ours) + len(second.only_theirs)
    months = (
        "The busiest 3 months hold more than 40% of the jumps, or the 10 most frequent stocks more "
        "than 10%."
    )
    enough = (
        "There are fewer than 300 train and tune jumps, or they come from fewer than 150 stocks."
    )

    def same_list(line: str, version: str) -> Sign:
        same = found.versions.same_as_first_run[version]
        return Sign(line, "the same list" if same else "another list", not same)

    return [
        Sign(
            "The second method finds other jumps, and we cannot explain why.",
            f"{only_one:,} other jumps",
            not second.agrees(1e-9),
        ),
        Sign(
            "Any answer changes when later days are cut off.",
            "[X]" if future is None else f"{len(future.changed):,} answers changed",
            future is None or bool(future.changed),
        ),
        Sign(
            "More than 10% of the jumps have a price break, a rights issue, an unadjusted demerger "
            "or a merger inside their 30 days.",
            percent(problem),
            problem > limit["problem"],
        ),
        Sign(
            "For more than 20% of the jumps, one single day gave 80% or more of the rise.",
            percent(one_day),
            one_day > limit["one_day"],
        ),
        Sign(
            "More than 10% of the jumps come after 10 or more days without a trade.",
            percent(quiet),
            quiet > limit["quiet"],
        ),
        Sign(
            months,
            f"{percent(spread_.busiest_share)} in the {settings.busiest_months} months",
            spread_.busiest_share > limit["busiest_months"],
        ),
        Sign(
            months,
            f"{percent(spread_.frequent_share)} from the {settings.frequent_stocks} stocks",
            spread_.frequent_share > limit["frequent_stocks"],
        ),
        Sign(
            "Fake limits match at least a third as often as real ones. Then locked days would be "
            "mostly noise.",
            percent(luck),
            luck >= limit["fake_limits"],
        ),
        Sign(enough, f"{spread_.jumps:,} jumps", spread_.jumps < gate.jumps),
        Sign(enough, f"{spread_.stocks:,} stocks", spread_.stocks < gate.stocks),
        Sign(
            "More than 20% of the jumps rose less than 50% themselves.",
            percent(own),
            own > limit["own_rise"],
        ),
        same_list(
            "The old rule, worked out again, does not give the list of the first run.", "1.0.0"
        ),
        Sign(
            "Any jump of the last list rose less than 50% itself.",
            f"{own_rise_count(found, rules):,} jumps",
            own_rise_count(found, rules) > 0,
        ),
        same_list(
            "The list of version 1.1.0-rc1, worked out again, does not give the list of its first "
            "run.",
            "1.1.0-rc1",
        ),
        Sign(
            "More than 5% of the jumps have a doubtful day or a demerger inside their 30 days.",
            percent(either),
            either > limit["doubtful_or_demerger"],
        ),
    ]


def own_rise_count(found: Findings, rules: Definitions) -> int:
    """How many jumps have a stock that itself rose less than the line. The rule allows none."""
    level = rules.jump.own_threshold - rules.numeric.comparison_tolerance
    return found.doubted.filter(pl.col("stock_return") < level).height


def own_rise_share(found: Findings, rules: Definitions) -> float:
    """The same as a share of all jumps."""
    return own_rise_count(found, rules) / max(found.doubted.height, 1)


def affected_count(found: Findings, name: str) -> int:
    """The number of jumps with this kind of day in their 30 days."""
    row = found.affected.groups.filter(pl.col("kind of day") == name)
    return int(row["jumps with one in their 30 days"].sum())


def distrust_table(signs: list[Sign]) -> str:
    """Show every warning sign, and whether it went off."""
    return to_markdown(
        pl.DataFrame(
            {
                "warning sign, as written in advance": [sign.line for sign in signs],
                "found": [sign.found for sign in signs],
                "result": ["**WARNING**" if sign.went_off else "fine" for sign in signs],
            }
        )
    )


def as_text(value: float, kind: str) -> str:
    """Write a guess or a result as a share, a year or a count."""
    if kind == "share":
        return percent(value)
    return f"{value:.0f}" if kind == "year" else f"{value:,.0f}"


def guess_table(
    found: Findings, rules: Definitions, guesses: dict[str, tuple[float, float]]
) -> str:
    """Put the guesses next to the results."""
    after_start = found.groups.filter(pl.col("group") != "earlier")
    cheap = int(after_start.filter(pl.col("group") == "cheap")["jumps"].sum())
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
        ("luck", "luck rate of the price limits", found.limits.luck, "share"),
        ("open_jumps", "jumps in train and tune", found.spread.jumps, "count"),
        (
            "own_rise_share",
            f"jumps whose stock rose less than {rules.jump.own_threshold:.0%} itself",
            own_rise_share(found, rules),
            "share",
        ),
        (
            "cheap_share",
            f"jumps since {rules.periods.trapped_main_from} under "
            f"Rs {rules.periods.trapped_main_min_raw_close:g}",
            cheap / max(int(after_start["jumps"].sum()), 1),
            "share",
        ),
        (
            "busiest_months_share",
            "jumps in the busiest months",
            found.spread.busiest_share,
            "share",
        ),
        ("late_share", "jumps that are seen late", share_of(found.doubted, "late"), "share"),
        (
            "doubtful_jumps",
            "jumps with a doubtful day in their 30 days",
            affected_count(found, "doubtful day"),
            "count",
        ),
        (
            "demerger_jumps",
            "jumps with a demerger in their 30 days",
            affected_count(found, "any demerger"),
            "count",
        ),
    ]
    unknown = guesses.keys() - {name for name, *_ in results}
    if unknown:
        raise ValueError(f"no result for the guesses {sorted(unknown)}")
    rows = []
    for name, text, value, kind in results:
        if name not in guesses:
            continue
        low, high = guesses[name]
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
    s, second, future, v = found.spread, found.second, found.future, found.versions
    total = v.totals.row(-1, named=True)
    first, before, _ = v.names
    last_change = v.changes[-1]
    jumps_then, jumps_before = (total[f"{name} jumps"] for name in (first, before))
    signs = warning_signs(found, rules, settings)
    lines = dict.fromkeys(sign.line for sign in signs)
    off = list(dict.fromkeys(sign.line for sign in signs if sign.went_off))
    passed = all(ok for _, ok in gate_lines(found, settings))
    clean = found.doubted.filter(~pl.any_horizontal(list(groups(settings)))).height
    lowest = rules.periods.trapped_main_min_raw_close
    main = found.rates.filter(pl.col("group") == f"Rs {lowest:g} or more")
    main_luck = percent(main["luck"][0]) if main.height else "[X]"
    tested = (
        "**Not run: [X].**"
        if future is None
        else f"We cut the data after {future.cuts:,} days and worked out {future.jump_days:,} "
        f"jumps and {future.ordinary_days:,} ordinary stock-days again. {len(future.changed):,} "
        f"answers changed."
    )
    return "\n".join(
        [
            f"**Automatic checks: {'all passed' if passed else 'NOT all passed'}.** The owner "
            "still has to look at the charts.",
            "",
            f"1. The rules, version {rules.version}, find **{s.jumps:,} jumps from {s.stocks:,} "
            f"different stocks** in train and tune, 2012 to 2021. The test period holds "
            f"{int(found.test['jumps'].sum()):,} more. They are sealed, and only their number is "
            "shown.",
            f"2. **The jump rule was changed twice after jumps had been counted, and before any "
            f"outcome was known.** Version {first} found {jumps_then:,} jumps, because "
            f"its market line ran too low: {percent(v.old_market)} per 30 days on average, against "
            f"{percent(v.new_market)} now. Version {before} found {jumps_before:,}, but "
            f"{v.left_for_own_rise:,} of them rose less than {rules.jump.own_threshold:.0%} "
            f"themselves. Now a stock must also rise that much itself. {last_change.stayed:,} "
            f"jumps of {before} stayed on the same day, {last_change.left:,} left and "
            f"{last_change.joined:,} joined.",
            f"3. **A second program**, written separately, finds {second.theirs:,} jumps, with the "
            f"dropped ones. Our list has {second.ours:,}. Only in ours: {len(second.only_ours):,}. "
            f"Only in the second: {len(second.only_theirs):,}.",
            f"4. **No look into the future.** {tested}",
            f"5. **Worked-out price limits: {found.limits.word}** for all prices together. For "
            f"every 100 one-price days that match a real limit, "
            f"{found.limits.luck * 100:.0f} match a fake one. From Rs {lowest:g} up the rate is "
            f"{main_luck}. So main trapped results use jumps from Rs {lowest:g} up, and we never "
            "show one trapped rate for all prices together.",
            f"6. **Doubtful jumps.** {s.jumps - s.after_problems:,} jumps have a problem inside "
            f"their 30 days and will stay out of the main rates. {found.affected.either:,} of them "
            f"have a doubtful day or a demerger there. "
            f"{int(found.doubted['late'].sum()):,} jumps are seen late: the stock was already in a "
            f"jump on its last traded day before. {clean:,} jumps carry no doubt mark. That does "
            "not prove that they are right.",
            f"7. **Not as much evidence as it looks.** The jumps lie in {s.months_with_jumps:,} "
            f"different months, and the busiest {settings.busiest_months} hold "
            f"{percent(s.busiest_share)} of them. Jumps of one month can share one cause, so they "
            "may not be separate pieces of evidence.",
            f"8. **Warning signs written in advance: {len(off)} of {len(lines)} went off.** "
            + " ".join(off),
            "",
            "We found out nothing about what happened after a jump. That is Phase 4.",
        ]
    )


def versions_section(found: Findings, rules: Definitions) -> str:
    """Every version of the jump rule next to the current one."""
    v = found.versions
    first, before, current = v.names
    turned = v.totals.transpose(include_header=True, header_name="count", column_names="period")
    changes = pl.DataFrame(
        [
            {
                "from": change.earlier,
                "to": change.later,
                "stayed": change.stayed,
                "left": change.left,
                "joined": change.joined,
            }
            for change in v.changes
        ]
    )
    same = ", ".join(
        f"{name}: **{'yes' if ok else 'NO'}**" for name, ok in v.same_as_first_run.items()
    )
    own = f"{rules.jump.own_threshold:.0%}"
    return "\n\n".join(
        [
            f"- **{first}** linked the middle one-day return of each day over 30 days. This market "
            f"line gave {percent(v.old_market)} per 30 days on average\n"
            f"- **{before}** takes the middle 30-day return itself: {percent(v.new_market)} on the "
            f"same {v.days:,} days. The first line was the lower one on {percent(v.old_lower)} of "
            f"them\n"
            f"- **{current}** has the same market line, and a stock must also rise {own} itself",
            f"Is each old list, worked out again, exactly the list of its first run? {same}.",
            to_markdown(turned),
            "What changed on the same stock and the same day:",
            to_markdown(changes),
            f"{v.left_for_own_rise:,} jumps of {before} rose less than {own} themselves. All of "
            "them left. A jump can also leave or join because an earlier jump of the same stock "
            "did, since that moves the 61-day wait. It can also join because now either "
            "return can end a rise, so the next jump can come sooner. A jump that left one day "
            "can be a jump on "
            "another day. We do not count how often, because looking for a later jump would use "
            "prices after a jump day.",
            "Train and tune by year:",
            table(v.years),
            "Test period, counts only:",
            table(v.test),
            "The reports, charts and check files of the older versions are unchanged in "
            "`reports/phase3_rules_1.0.0/` and `reports/phase3_rules_1.1.0-rc1/`. **The report of "
            "1.0.0 has a mistake:** it says that 0 of 5 warning signs went off. It left out the "
            "fake price limits, which did go off. The right count is 1 of 6.",
        ]
    )


def affected_section(found: Findings, rules: Definitions) -> str:
    """How many jumps the two newest exclusion rules touch."""
    wanted = rules.price_break.doubtful_days
    return "\n\n".join(
        [
            f"`{wanted.file}` lists {wanted.rows:,} days from 2012 to 2026 on which a price "
            "check found that our adjustment or our list of actions is wrong or may be wrong. Most "
            "of the evidence is weak, and that is enough here. Each one counts "
            "as a price break now. Every demerger keeps a jump out of the main results too, also "
            "one that the publisher adjusted. No price was changed, and no jump left the list.",
            to_markdown(found.affected.groups),
            f"{found.affected.either:,} different jumps have at least one of these days in their "
            "30 days. This looks at the 30 days up to the jump only. More jumps can leave in Phase "
            "4, if such a day lies in the 60 days after entry. We do not look there now.",
            "Every such jump of train and tune:",
            table(found.affected.jumps) if found.affected.jumps.height else "There is none.",
        ]
    )


def counts_section(found: Findings, rules: Definitions) -> str:
    """Jumps by period and year. The test period shows counts only."""
    dropped = found.counts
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
    all_locked, sure, only = found.locked
    by_group = ", ".join(f"{name} {only.get(name, 0):,}" for name in ("main", "cheap", "earlier"))
    lowest = rules.price_limit.low_confidence_below_rupees
    return "\n\n".join(
        [
            table(by_year(found.doubted).join(found.days, on="year", how="left")),
            "Years with fewer days are part-years, so their counts cannot be compared with the "
            f"others. 2012 starts with a warm-up. In the last year of a period the last {drop} "
            "trading days are dropped, because the outcome of a jump there could reach into the "
            f"next period. Dropped: {dropped_text}. They still start the 61-day wait.",
            "Test period, counts only. Its last year is a part-year too:",
            table(found.test.select("year", "jumps", "stocks")),
            "Heavy activity in train and tune:",
            table(kinds),
            f"Of the {all_locked:,} jumps with enough upper-locked days, {sure:,} still have "
            f"enough if days under Rs {lowest:g} are left out. "
            f"**{sum(only.values()):,} jumps count as heavy "
            f"only because of locked days under Rs {lowest:g}**, at "
            f"{rules.activity.turnover_multiple:g} times. By group for trapped "
            f"results: {by_group}.",
            f"The rule looks at the price on the jump day only. {found.started_cheap:,} main jumps "
            f"were still under Rs {rules.periods.trapped_main_min_raw_close:g} when their rise "
            "began, so some of their locked days are doubtful too.",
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
        + "\n\nBoth methods start from the same clean dataset. So this shows that the code "
        "does what the rule says. It cannot show that the prices are right, or that the rule is a "
        "good one: both programs also agreed on the old rule."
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
    unknown = found.beyond.filter(pl.col("cause") == "not explained")
    tiny = unknown.filter(pl.col("prev_close") <= settings.tiny_price).height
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
            "from the previous close. The luck rate, `luck`, is the number of days that match a "
            "fake limit divided by the number that match a real one. It is **not** the share of "
            "wrong matches: `match both` shows that many days match a real and a fake limit, and "
            "there nobody can tell the two apart.",
            "**By price:**",
            table(found.bands),
            "**All groups:**",
            table(found.rates),
            f"**Moves beyond 20%.** {found.beyond.height:,} of {found.known_days:,} trades with a "
            f"known "
            "limit closed more than 20.5% away from the previous close. A 20% limit cannot have "
            "applied "
            "there. The first cause that fits is shown:",
            table(causes),
            f"Of the moves without an explanation, {tiny:,} started from "
            f"Rs {settings.tiny_price:.2f} or less, where one price step of Rs 0.05 is 10% or "
            "more.",
            "The largest moves without an explanation:",
            table(strange),
        ]
    )


def market_section(
    result: OpenResult, found: Findings, rules: Definitions, settings: JumpCheckSettings
) -> str:
    """The return of the typical small stock."""
    days = rules.jump.return_days
    up, down = market_extremes(result.market, settings.extreme_days, days)
    march = result.market.filter(
        pl.col("date").dt.strftime("%Y-%m") == "2020-03",
        pl.col("market_period_return").is_not_null(),
    ).sort("day")
    text = "March 2020 is not in the data: [X]."
    if march.height:
        worst, last = march.sort("market_period_return").head(1), march.tail(1)
        text = (
            f"**March 2020.** Over the {days} trading days up to {worst['date'][0]} the middle "
            f"small stock returned {percent(worst['market_period_return'][0])}, the lowest value "
            f"of the month. On {last['date'][0]} it was {percent(last['market_period_return'][0])}."
            " A large fall is what we expect in the month the pandemic closed the country."
        )
    v = found.versions
    return "\n\n".join(
        [
            f"The value of a day is the middle return of its last {days} trading days.",
            table(market_by_year(result.market)),
            "The unknown days in 2012 are the warm-up: a stock needs 60 days of history, and then "
            f"{days} days of return.",
            f"The average over all known days is {percent(v.new_market)}. With the old rule it was "
            f"{percent(v.old_market)}.",
            f"Biggest rises. Listed days are at least {days} trading days apart, because days "
            "beside each other share most of their return:",
            table(up),
            "Biggest falls:",
            table(down),
            text,
        ]
    )


def false_section(found: Findings, settings: JumpCheckSettings) -> str:
    """Groups of doubtful jumps, with examples from train and tune."""
    meaning = {
        "has_problem": "The rise may be a missing adjustment and not a gain. These jumps stay out "
        "of the main rates, because a false rise would make the rates mean less.",
        "is_flagged": "A buyback is an offer by the company, which can push the price up. The "
        "rules keep these jumps in and only mark them.",
        "other_close": "The source shows another previous close than the last price we have. That "
        "points to a change of the shares that no notice explains.",
        "one_day": "One big day can be news, a relisting or a data error, and not a slow "
        "build-up. If it is an error, the jump is false.",
        "quiet": "The price is old. The jump may show weeks of news in one trade. If such stocks "
        "trade rarely afterwards too, they could raise the share of holders who cannot sell.",
        "beyond_limit": "A move that a 20% limit does not allow. It can be a real relisting or a "
        "missing "
        "adjustment.",
        "low_price": "One price step is a big move, and locked days can be accidents of rounding.",
        "early": "The stock is new here. Rises soon after a listing may differ from others, and in "
        "2012 every stock is new because the data starts there.",
        "late": "The rise had passed the line earlier, but 30 days before that the stock did not "
        "count as small: it was too cheap, too new, traded on too few days or was too much traded. "
        "So the jump day is only the "
        "day on which our rule woke up, and a buyer on that day comes late. Rule 7 names this "
        "weakness, and rule 26 says that every main result is shown with and without these jumps.",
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
    lowest = rules.periods.trapped_main_min_raw_close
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
            "**100 jumps in one hot month are not 100 separate pieces of evidence.** They can "
            "share the same news and the same mood of the market. So the real evidence is "
            f"smaller than the number of jumps, and it cannot be read from this table. The "
            f"{s.months_with_jumps:,} months are a more careful number to think with, but a rise "
            "of 30 days can cross into the next month, so even months are not fully separate. "
            "Phase 4 must show how much its rates change when whole months are left out.",
            f"**Where trapped results will belong.** `main`: from {start} on and a raw close of "
            f"Rs {lowest:g} or more on the jump day. `cheap`: the same years, under Rs {lowest:g}. "
            "`earlier`: before that date, at any price. Crash results use all three.",
            table(found.groups),
            "The 12 busiest months:",
            table(top),
            "Counts at other thresholds. These are counts only, and no reason to change the rule:",
            table(found.sensitivity),
        ]
    )


def match_section(found: Findings, rules: Definitions) -> str:
    """The comparison group."""
    q = found.quality
    with_match, still, pairs, kept = found.group_matches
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
            f"**Matches for the main trapped results.** A match counts there only if its own raw "
            f"close on the jump day is Rs {rules.periods.trapped_main_min_raw_close:g} or more. "
            f"Of {with_match:,} main jumps with a match, {still:,} keep at least one, and "
            f"{kept:,} of {pairs:,} matches count.",
            "Two alike values do not make two alike stocks. The rule does not look at the kind of "
            "business, the size of the company or earlier rises.",
        ]
    )


def later_section(found: Findings, settings: JumpCheckSettings) -> str:
    """A check that nobody planned. It came up when the first results were read."""
    return "\n\n".join(
        [
            "This check was not planned before the first run. A wrong adjustment for a split would "
            f"look like a jump. These jumps have an adjustment above "
            f"{settings.large_adjustment:.0%} inside their 30 days. The last column is the largest "
            "one-day move left after the adjustment. Near 20% or less is normal.",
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
        f"`{found.commit}`. The first run with this version used commit "
        f"`{found.first['commit']}` and started at {found.first['started_utc']}. The rules were "
        "changed after the first jump counts had been seen, and before any outcome was calculated.",
        "## Summary",
        summary(found, rules, settings),
        "## Our guesses against the results",
        "**Guesses for this version**, written before the first run of its release candidate "
        "1.1.0-rc2:",
        guess_table(found, rules, settings.last_guesses),
        "**Guesses for version 1.1.0-rc1**, against the results of today. The one for train and "
        "tune together was not a real guess: an extra check had already counted 3,634.",
        guess_table(found, rules, settings.new_guesses),
        "**The first guesses**, written before any jump had been counted. They were made for "
        "version 1.0.0:",
        guess_table(found, rules, settings.guesses),
        "## Gate",
        gate,
        "## Warning signs",
        "The last three were written before the first run of 1.1.0-rc2, the two before them before "
        "the first run of 1.1.0-rc1, and all others before the very first run.",
        distrust_table(warning_signs(found, rules, settings)),
        "The line about a price break, a rights issue, an unadjusted demerger or a merger was "
        "written when an adjusted demerger did not count as a problem. It counts now, so the share "
        "holds adjusted ones too.",
        "## The three versions side by side",
        versions_section(found, rules),
        "## Doubtful days and demergers",
        affected_section(found, rules),
        "## 1. Jumps by period and year",
        counts_section(found, rules),
        "## 2. The second method",
        second_section(found),
        "## 3. The future test",
        future_section(found),
        "## 4. Price limits",
        limits_section(found, settings),
        "## 5. Market return",
        market_section(result, found, rules, settings),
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
        "## 11. A question added after the first run",
        later_section(found, settings),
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
    names = write_charts(picked, result.table, CHARTS, rules, commit)
    typer.echo(f"drew {len(names)} charts")
    future = None
    if with_future:
        panel = result.table.select(NEEDED)
        future = future_test(
            panel, events, result, rules, settings.future_samples, settings.seed, typer.echo
        )
    periods = period_table(open_calendar, rules)
    test = pl.read_parquet(folder / f"{TEST_COUNTS}.parquet")
    saved = [
        SavedRun(
            name,
            pl.read_csv(place / "counts.csv"),
            (place / "jump_list.sha256").read_text(encoding="utf-8").split()[0],
        )
        for name, place in OLD_RUNS.items()
    ]
    doubtful = pl.read_parquet(data_dir / "doubtful_days.parquet").filter(pl.col("date") <= until)
    return Findings(
        first=first_run(FIRST_RUN, commit, rules.version),
        commit=commit,
        counts=result.dropped.group_by("period").len("dropped").sort("period", descending=False),
        test=test,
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
        versions=compare_versions(
            result.table, result.jumps, periods, test, saved, rules.version, rules
        ),
        affected=affected_jumps(result.jumps, events, doubtful, rules),
        days=usable_days(open_calendar, periods, rules),
        groups=by_result_group(result.jumps),
        group_matches=matches_in_group(result.jumps, result.matches, result.table, rules),
        bands=price_bands(moves, rules, settings),
        adjusted=adjusted_inside(
            result.jumps, result.table, actions, rules, settings.large_adjustment
        ),
        locked=sure_locked_jumps(result.jumps, rules),
        started_cheap=started_cheap(result.jumps, result.table, rules),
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
    """Find the jumps, check them, and write the report."""
    commit = committed_version()
    settings, rules = load_data_config(CONFIG_PATH).jumps, load_definitions()
    check_built_with(data_dir, rules)
    folder = data_dir / "jumps"
    first_run(FIRST_RUN, commit, rules.version)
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
