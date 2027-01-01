"""The `review-checks` command: answers to two outside reviews, which came after the results.

They go under "Added later" and never replace the main result. The plan is in docs/plan_phase5b.md.
It uses train and tune only, from the copy of the data that ends with 2021.
"""

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.provenance import committed_version, first_run
from exitrisk.config import DEFINITIONS_PATH, Definitions, load_definitions
from exitrisk.evaluate.fall_score import fall_score, highest_score
from exitrisk.evaluate.paired import Value, make_pairs
from exitrisk.evaluate.resample import Resampling, interval_two_ways
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.evaluate.stuck import worst_stuck_loss
from exitrisk.features.build import price_break_days, swings_before
from exitrisk.ingest.download import DataConfig, load_data_config
from exitrisk.jumps.build import test_start
from exitrisk.models.inputs import load_inputs
from exitrisk.outcomes.build import (
    OpenData,
    Study,
    check_saved_list,
    jump_list,
    last_date_used,
    load_open,
    run_study,
)
from exitrisk.outcomes.jump import JumpOutcome
from exitrisk.outcomes.path import StockPath
from exitrisk.proofs.cases import pick_cases, write_cases
from exitrisk.proofs.outcome_agreement import match_keys
from exitrisk.proofs.second_outcomes import follow, read
from exitrisk.proofs.second_review import (
    breaks_known_then,
    difference,
    review_window,
    series_on,
)
from exitrisk.reporting.added_later import first_locked_level, levels_of
from exitrisk.reporting.features import COPY, FOLDER, check_copy
from exitrisk.reporting.outcome_results import CRASH, FEW, TRAPPED, View, ends, judged, judged_lists
from exitrisk.reporting.outcomes import (
    compare_line,
    pct,
    plan_came_first,
    plan_commit,
    points,
    rows_table,
    span,
)

CONFIG_PATH = Path("config/data.yaml")
PLAN = Path("docs/plan_phase5b.md")
REPORT = Path("reports/phase5b_checks.md")
NUMBERS = Path("reports/phase5b_checks.json")
FIRST_RUN = Path("reports/phase5b_first_run.json")
OLD = Path("reports/phase4_results.json")
CASES = Path("reports/phase4_cases")
MANUAL = Path("reports/phase4_manual_check.csv")
NOT_A_LABEL = ("my_result", "my_notes", "code_commit")
SMALLEST = 1e-9
One = float | None
Window = Callable[[str, int, JumpOutcome], One]


@dataclass(frozen=True)
class Sides:
    """One value for every jump, and for every match of every jump."""

    own: list[One]
    others: list[list[One]]


def touches(
    dates: Sequence[date], entry: int | None, end: int | None, span_of: tuple[date, date]
) -> bool:
    """True if the days from entry to the end of the window reach into the span."""
    if entry is None or end is None:
        return False
    return dates[entry] <= span_of[1] and dates[end] >= span_of[0]


def remains(new: dict[str, Any], old: dict[str, Any]) -> str:
    """How much of an old difference a stricter check leaves, in the words of the plan."""
    value, ends_of = new["difference"], new["difference_range"]
    if value is None or ends_of is None:
        return "[X]"
    if ends_of[1] < 0:
        return "the other way round"
    if ends_of[0] <= 0:
        return "not shown any more: the range touches zero"
    share = value / old["difference"]
    third = 1 / 3 - SMALLEST
    words = "most of it" if share >= 2 * third else "part of it" if share >= third else "little"
    return f"{words} remains ({share:.0%})"


def stuck_loss(item: JumpOutcome, path: StockPath, *, until_sale: bool) -> float:
    """The worst loss while stuck in the window of a holder, which starts after the entry day."""
    assert item.entry_day is not None and item.window_end is not None
    return worst_stuck_loss(path, item.entry_day + 1, item.window_end, until_sale=until_sale)


class Checks:
    """All windows of one study, with what the checks need to know about them."""

    def __init__(
        self, data: OpenData, study: Study, folder: Path, rules: Definitions, config: DataConfig
    ) -> None:
        self.data, self.study, self.rules, self.config = data, study, rules, config
        later, main = config.review_checks, config.outcomes
        self.settings, self.few = later, main.few
        self.view = View(study, Resampling(main.resamples, main.tail, main.seed))
        self.levels = levels_of(data)
        doubtful = pl.read_parquet(folder / "doubtful_days.parquet")
        self.breaks = price_break_days(data.events, doubtful)
        self.swings = [
            swings_before(data.table, days, self.breaks, rules, config.features).to_list()
            for days in (study.jumps.days, study.matches.days)
        ]
        series = data.table.select("stock_id", "day", "series")
        self.series = [
            days.select("stock_id", "day")
            .join(series, on=["stock_id", "day"], how="left", maintain_order="left")["series"]
            .to_list()
            for days in (study.jumps.days, study.matches.days)
        ]

    def sides(self, value: Window, outcome: Value) -> Sides:
        """Ask `value` for each window that `outcome` counts. It gets side, place and window."""
        own = [
            None if outcome(item) is None else value("jump", place, item)
            for place, item in enumerate(self.study.jumps.outcomes)
        ]
        every = [
            None if outcome(item) is None else value("match", place, item)
            for place, item in enumerate(self.study.matches.outcomes)
        ]
        return Sides(own, [[every[place] for place in group] for group in self.study.groups])

    def stock(self, side: str, place: int) -> str:
        """The stock of a window."""
        days = self.study.jumps.days if side == "jump" else self.study.matches.days
        return str(days["stock_id"][place])

    def judged(self, sides: Sides, keep: Sequence[bool] | None = None) -> dict[str, Any]:
        """Jumps against matches with the words of Phase 4."""
        return judged_lists(self.view, sides.own, sides.others, self.few, keep)

    # --- A ---

    def level(self, side: str, place: int, item: JumpOutcome) -> One:
        """The limit of the first locked day of a trap. None if nobody was trapped."""
        if not TRAPPED(item):
            return None
        stock = self.stock(side, place)
        return first_locked_level(
            stock, item, self.data.market.paths[stock], self.levels, self.rules
        )

    def trapped_at(self, narrow: bool) -> Window:
        """Trapped, if the first locked day was at a narrow limit, or at a wide one."""

        def value(side: str, place: int, item: JumpOutcome) -> One:
            level = self.level(side, place, item)
            return float(level is not None and (level in self.settings.narrow_limits) == narrow)

        return value

    def trapped_in(self, names: Sequence[str]) -> Window:
        """Trapped, only for windows that began in one of these series."""

        def value(side: str, place: int, item: JumpOutcome) -> One:
            kind = self.series[side == "match"][place]
            return TRAPPED(item) if kind in names else None

        return value

    def stuck(self, line: float, until_sale: bool) -> Window:
        """Lost at least this share during one run of blocked days."""

        def value(side: str, place: int, item: JumpOutcome) -> One:
            path = self.data.market.paths[self.stock(side, place)]
            loss = stuck_loss(item, path, until_sale=until_sale)
            return float(loss <= -line + SMALLEST)

        return value

    # --- B ---

    def scored(self, line: float, highest: bool) -> Window:
        """The fall is at least this many times what is usual. None if the swing is unknown."""
        work = highest_score if highest else fall_score

        def value(side: str, place: int, item: JumpOutcome) -> One:
            assert item.entry_day is not None and item.window_end is not None
            path = self.data.market.paths[self.stock(side, place)]
            swing = self.swings[side == "match"][place]
            score = work(path, item.entry_day, item.window_end, swing)
            return None if score is None else float(score >= line - SMALLEST)

        return value

    # --- C and D ---

    def two_ways(self, outcome: Value) -> list[float] | None:
        """The range of the difference, drawing quarters and jump stocks."""
        own, others = self.view.lists(outcome)
        rows = [
            (self.view.quarters[p.place], self.view.stocks[p.place], (p.own - p.others, 1.0))
            for p in make_pairs(own, others)
            if p.others is not None
        ]
        return ends(interval_two_ways(rows, lambda s: s[0] / s[1], self.view.how))

    def outside_covid(self) -> list[bool]:
        """Marks the jumps whose window does not touch Covid."""
        dates = self.data.market.dates
        return [
            not touches(dates, item.entry_day, item.window_end, self.settings.covid)
            for item in self.study.jumps.outcomes
        ]


def series_counts(checks: Checks) -> list[dict[str, Any]]:
    """Windows of the main group and trapped ones, by series on the jump day."""
    rows = []
    plain, others = checks.settings.plain_series, checks.settings.trade_to_trade
    sides = (("jumps", 0, checks.study.jumps), ("matches", 1, checks.study.matches))
    for side, number, windows in sides:
        every, bad = Counter[str](), Counter[str]()
        for kind, item in zip(checks.series[number], windows.outcomes, strict=True):
            value = TRAPPED(item)
            if value is not None:
                name = kind if kind in (plain, *others) else "other or unknown"
                every[name] += 1
                bad[name] += int(value)
        for name in (plain, *others, "other or unknown"):
            rows.append({"side": side, "series": name, "windows": every[name], "bad": bad[name]})
    return rows


def level_counts(checks: Checks, series: str | None) -> list[dict[str, Any]]:
    """Trapped windows by the limit of the first locked day."""
    rows = []
    sides = (("jump", 0, checks.study.jumps), ("match", 1, checks.study.matches))
    for side, number, windows in sides:
        found = Counter[str]()
        for place, item in enumerate(windows.outcomes):
            level = checks.level(side, place, item)
            if level is not None and (series is None or checks.series[number][place] == series):
                found[f"{level:.0%}"] += 1
        names = {"jump": "trapped jumps", "match": "trapped matches"}
        rows.append({"side": names[side], **{n: found[n] for n in ("2%", "5%", "10%", "20%")}})
    return rows


def without(value: Window, other: Value) -> Window:
    """True if `value` holds and the old answer does not."""

    def both(side: str, place: int, item: JumpOutcome) -> One:
        own, old = value(side, place, item), other(item)
        return own if own is None or old is None else float(own > 0 and not old)

    return both


def apart(checks: Checks, value: Window, outcome: Value, too: str) -> dict[str, Any]:
    """How many cases of a new measure are also cases of the old one, and the rest alone."""
    whole = checks.sides(value, outcome)
    rest = checks.sides(without(value, outcome), outcome)

    def count(values: Sequence[One]) -> int:
        return int(sum(one or 0.0 for one in values))

    jumps = count(whole.own)
    # Each match once, and not once for every jump that it belongs to.
    places = range(len(checks.study.matches.outcomes))
    every = checks.study.matches.outcomes
    used = [place for place in places if outcome(every[place]) is not None]
    matches = [value("match", place, every[place]) for place in used]
    alone = [without(value, outcome)("match", place, every[place]) for place in used]
    return {
        "jumps": jumps,
        f"jumps_{too}": jumps - count(rest.own),
        "matches": count(matches),
        f"matches_{too}": count(matches) - count(alone),
        "only": checks.judged(rest),
    }


def all_checks(checks: Checks) -> dict[str, Any]:
    """Every number of the report."""
    settings, view = checks.settings, checks.view

    def table(value: Window, outcome: Value = TRAPPED) -> dict[str, Any]:
        return checks.judged(checks.sides(value, outcome))

    keep = checks.outside_covid()
    missing = {
        side: sum(
            not swing and CRASH(item) is not None
            for swing, item in zip(checks.swings[n], windows.outcomes, strict=True)
        )
        for side, n, windows in (
            ("jumps", 0, checks.study.jumps),
            ("matches", 1, checks.study.matches),
        )
    }
    return {
        "main": {
            "crash": judged(view, CRASH, checks.few),
            "trapped": judged(view, TRAPPED, checks.few),
        },
        "levels": level_counts(checks, None),
        "levels_plain": level_counts(checks, settings.plain_series),
        "narrow": table(checks.trapped_at(True)),
        "wide": table(checks.trapped_at(False)),
        "series": series_counts(checks),
        "both_plain": table(checks.trapped_in([settings.plain_series])),
        "both_trade_to_trade": table(checks.trapped_in(settings.trade_to_trade)),
        "stuck": [
            {
                "line": line,
                "until_sale": until_sale,
                "asked": line in settings.stuck_lines,
                **table(checks.stuck(line, until_sale)),
            }
            for until_sale in (False, True)
            for line in (*settings.stuck_lines, *settings.fairer_lines)
        ],
        "scores": [
            {"line": line, "highest": highest, **table(checks.scored(line, highest), CRASH)}
            for highest in (False, True)
            for line in settings.score_lines
        ],
        "stuck_apart": [
            {"line": line, **apart(checks, checks.stuck(line, False), TRAPPED, "trapped_too")}
            for line in (*settings.stuck_lines, *settings.fairer_lines)
        ],
        "scores_apart": [
            {"line": line, **apart(checks, checks.scored(line, False), CRASH, "crashed_too")}
            for line in settings.score_lines
        ],
        "no_swing": missing,
        "two_ways": {"crash": checks.two_ways(CRASH), "trapped": checks.two_ways(TRAPPED)},
        "covid": {
            "left_out": sum(
                not wanted and CRASH(item) is not None
                for wanted, item in zip(keep, view.outcomes, strict=True)
            ),
            "crash": judged(view, CRASH, checks.few, keep),
            "trapped": judged(view, TRAPPED, checks.few, keep),
        },
    }


def compare_again(checks: Checks, folder: Path, found: dict[str, Any]) -> dict[str, Any]:
    """Ask the second implementation for each window and for the rates."""
    source, keys = read(folder, DEFINITIONS_PATH), match_keys(checks.study)
    broken, covid = breaks_known_then(folder, source), checks.settings.covid
    wanted = {*keys, *(key for group in keys.values() for key in group)}
    series = series_on(folder, wanted)
    known = {key: follow(source, *key) for key in wanted}
    answers = {
        key: review_window(source, key, item, broken, covid)
        for key, item in known.items()
        if item["status"] == "complete"
    }
    wrong, compared = list[str](), 0
    for side, number, windows in (
        ("jump", 0, checks.study.jumps),
        ("match", 1, checks.study.matches),
    ):
        rows = windows.days.select("stock_id", "day").rows()
        for place, (key, item) in enumerate(zip(rows, windows.outcomes, strict=True)):
            if item.entry_day is None or item.window_end is None or key not in answers:
                continue
            path, swing = checks.data.market.paths[key[0]], checks.swings[number][place]
            first, end, other = item.entry_day, item.window_end, answers[key]
            ours: dict[str, Any] = {
                "stuck": worst_stuck_loss(path, first + 1, end, until_sale=False),
                "stuck_until_sale": worst_stuck_loss(path, first + 1, end, until_sale=True),
                "score": fall_score(path, first, end, swing),
                "highest_score": highest_score(path, first, end, swing),
                "covid": touches(checks.data.market.dates, first, end, covid),
            }
            if TRAPPED(item):
                ours["limit"] = checks.level(side, place, item)
            for name, value in ours.items():
                compared += 1
                if not _same(value, other[name]):
                    wrong.append(f"{key} {name}: {value} against {other[name]}")
            compared += 1
            if checks.series[number][place] != series.get(key):
                wrong.append(f"{key} series")

    def crash_value(key: tuple[str, int]) -> bool:
        item = known[key]
        barred = item["demerger"] or item["other_action"] or item["price_break"]
        return item["status"] == "complete" and not barred

    def main_value(key: tuple[str, int]) -> bool:
        return crash_value(key) and known[key]["group"] == "main" and not known[key]["weekly"]

    def rate(inside: Callable[[Any], bool], bad: Callable[[Any], One]) -> tuple[int, float, float]:
        return difference(keys, {key: bad(key) if inside(key) else None for key in wanted})

    def scored(key: tuple[str, int], name: str, line: float) -> One:
        value = answers[key][name]
        return None if value is None else float(value >= line - SMALLEST)

    plain = checks.settings.plain_series
    pairs = [
        (
            found["both_plain"],
            rate(lambda k: main_value(k) and series[k] == plain, lambda k: known[k]["trapped"]),
        )
    ]
    for line in found["stuck"]:
        name, edge = "stuck_until_sale" if line["until_sale"] else "stuck", line["line"]
        pairs.append(
            (
                line,
                rate(main_value, lambda k, n=name, e=edge: answers[k][n] <= -e + SMALLEST),  # type: ignore[misc]
            )
        )
    for line in found["scores"]:
        name, edge = "highest_score" if line["highest"] else "score", line["line"]
        pairs.append((line, rate(crash_value, lambda k, n=name, e=edge: scored(k, n, e))))  # type: ignore[misc]
    for line in found["stuck_apart"]:
        pairs.append(
            (
                line["only"],
                rate(
                    main_value,
                    lambda k, e=line["line"]: (  # type: ignore[misc]
                        answers[k]["stuck"] <= -e + SMALLEST and not known[k]["trapped"]
                    ),
                ),
            )
        )
    for line in found["scores_apart"]:
        pairs.append(
            (
                line["only"],
                rate(
                    crash_value,
                    lambda k, e=line["line"]: (  # type: ignore[misc]
                        None
                        if (score := scored(k, "score", e)) is None
                        else float(score > 0 and not known[k]["crashed"])
                    ),
                ),
            )
        )
    jumps_out = {key for key in keys if key in answers and answers[key]["covid"]}
    for name, inside, bad in (
        ("crash", crash_value, "crashed"),
        ("trapped", main_value, "trapped"),
    ):
        values = {k: known[k][bad] if inside(k) else None for k in wanted}
        some = {k: group for k, group in keys.items() if k not in jumps_out}
        pairs.append((found["covid"][name], difference(some, values)))
    for ours_table, (jumps, own, others) in pairs:
        line = ours_table["together"]
        compared += 3
        for left, right in (
            (line["jumps"], jumps),
            (line["rate"], own),
            (line["match_rate"], others),
        ):
            if not _same(left or 0.0, right):
                wrong.append(f"a rate: {left} against {right}")
    return {"compared": compared, "differences": len(wrong), "examples": wrong[:20]}


def _same(one: Any, two: Any) -> bool:  # noqa: ANN401
    """Equal, or for numbers closer than rounding."""
    if isinstance(one, float | int) and isinstance(two, float | int):
        return abs(one - two) <= SMALLEST * max(1.0, abs(one))
    return bool(one == two)


def changed_labels(lines: Sequence[dict[str, object]], path: Path) -> list[str]:
    """Cases whose labels differ from the owner's file. His own two columns are not compared."""
    old = pl.read_csv(path, infer_schema=False).rows(named=True)
    new = pl.DataFrame(lines, infer_schema_length=None).write_csv()
    now = pl.read_csv(new.encode(), infer_schema=False).rows(named=True)

    def labels(row: dict[str, Any]) -> dict[str, Any]:
        return {name: value for name, value in row.items() if name not in NOT_A_LABEL}

    if len(old) != len(now):
        return ["the number of cases"]
    return [str(b["chart"]) for a, b in zip(old, now, strict=True) if labels(a) != labels(b)]


def gate_lines(f: dict[str, Any]) -> list[tuple[bool, str]]:
    """What must be true. No result can make the gate fail."""
    proof = f["proof"]
    return [
        (
            plan_came_first(proof["plan"], proof["first"]),
            f"the plan (commit `{proof['plan']['commit'][:7]}`) came before the first run "
            "and was not changed since",
        ),
        (proof["old_results_same"], "the main results of Phase 4 come out again unchanged"),
        (proof["swings_same"], "the swings of the jumps are those of the feature file"),
        (
            proof["second"]["compared"] > 0 and proof["second"]["differences"] == 0,
            f"the second implementation agrees: {proof['second']['compared']:,} answers, "
            f"{proof['second']['differences']:,} differences",
        ),
        (proof["twice_same"], "working it out twice gives the same numbers"),
        (
            not proof["changed_labels"],
            f"{proof['cases']} charts drawn again, and no label changed",
        ),
        (
            proof["last_date"] < proof["sealed_from"],
            f"the last price is from {proof['last_date']}. The sealed part starts on "
            f"{proof['sealed_from']}",
        ),
    ]


def line_table(rows: Sequence[tuple[str, dict[str, Any]]], few: int) -> str:
    """Several comparisons below each other."""
    return rows_table([compare_line(name, row, few) for name, row in rows])


def periods(found: dict[str, Any]) -> str:
    """Train and tune in a few words."""
    return (
        f"train {points(found['train']['difference'])}, tune {points(found['tune']['difference'])}"
    )


def narrow_share(f: dict[str, Any]) -> float:
    """Trapped jumps that were first locked at 2% or 5%."""
    row = f["levels"][0]
    known = sum(row[name] for name in ("2%", "5%", "10%", "20%"))
    return float((row["2%"] + row["5%"]) / known) if known else 0.0


def old_and_new(f: dict[str, Any], few: int) -> str:
    """The table for a hurried reader: the old result next to each new one."""
    crash, trapped = f["main"]["crash"]["together"], f["main"]["trapped"]["together"]
    stuck = {(s["line"], s["until_sale"]): s for s in f["stuck"]}
    scores = {(s["line"], s["highest"]): s for s in f["scores"]}

    def row(question: str, old: dict[str, Any], new: dict[str, Any], words: str) -> dict[str, str]:
        line = new["together"]
        enough = line["jumps"] >= few and line["bad"] >= few
        return {
            "question": question,
            "old difference, points": points(old["difference"]),
            "new": f"{pct(line['rate'])} against {pct(line['match_rate'])}" if enough else FEW,
            "new difference, points": points(line["difference"]) if enough else "",
            "95% range": span(line["difference_range"], signed=True) if enough else "",
            "in words": words if enough else FEW,
        }

    both = f["both_plain"]
    return rows_table(
        [
            row("trapped, both in EQ", trapped, both, remains(both["together"], trapped)),
            *(
                row(
                    f"lost {line:.0%} or more while stuck",
                    trapped,
                    stuck[line, False],
                    f"{remains(stuck[line, False]['together'], trapped)}, *",
                )
                for line in (0.10, 0.20)
            ),
            *(
                row(
                    f"fall of {line:g} times the usual or more",
                    crash,
                    scores[line, False],
                    f"another measure: {scores[line, False]['verdict']}",
                )
                for line in (2.0, 3.0)
            ),
            row(
                "crash, without Covid windows",
                crash,
                f["covid"]["crash"],
                remains(f["covid"]["crash"]["together"], crash),
            ),
            row(
                "trapped, without Covid windows",
                trapped,
                f["covid"]["trapped"],
                remains(f["covid"]["trapped"]["together"], trapped),
            ),
        ]
    )


def guess_table(f: dict[str, Any], guesses: dict[str, tuple[float, float]]) -> str:
    """Our guesses next to what came out."""
    matches = f["levels"][1]
    known = sum(matches[name] for name in ("2%", "5%", "10%", "20%"))
    stuck = {(s["line"], s["until_sale"]): s["together"]["difference"] for s in f["stuck"]}
    found: dict[str, tuple[str, float | None, bool]] = {
        "matches_at_five": (
            "trapped matches at the 5% limit",
            matches["5%"] / known if known else None,
            True,
        ),
        "both_plain": (
            "trapped difference, both in EQ",
            f["both_plain"]["together"]["difference"],
            True,
        ),
        "stuck_ten": ("difference in lost 10% while stuck", stuck[0.10, False], True),
        "stuck_twenty": ("difference in lost 20% while stuck", stuck[0.20, False], True),
        "score_two": ("difference at a score of 2", f["scores"][0]["together"]["difference"], True),
        "without_covid": (
            "crash difference without Covid windows",
            f["covid"]["crash"]["together"]["difference"],
            True,
        ),
        "tune_crashes_left": ("crashes left in tune", f["covid"]["crash"]["tune"]["bad"], False),
    }
    rows = []
    for key, (name, value, share) in found.items():
        low, high = guesses[key]

        def text(one: float | None, as_share: bool = share) -> str:
            return pct(one) if as_share else "[X]" if one is None else f"{one:.0f}"

        right = value is not None and low <= value <= high
        rows.append(
            {
                "question": name,
                "guess": f"{text(low)} to {text(high)}",
                "found": text(value),
                "our guess was": "right" if right else "wrong",
            }
        )
    rows.append(
        {
            "question": "crash range, drawing quarters and stocks",
            "guess": span(list(guesses["two_ways"]), signed=True),
            "found": span(f["two_ways"]["crash"], signed=True),
            "our guess was": "no line was set for right or wrong",
        }
    )
    return rows_table(rows)


def build_report(f: dict[str, Any], config: DataConfig) -> str:
    """Put the report together."""
    few, gate, proof = config.outcomes.few, gate_lines(f), f["proof"]
    crash, trapped = f["main"]["crash"], f["main"]["trapped"]
    passed = all(ok for ok, _ in gate)
    two = f["two_ways"]
    covid = f["covid"]
    names = {False: "until the run ends", True: "until a sale was possible"}
    series = [
        {
            "": row["side"],
            "series on the jump day": row["series"],
            "windows": row["windows"],
            "trapped": row["bad"],
            "rate": pct(row["bad"] / row["windows"]) if row["windows"] >= few else FEW,
        }
        for row in f["series"]
    ]
    parts = [
        "# Phase 5B: answers to two outside reviews",
        "**Added later.** These questions came after the results of Phase 4. They never replace "
        "the main result, and no rule changed. Made by `uv run exitrisk review-checks` with rules "
        f"version {proof['rules_version']}, code commit `{proof['commit']}`. The first real run "
        f"used commit `{proof['first']['commit']}`. The plan is `docs/plan_phase5b.md`. Train and "
        "tune only.",
        "## 1. Old result next to new",
        old_and_new(f, few),
        '"Another measure" means that the two numbers count different things, so one cannot be '
        "divided by the other. The same is true for the two lines with a *. There the plan had "
        "promised this number, so it stands here, but it compares two different things.",
        "## 2. Gate",
        f"Gate: **{'PASSED' if passed else 'NOT PASSED'}**. It is about correctness, not about "
        "which answer came out.",
        "\n".join(f"- {'yes' if ok else '**NO**'}: {text}" for ok, text in gate),
        '## 3. A. Is "trapped" only the 5% price limit?',
        "The true limits are not in our data. They are worked out from the price.",
        "### The limit of the first locked day",
        rows_table(f["levels"]),
        "Trapped only at a narrow limit (2% or 5%) and only at a wide one (10% or 20%):",
        line_table([("narrow", f["narrow"]["together"]), ("wide", f["wide"]["together"])], few),
        f"**{narrow_share(f):.0%} of the trapped jumps were first locked at a limit of 2% or "
        "5%.** So "
        "this result is about narrow limits. We cannot tell whether these stocks fall more, or "
        "only "
        "have narrower limits, because the true limits are not in our data.",
        "### Jump and match both in series EQ",
        line_table(
            [
                ("as in Phase 4", trapped["together"]),
                ("both in EQ", f["both_plain"]["together"]),
                ("both in EQ, train", f["both_plain"]["train"]),
                ("both in EQ, tune", f["both_plain"]["tune"]),
                ("both in BE or BZ", f["both_trade_to_trade"]["together"]),
            ],
            few,
        ),
        f"Verdict for EQ: **{f['both_plain']['verdict']}**, "
        f"{remains(f['both_plain']['together'], trapped['together'])}.",
        rows_table(series),
        "**EQ does not mean a wide limit.** These are the limits of the first locked day for "
        "windows that began in EQ:",
        rows_table(f["levels_plain"]),
        "### A loss while stuck, for runs of any length",
        line_table(
            [
                (f"lost {s['line']:.0%} or more, {names[s['until_sale']]}", s["together"])
                for s in f["stuck"]
            ],
            few,
        ),
        "; ".join(
            f"{s['line']:.0%} {names[s['until_sale']]}: {s['verdict']}, {periods(s)}"
            for s in f["stuck"]
        )
        + ". The lines 9% and 18% are there because two days at a 5% limit give -9.75% and two at "
        "10% give -19%.",
        "**How much of this is new?** *These tables were added after a reviewer asked.* At a "
        "limit of 5% "
        "a loss of 10% needs three locked days, and that is how trapped is defined:",
        rows_table(
            [
                {
                    "lost while stuck": f"{s['line']:.0%} or more",
                    "jumps": s["jumps"],
                    "of these also trapped": s["jumps_trapped_too"],
                    "matches": s["matches"],
                    "of these also trapped ": s["matches_trapped_too"],
                    "difference without the trapped ones, points": points(
                        s["only"]["together"]["difference"]
                    ),
                    "95% range": span(s["only"]["together"]["difference_range"], signed=True),
                }
                for s in f["stuck_apart"]
            ]
        ),
        "So the lines of 10% and 20% are **no independent support** for the trapped result: they "
        "count almost the same cases.",
        "## 4. B. A fall that is large for this stock",
        "The largest fall, divided by what is usual for the stock in that many days. Usual means "
        'its swings *before* the rise. "On any day" takes the largest score of all days and not '
        "the one on the day of the lowest close.",
        line_table(
            [
                (
                    f"{s['line']:g} or more" + (", on any day" if s["highest"] else ""),
                    s["together"],
                )
                for s in f["scores"]
            ],
            few,
        ),
        "; ".join(
            f"{s['line']:g}{' on any day' if s['highest'] else ''}: {s['verdict']}, {periods(s)}"
            for s in f["scores"]
        )
        + f". Left out without a known swing: {f['no_swing']['jumps']:,} jumps and "
        f"{f['no_swing']['matches']:,} matches.",
        "**A large fall for the stock is not always a crash.** *Added after a reviewer asked.*",
        rows_table(
            [
                {
                    "score": f"{s['line']:g} or more",
                    "jumps": s["jumps"],
                    "of these fell by 40%": s["jumps_crashed_too"],
                    "difference without these crashes, points": points(
                        s["only"]["together"]["difference"]
                    ),
                    "95% range": span(s["only"]["together"]["difference_range"], signed=True),
                }
                for s in f["scores_apart"]
            ]
        ),
        "So the extra crashes are not only the wildness that these stocks had *before* the "
        "rise. It "
        "does not say why they fall.",
        "## 5. C. Ranges that draw quarters and stocks",
        rows_table(
            [
                {
                    "": name,
                    "difference, points": points(old["together"]["difference"]),
                    "drawing quarters": span(old["together"]["difference_range"], signed=True),
                    "drawing quarters and stocks": span(two[name], signed=True),
                }
                for name, old in (("crash", crash), ("trapped", trapped))
            ]
        ),
        "Such ranges are known to be a little too wide rather than too narrow. The same stock as a "
        "match of many jumps is still not covered.",
        "## 6. D. Without Covid windows",
        f"{covid['left_out']:,} jumps of the main rates have a window that touches February to "
        "April 2020.",
        line_table(
            [
                (f"{name}, {part}", covid[name][part])
                for name in ("crash", "trapped")
                for part in ("train", "tune", "together")
            ],
            few,
        ),
        f"Verdict: crash **{covid['crash']['verdict']}**, trapped "
        f"**{covid['trapped']['verdict']}**. Of {crash['tune']['bad']:.0f} crashes in tune, "
        f"**{covid['crash']['tune']['bad']:.0f} remain**.",
        "## 7. E and F",
        "- Rule changes of the market: `docs/market_rule_changes.md`\n"
        f"- {proof['cases']} charts in `reports/phase4_cases` were drawn again. Entry, crash and "
        "sell marks are open now, and locked days lie on top. No label changed",
        "## 8. Our guesses",
        guess_table(f, config.review_checks.guesses),
    ]
    return "\n\n".join(parts) + "\n"


def run_review_checks(data_dir: Path) -> None:
    """Run every check, write the report, and fail if the gate is not passed."""
    commit, plan = committed_version(), plan_commit(PLAN)
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    copy = data_dir / COPY
    check_copy(data_dir, copy, rules)
    first = first_run(FIRST_RUN, commit, rules.version)
    data = load_open(copy, rules)
    base = jump_list(data, rules, rules.jump.excess_threshold)
    check_saved_list(copy / "jumps", base)
    study = run_study(data, base.jumps, base.matches, sensitivity_runs(rules)[0], rules)
    checks = Checks(data, study, copy, rules, config)
    found = all_checks(checks)
    typer.echo("all checks done once")
    twice = json.dumps(all_checks(Checks(data, study, copy, rules, config))) == json.dumps(found)
    second = compare_again(checks, copy, found)
    typer.echo(f"second implementation: {second['differences']} differences")
    old = json.loads(OLD.read_text(encoding="utf-8"))
    saved = [
        value
        for period in ("train", "tune")
        for value in load_inputs(data_dir / FOLDER, ["swing_before"], period)["swing_before"]
    ]
    picked = pick_cases(study, config.outcomes.cases_per_kind, config.outcomes.seed)
    lines = write_cases(study, data, picked, CASES, rules, commit)
    found["proof"] = {
        "commit": commit,
        "rules_version": rules.version,
        "plan": plan,
        "first": first,
        "old_results_same": json.loads(json.dumps(found["main"]))
        == {"crash": old["main"], "trapped": old["trapped"]},
        "swings_same": len(saved) == len(checks.swings[0])
        and all(_same(a, b) for a, b in zip(saved, checks.swings[0], strict=True)),
        "second": second,
        "twice_same": twice,
        "cases": len(lines),
        "changed_labels": changed_labels(lines, MANUAL),
        "last_date": str(last_date_used(copy)),
        "sealed_from": str(test_start(rules)),
    }
    text = json.dumps(found, indent=1, sort_keys=True) + "\n"
    NUMBERS.write_text(text, encoding="utf-8", newline="\n")
    REPORT.write_text(build_report(found, config), encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()}")
    if not all(ok for ok, _ in gate_lines(found)):
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
