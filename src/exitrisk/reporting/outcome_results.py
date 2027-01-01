"""Work out every planned result of Phase 4 as plain numbers.

The report, the charts and the saved JSON file all use these numbers. The plan is in
docs/analysis_plan_phase4.md. The group `earlier` gets counts of trapped cases, and never a rate.
"""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict
from itertools import pairwise
from statistics import mean, median
from typing import Any

import polars as pl

from exitrisk.config import Definitions
from exitrisk.evaluate.paired import (
    Comparison,
    Value,
    compare_pairs,
    crash_or_stopped,
    make_pairs,
    outcome_value,
    stopped,
    trapped_other_windows,
    verdict,
)
from exitrisk.evaluate.pattern import bad_ending, pattern_table
from exitrisk.evaluate.rates import VERSIONS, left_out_reason
from exitrisk.evaluate.resample import (
    Interval,
    Resampling,
    interval_of_median,
    interval_of_sums,
    weighted_median,
)
from exitrisk.evaluate.runs import Run, sensitivity_runs
from exitrisk.evaluate.swings import add_swings, similar_swing
from exitrisk.evaluate.waited import waited_jumps
from exitrisk.ingest.download import OutcomeCheckSettings
from exitrisk.outcomes.build import JumpList, OpenData, Study, jump_list, run_study
from exitrisk.outcomes.jump import JumpOutcome, overlapping
from exitrisk.outcomes.later import LaterMove
from exitrisk.proofs.fake_jumps import draw_fakes, fake_study, ordinary_stocks

PERIODS = ("train", "tune")
FEW = "too few to judge"
Mask = Sequence[bool]
Pick = Callable[[LaterMove], float | None]
CRASH, TRAPPED = outcome_value("crash"), outcome_value("trapped")
REASONS = ("not_enterable", "incomplete", "corporate_action", "price_break")


def ends(span: Interval | None) -> list[float] | None:
    """A range as a short list for the JSON file."""
    return None if span is None else [span.low, span.high]


class View:
    """One run with the names of the quarter, month, year, stock and period of every jump."""

    def __init__(self, study: Study, how: Resampling) -> None:
        self.study, self.how = study, how
        days = study.jumps.days
        when = pl.col("date")
        names = days.select(
            quarter=when.dt.year().cast(pl.String) + "-Q" + when.dt.quarter().cast(pl.String),
            half=when.dt.strftime("%Y-") + (when.dt.quarter() > 2).cast(pl.String),
            month=when.dt.strftime("%Y-%m"),
            year=when.dt.strftime("%Y"),
            stock="stock_id",
        )
        self.quarters: list[str] = names["quarter"].to_list()
        self.halves: list[str] = names["half"].to_list()
        self.months: list[str] = names["month"].to_list()
        self.years: list[str] = names["year"].to_list()
        self.stocks: list[str] = names["stock"].to_list()
        self.periods: list[str] = days["period"].to_list()
        self.outcomes = study.jumps.outcomes
        self.others = study.match_outcomes()

    def lists(self, value: Value) -> tuple[list[float | None], list[list[float | None]]]:
        """One value for every jump and every match."""
        own = [value(item) for item in self.outcomes]
        return own, [[value(item) for item in group] for group in self.others]

    def compare(
        self,
        value: Value,
        keep: Mask | None = None,
        groups: Sequence[str] | None = None,
        match_keep: Sequence[Mask] | None = None,
    ) -> Comparison:
        """Jumps against matches. `keep` chooses jumps, `match_keep` chooses matches."""
        own, others = self.lists(value)
        return self.compare_lists(own, others, keep, groups, match_keep)

    def compare_lists(
        self,
        own: Sequence[float | None],
        others: Sequence[Sequence[float | None]],
        keep: Mask | None = None,
        groups: Sequence[str] | None = None,
        match_keep: Sequence[Mask] | None = None,
    ) -> Comparison:
        """The same for values that are worked out already."""
        if keep is not None:
            own = [value if wanted else None for value, wanted in zip(own, keep, strict=True)]
        if match_keep is not None:
            others = [
                [value if wanted else None for value, wanted in zip(group, chosen, strict=True)]
                for group, chosen in zip(others, match_keep, strict=True)
            ]
        pairs = make_pairs(own, others)
        return compare_pairs(pairs, self.quarters if groups is None else groups, self.how)

    def period(self, name: str) -> list[bool]:
        """Marks the jumps of one period."""
        return [period == name for period in self.periods]


def both(first: Mask, second: Mask) -> list[bool]:
    """Marks the jumps that two masks share."""
    return [a and b for a, b in zip(first, second, strict=True)]


def flat(found: Comparison) -> dict[str, Any]:
    """A comparison as plain numbers. Ranges become short lists."""
    plain = asdict(found)
    for name in ("all_range", "rate_range", "match_range", "difference_range"):
        plain[name] = ends(getattr(found, name))
    return plain


def judged(
    view: View,
    value: Value,
    few: int,
    keep: Mask | None = None,
    match_keep: Sequence[Mask] | None = None,
) -> dict[str, Any]:
    """Compare for train, tune and together, and give the words of the plan."""
    own, others = view.lists(value)
    return judged_lists(view, own, others, few, keep, match_keep)


def judged_lists(
    view: View,
    own: Sequence[float | None],
    others: Sequence[Sequence[float | None]],
    few: int,
    keep: Mask | None = None,
    match_keep: Sequence[Mask] | None = None,
) -> dict[str, Any]:
    """The same for values that are worked out already."""
    wanted = [True] * len(own) if keep is None else keep
    whole = view.compare_lists(own, others, wanted, None, match_keep)
    parts = {
        name: view.compare_lists(own, others, both(wanted, view.period(name)), None, match_keep)
        for name in PERIODS
    }
    enough = whole.jumps >= few and whole.bad >= few
    return {
        "together": flat(whole),
        **{name: flat(part) for name, part in parts.items()},
        "verdict": verdict(whole, list(parts.values())) if enough else FEW,
    }


def path_counts(view: View) -> dict[str, dict[str, int]]:
    """Follow every jump from the list to the main result. Each one leaves at most once."""
    own, others = view.lists(CRASH)
    table: dict[str, dict[str, int]] = {}
    for name in (*PERIODS, "together"):
        chosen = [name in (period, "together") for period in view.periods]
        picked = [place for place, wanted in enumerate(chosen) if wanted]
        reasons = Counter(left_out_reason(view.outcomes[p], True, "main") for p in picked)
        unknown = set(reasons) - {None, *REASONS}
        if unknown:
            raise ValueError(f"jumps left for an unplanned reason: {unknown}")
        used = [place for place in picked if own[place] is not None]
        silent = [
            view.outcomes[p]
            for p in picked
            if view.outcomes[p].status == "not_enterable" and view.outcomes[p].stopped != "trading"
        ]
        demergers = sum(
            left_out_reason(view.outcomes[p], True, "main") == "corporate_action"
            and view.outcomes[p].exclusions.demerger
            for p in picked
        )
        table[name] = {
            "jumps": len(picked),
            **{reason: reasons[reason] for reason in REASONS},
            "in_main_rates": len(used),
            "no_match": sum(not others[place] for place in used),
            "no_usable_match": sum(
                bool(others[place]) and all(value is None for value in others[place])
                for place in used
            ),
            "compared": sum(any(v is not None for v in others[place]) for place in used),
            "not_enterable_and_silent": len(silent),
            "corporate_action_with_demerger": demergers,
        }
        line = table[name]
        if line["jumps"] != sum(line[r] for r in REASONS) + line["in_main_rates"]:
            raise ValueError("the jumps do not add up")
        if line["in_main_rates"] != line["no_match"] + line["no_usable_match"] + line["compared"]:
            raise ValueError("the compared jumps do not add up")
    return table


def match_counts(view: View) -> dict[str, int]:
    """Follow every match. Those of a jump that is left out are counted apart."""
    counts = Counter[str]()
    for item, group in zip(view.outcomes, view.others, strict=True):
        if left_out_reason(item, True, "main") is not None:
            counts["jump_left_out"] += len(group)
            continue
        counts.update(left_out_reason(other, True, "main") or "used" for other in group)
    total = sum(map(len, view.others))
    if sum(counts.values()) != total:
        raise ValueError("the matches do not add up")
    return {"matches": total, **{n: counts[n] for n in ("jump_left_out", *REASONS, "used")}}


def two_rates(
    view: View, bad: Sequence[float | None], first: Sequence[bool | None], keep: Mask
) -> dict[str, Any]:
    """Compare the rate of two kinds of jumps, such as busy and quiet ones."""
    rows = []
    for place, (value, group) in enumerate(zip(bad, first, strict=True)):
        if value is None or group is None or not keep[place]:
            continue
        numbers = (value, 1.0, 0.0, 0.0) if group else (0.0, 0.0, value, 1.0)
        rows.append((view.quarters[place], numbers))
    sums = [sum(numbers[i] for _, numbers in rows) for i in range(4)]

    def gap(s: Sequence[float]) -> float | None:
        return s[0] / s[1] - s[2] / s[3] if s[1] and s[3] else None

    return {
        "with_bad": sums[0],
        "with_jumps": sums[1],
        "without_bad": sums[2],
        "without_jumps": sums[3],
        "with_rate": sums[0] / sums[1] if sums[1] else None,
        "without_rate": sums[2] / sums[3] if sums[3] else None,
        "with_range": ends(
            interval_of_sums(rows, lambda s: s[0] / s[1] if s[1] else None, view.how)
        ),
        "without_range": ends(
            interval_of_sums(rows, lambda s: s[2] / s[3] if s[3] else None, view.how)
        ),
        "difference": gap(sums),
        "difference_range": ends(interval_of_sums(rows, gap, view.how)),
    }


def split_rates(
    view: View, bad: Sequence[float | None], first: Sequence[bool | None], few: int
) -> dict[str, Any]:
    """Two kinds of jumps for train, tune and together, with a careful word."""
    everyone = [True] * len(bad)
    found = {
        "together": two_rates(view, bad, first, everyone),
        **{name: two_rates(view, bad, first, view.period(name)) for name in PERIODS},
    }
    whole = found["together"]
    parts = [found[name]["difference"] for name in PERIODS]
    span = whole["difference_range"]
    if (
        min(whole["with_jumps"], whole["without_jumps"]) < few
        or whole["with_bad"] + whole["without_bad"] < few
    ):
        word = FEW
    elif span and span[0] > 0 and all(part is not None and part > 0 for part in parts):
        word = "higher"
    elif span and span[1] < 0 and all(part is not None and part < 0 for part in parts):
        word = "lower"
    else:
        word = "no clear difference"
    return {**found, "verdict": word}


def pattern_results(view: View, heavy: Sequence[bool | None], few: int) -> dict[str, Any]:
    """Share of main jumps that were busy and ended badly, for every version."""

    def line(version: str, keep: Mask) -> dict[str, Any]:
        places = [place for place, wanted in enumerate(keep) if wanted]
        table = pattern_table(
            [view.outcomes[p] for p in places], [heavy[p] for p in places], None, version, "main"
        )
        rows = [
            (view.quarters[p], (float(bool(heavy[p]) and bool(bad_ending(view.outcomes[p]))), 1.0))
            for p in places
            if left_out_reason(view.outcomes[p], True, version) is None
            and view.outcomes[p].result_group == "main"
            and heavy[p] is not None
            and not view.outcomes[p].weekly
        ]
        if len(rows) != table.jumps_in_group or sum(n[0] for _, n in rows) != table.pattern:
            raise ValueError("two ways to count the pattern disagree")
        return {
            **asdict(table),
            "range": ends(interval_of_sums(rows, lambda s: s[0] / s[1], view.how)),
        }

    everyone = [True] * len(view.outcomes)
    groups = Counter(
        item.result_group
        for item, busy in zip(view.outcomes, heavy, strict=True)
        if left_out_reason(item, True, "main") is None and busy and bad_ending(item)
    )
    main = line("main", everyone)
    return {
        "together": main,
        **{name: line("main", view.period(name)) for name in PERIODS},
        "versions": {version: line(version, everyone) for version in VERSIONS},
        "verdict": FEW if main["pattern"] < few else "enough cases",
        "count_cheap": groups["cheap"],
        "count_earlier": groups["earlier"],
    }


def exit_results(
    items: Sequence[JumpOutcome], groups: Sequence[str], how: Resampling, bad_gap: float
) -> dict[str, Any]:
    """Decisions, sales and gaps of a list of windows that are in the main rates."""
    decided = [
        (item.exit, group)
        for item, group in zip(items, groups, strict=True)
        if item.exit is not None and item.exit.status != "no_decision"
    ]
    gaps = [(group, gap.gap) for gap, group in decided if gap.gap is not None]
    values = sorted(gap for _, gap in gaps)
    span = interval_of_median([(group, gap, 1.0) for group, gap in gaps], how)
    days = [
        gap.exit_day - gap.decision_day
        for gap, _ in decided
        if gap.exit_day is not None and gap.decision_day is not None
    ]
    return {
        "windows": len(items),
        "decided": len(decided),
        "sold": len(gaps),
        "no_exit": sum(gap.status == "no_exit" for gap, _ in decided),
        "no_exit_on_last_day": sum(
            gap.status == "no_exit" and gap.days_remaining == 0 for gap, _ in decided
        ),
        "median_gap": median(values) if values else None,
        "median_range": ends(span),
        "worst_gap": values[0] if values else None,
        "bad_gaps": sum(gap < bad_gap for gap in values),
        "bad_share": sum(gap < bad_gap for gap in values) / len(values) if values else None,
        "sold_next_day": sum(day == 1 for day in days),
        "longest_wait": max(days, default=None),
    }


def stop_counts(items: Sequence[JumpOutcome]) -> dict[str, int]:
    """How the windows in the main rates ended for the stock itself."""
    kept = [item for item in items if left_out_reason(item, True, "main") is None]
    words = Counter(item.stopped for item in kept)
    return {
        "windows": len(kept),
        "stopped": words["stopped"],
        "mass_stop": sum(item.mass_stop for item in kept),
        "came_back_later": words["came_back_later"],
        "still_open": words["stop_unconfirmed"],
        "stopped_and_crashed": sum(
            item.stopped == "stopped" and bool(item.crashed) for item in kept
        ),
    }


def trapped_counts(items: Sequence[JumpOutcome], group: str) -> dict[str, int]:
    """Counts only, for one group of windows in the main rates."""
    kept = [
        item
        for item in items
        if left_out_reason(item, True, "main") is None and item.result_group == group
    ]
    daily = [item for item in kept if not item.weekly]
    return {
        "windows": len(kept),
        "weekly_windows": len(kept) - len(daily),
        "trapped": sum(bool(item.trapped) for item in daily),
        "trapped_with_weekly": sum(bool(item.trapped) for item in kept),
        "only_through_silent_tail": sum(bool(i.trapped_depends_on_silent_tail) for i in daily),
        "only_through_cheap_locked_days": sum(
            bool(i.trapped_depends_on_low_confidence) for i in daily
        ),
        "only_no_trade_runs": sum(bool(i.no_trade_only_run) and not i.trapped for i in daily),
    }


def bands(
    values: Sequence[float], edges: Sequence[float], write: Callable[[float], str]
) -> list[tuple[str, Mask]]:
    """Cut the jumps into bands. The lower edge belongs to the band."""
    full = [float("-inf"), *edges, float("inf")]
    found: list[tuple[str, Mask]] = []
    for low, high in pairwise(full):
        label = f"{write(low)} to {write(high)}"
        if low == full[0]:
            label = f"under {write(high)}"
        elif high == full[-1]:
            label = f"{write(low)} and more"
        found.append((label, [low <= value < high for value in values]))
    return found


def breakdowns(view: View, settings: OutcomeCheckSettings) -> dict[str, list[dict[str, Any]]]:
    """Descriptions of the crash result, and of the trapped result of the main group."""
    days = view.study.jumps.days
    heavy = days["heavy_3x"].to_list()
    cuts: dict[str, list[tuple[str, Mask]]] = {
        "year": [(y, [year == y for year in view.years]) for y in sorted(set(view.years))],
        "price": bands(days["last_raw_close"].to_list(), settings.price_bands, "Rs {:g}".format),
        "rise": bands(days["stock_return"].to_list(), settings.rise_bands, "{:.0%}".format),
        "activity": [
            ("heavy activity", [busy is True for busy in heavy]),
            ("no heavy activity", [busy is False for busy in heavy]),
            ("activity unknown", [busy is None for busy in heavy]),
        ],
        "group": [
            (name, [group == name for group in days["result_group"]])
            for name in ("main", "cheap", "earlier")
        ],
    }
    found: dict[str, list[dict[str, Any]]] = {}
    for outcome, value in (("crash", CRASH), ("trapped", TRAPPED)):
        own, others = view.lists(value)
        for name, chosen in cuts.items():
            if outcome == "trapped" and name == "group":
                continue
            found[f"{outcome}_by_{name}"] = [
                {"name": label, **flat(view.compare_lists(own, others, mask))}
                for label, mask in chosen
            ]
    return found


def version_results(view: View, few: int) -> list[dict[str, Any]]:
    """Every version of the main and the trapped result."""
    lines = []
    for version in VERSIONS:
        for outcome in ("crash", "trapped"):
            found = judged(view, outcome_value(outcome, version), few)
            lines.append({"version": version, "outcome": outcome, **found})
    extra: list[tuple[str, str, Value]] = [
        ("stopped_counts_as_crash", "crash", crash_or_stopped(False)),
        ("stopped_counts_as_crash_without_mass_stops", "crash", crash_or_stopped(True)),
        ("with_weekly_windows", "trapped", trapped_other_windows(True)),
        ("without_silent_windows", "trapped", trapped_other_windows(False)),
    ]
    lines += [
        {"version": name, "outcome": outcome, **judged(view, value, few)}
        for name, outcome, value in extra
    ]
    return lines


def sensitivity_results(
    data: OpenData, base: JumpList, rules: Definitions, how: Resampling, few: int
) -> list[dict[str, Any]]:
    """The seven fixed runs. Each changes one number."""
    lists = {rules.jump.excess_threshold: base}
    lines = []
    for run in sensitivity_runs(rules):
        if run.excess_threshold not in lists:
            lists[run.excess_threshold] = jump_list(data, rules, run.excess_threshold)
        found = lists[run.excess_threshold]
        view = View(run_study(data, found.jumps, found.matches, run, rules), how)
        for outcome, value in (("crash", CRASH), ("trapped", TRAPPED)):
            lines.append(
                {
                    "run": run.name,
                    "outcome": outcome,
                    "found": found.jumps.height,
                    **judged(view, value, few),
                }
            )
    return lines


def winners(view: View, settings: OutcomeCheckSettings) -> dict[str, Any]:
    """What happened to the price by the end of the window, also upwards."""
    jump_moves, match_moves = view.study.jumps.moves, view.study.matches.moves
    groups = view.study.groups

    def value(item: JumpOutcome, move: LaterMove | None, pick: Pick) -> float | None:
        if left_out_reason(item, True, "main") is not None or move is None:
            return None
        return pick(move)

    def lists(pick: Pick) -> tuple[list[float | None], list[list[float | None]]]:
        own = [value(i, m, pick) for i, m in zip(view.outcomes, jump_moves, strict=True)]
        others = [
            [value(view.study.matches.outcomes[p], match_moves[p], pick) for p in group]
            for group in groups
        ]
        return own, others

    band = settings.same_band
    picks: dict[str, Pick] = {
        "higher": lambda move: float(move.at_end > band),
        "about_the_same": lambda move: float(-band <= move.at_end <= band),
        "lower": lambda move: float(move.at_end < -band),
    }
    found: dict[str, Any] = {
        name: judged_lists(view, *lists(pick), settings.few) for name, pick in picks.items()
    }
    for name, pick in (
        ("return_at_end", lambda move: move.at_end),
        ("highest_rise", lambda move: move.highest),
    ):
        own, others = lists(pick)
        pairs = [pair for pair in make_pairs(own, others) if pair.others is not None]
        rows = [(view.quarters[pair.place], pair.own, 1.0) for pair in pairs]
        other_rows = [
            (view.quarters[pair.place], match, 1 / pair.matches)
            for pair in pairs
            for match in others[pair.place]
            if match is not None
        ]
        gaps = [
            (view.quarters[p.place], p.own - p.others, 1.0) for p in pairs if p.others is not None
        ]
        found[name] = {
            "jumps": len(rows),
            "median": weighted_median((v, w) for _, v, w in rows),
            "median_range": ends(interval_of_median(rows, view.how)),
            "match_median": weighted_median((v, w) for _, v, w in other_rows),
            "match_median_range": ends(interval_of_median(other_rows, view.how)),
            "median_gap": weighted_median((v, w) for _, v, w in gaps),
            "median_gap_range": ends(interval_of_median(gaps, view.how)),
            "mean": mean(v for _, v, _ in rows),
            "match_mean": mean(pair.others for pair in pairs if pair.others is not None),
            "largest": max(v for _, v, _ in rows),
            "smallest": min(v for _, v, _ in rows),
            "by_period": {
                name_: weighted_median(
                    (p.own, 1.0) for p in pairs if view.periods[p.place] == name_
                )
                for name_ in PERIODS
            },
        }
    return found


def swing_masks(
    view: View, data: OpenData, rules: Definitions, settings: OutcomeCheckSettings
) -> list[list[bool]]:
    """For each match, whether its daily swings were like those of its jump."""
    table = add_swings(data.table, rules, settings.swing_min_moves)
    keys = ["stock_id", "day"]

    def swings(days: pl.DataFrame) -> list[float | None]:
        found = days.select(keys).join(table, on=keys, how="left", maintain_order="left")
        return found["swing"].to_list()

    own, others = swings(view.study.jumps.days), swings(view.study.matches.days)
    return [
        [similar_swing(own[place], others[p], settings.swing_factor) for p in group]
        for place, group in enumerate(view.study.groups)
    ]


def leave_out(view: View) -> dict[str, Any]:
    """The main result without each year, and without each month."""
    own, others = view.lists(CRASH)
    years = []
    for year in sorted(set(view.years)):
        keep = [y != year for y in view.years]
        years.append({"name": f"without {year}", **flat(view.compare_lists(own, others, keep))})
    pairs = make_pairs(own, others)
    gaps = [(view.months[p.place], p.own - p.others) for p in pairs if p.others is not None]
    months = {}
    for month in sorted({name for name, _ in gaps}):
        months[month] = mean(gap for name, gap in gaps if name != month)
    low, high = min(months, key=months.__getitem__), max(months, key=months.__getitem__)
    return {
        "years": years,
        "months": len(months),
        "lowest_without_month": [low, months[low]],
        "highest_without_month": [high, months[high]],
    }


def bias_of(sets: Sequence[dict[str, Any]], settings: OutcomeCheckSettings) -> dict[str, Any]:
    """Apply the line of the plan: our comparison is biased if fake jumps show a difference."""

    def average(outcome: str) -> float:
        return float(mean(line[outcome]["difference"] for line in sets))

    def off(outcome: str) -> int:
        spans = [line[outcome]["difference_range"] for line in sets]
        return sum(span is None or span[0] > 0 or span[1] < 0 for span in spans)

    biased = abs(average("crash")) > settings.fake_limit or off("crash") > settings.fake_ranges_off
    return {
        "average_crash": average("crash"),
        "average_trapped": average("trapped"),
        "ranges_off_crash": off("crash"),
        "ranges_off_trapped": off("trapped"),
        "biased": biased,
    }


def fake_results(
    view: View,
    data: OpenData,
    base: JumpList,
    run: Run,
    rules: Definitions,
    settings: OutcomeCheckSettings,
) -> dict[str, Any]:
    """Run the comparison for ordinary stocks that are treated as jumps."""
    own, others = view.lists(CRASH)
    used = [pair.others is not None for pair in make_pairs(own, others)]
    places = [pair.place for pair, ok in zip(make_pairs(own, others), used, strict=True) if ok]
    chosen = view.study.jumps.days[places]
    pool = ordinary_stocks(data, base, rules)
    sets = []
    for number in range(settings.fake_sets):
        fakes = draw_fakes(chosen, pool, settings.seed + number)
        fake = View(fake_study(data, base, fakes, run, rules), view.how)
        line: dict[str, Any] = {"fakes": fakes.height}
        for outcome, value in (("crash", CRASH), ("trapped", TRAPPED)):
            line[outcome] = flat(fake.compare(value))
        if number == 0:
            line["judged"] = judged(fake, CRASH, settings.few)
            line["winners"] = winners(fake, settings)
        sets.append(line)

    return {"sets": sets, **bias_of(sets, settings)}


def matches_that_jump(view: View, base: JumpList) -> dict[str, int]:
    """Count the used matches that start a jump of their own inside their window."""
    later: dict[str, list[int]] = {}
    for stock, day in base.every_jump.select("stock_id", "day").iter_rows():
        later.setdefault(stock, []).append(day)
    own, _ = view.lists(CRASH)
    used = jumped = 0
    stocks = view.study.matches.days["stock_id"].to_list()
    for place, group in enumerate(view.study.groups):
        if own[place] is None:
            continue
        for p in group:
            item = view.study.matches.outcomes[p]
            if left_out_reason(item, True, "main") is not None or item.window_end is None:
                continue
            used += 1
            days = later.get(stocks[p], [])
            jumped += any(item.jump_day < day <= item.window_end for day in days)
    return {"used": used, "jumped": jumped}


def overlap_count(view: View) -> int:
    """Used jumps whose window starts before an earlier window of the same stock has ended."""
    by_stock: dict[str, list[int]] = {}
    for place, stock in enumerate(view.stocks):
        by_stock.setdefault(stock, []).append(place)
    total = 0
    for places in by_stock.values():
        items = [view.outcomes[place] for place in places]
        spans = [
            (i.entry_day, i.window_end)
            if i.entry_day is not None and i.window_end is not None
            else None
            for i in items
        ]
        flags = overlapping(spans)
        total += sum(
            flag and left_out_reason(item, True, "main") is None
            for flag, item in zip(flags, items, strict=True)
        )
    return total


def model_counts(view: View, settings: OutcomeCheckSettings) -> dict[str, dict[str, Any]]:
    """Bad cases in the usable jumps of train and tune, against the limits of the plan."""
    found = {}
    for outcome, value in (("crash", CRASH), ("trapped", TRAPPED)):
        own = [value(item) for item in view.outcomes]
        line: dict[str, Any] = {}
        for name in PERIODS:
            known = [
                v for v, p in zip(own, view.periods, strict=True) if v is not None and p == name
            ]
            line[f"{name}_jumps"], line[f"{name}_bad"] = len(known), int(sum(known))
        line["enough"] = all(line[f"{n}_bad"] >= settings.model_cases[n] for n in PERIODS)
        found[outcome] = line
    return found


def all_results(
    data: OpenData,
    base: JumpList,
    study: Study,
    dropped: int,
    rules: Definitions,
    settings: OutcomeCheckSettings,
) -> dict[str, Any]:
    """Every planned number. Nothing here depends on the clock or on the computer."""
    how = Resampling(settings.resamples, settings.tail, settings.seed)
    view, few = View(study, how), settings.few
    days = study.jumps.days
    heavy = days["heavy_3x"].to_list()
    crash, trapped = (view.lists(value)[0] for value in (CRASH, TRAPPED))
    kept = [left_out_reason(item, True, "main") is None for item in view.outcomes]
    others = [
        (item, view.quarters[place])
        for place, group in enumerate(view.others)
        if kept[place]
        for item in group
    ]
    used_matches = [
        (item, quarter) for item, quarter in others if left_out_reason(item, True, "main") is None
    ]
    waited = waited_jumps(data.table, days, rules)
    similar = swing_masks(view, data, rules, settings)

    def exits(rows: Sequence[tuple[JumpOutcome, str]], group: str) -> dict[str, Any]:
        some = [(item, quarter) for item, quarter in rows if item.result_group == group]
        return exit_results(
            [item for item, _ in some], [quarter for _, quarter in some], how, settings.bad_gap
        )

    own_kept = [
        (item, quarter)
        for item, quarter, ok in zip(view.outcomes, view.quarters, kept, strict=True)
        if ok
    ]
    match_items = [item for item, _ in others]
    return {
        "rules_version": rules.version,
        "dropped_at_period_end": dropped,
        "quarters": len(set(view.quarters)),
        "quarters_by_period": {
            name: len({q for q, p in zip(view.quarters, view.periods, strict=True) if p == name})
            for name in PERIODS
        },
        "path": path_counts(view),
        "match_path": match_counts(view),
        "overlapping_windows": overlap_count(view),
        "main": judged(view, CRASH, few),
        "main_by_half_year": flat(view.compare(CRASH, groups=view.halves)),
        "main_by_month": flat(view.compare(CRASH, groups=view.months)),
        "main_by_stock": flat(view.compare(CRASH, groups=view.stocks)),
        "leave_out": leave_out(view),
        "trapped": judged(view, TRAPPED, few),
        "trapped_cheap": judged(view, outcome_value("trapped_cheap"), few),
        "trapped_counts": {
            group: {
                "jumps": trapped_counts(view.outcomes, group),
                "matches": trapped_counts(match_items, group),
            }
            for group in ("main", "cheap", "earlier")
        },
        "pattern": pattern_results(view, heavy, few),
        "heavy_crash": split_rates(view, crash, heavy, few),
        "heavy_trapped": split_rates(view, trapped, heavy, few),
        "heavy_main_crash": split_rates(
            view,
            [c if t is not None else None for c, t in zip(crash, trapped, strict=True)],
            heavy,
            few,
        ),
        "trapped_by_crash": split_rates(
            view, trapped, [None if value is None else bool(value) for value in crash], few
        ),
        "exit": {
            group: {"jumps": exits(own_kept, group), "matches": exits(used_matches, group)}
            for group in ("main", "cheap")
        },
        "exit_earlier_counts": {
            side: {
                name: number
                for name, number in exits(rows, "earlier").items()
                if name in ("windows", "decided", "sold", "no_exit")
            }
            for side, rows in (("jumps", own_kept), ("matches", used_matches))
        },
        "stops": {
            "jumps": stop_counts(view.outcomes),
            "matches": stop_counts(match_items),
            "rate": judged(view, stopped(False), few),
            "rate_without_mass_stops": judged(view, stopped(True), few),
            "never_enterable_and_stopped": sum(
                item.status == "not_enterable" and item.stopped == "stopped"
                for item in view.outcomes
            ),
        },
        "winners": winners(view, settings),
        "breakdowns": breakdowns(view, settings),
        "versions": version_results(view, few),
        "sensitivity": sensitivity_results(data, base, rules, how, few),
        "swings": {
            "crash": judged(view, CRASH, few, None, similar),
            "trapped": judged(view, TRAPPED, few, None, similar),
            "matches": sum(map(len, similar)),
            "similar": sum(map(sum, similar)),
        },
        "waited": {
            "jumps": sum(waited),
            "used": sum(both(waited, kept)),
            "crash_without": judged(view, CRASH, few, [not w for w in waited]),
            "trapped_without": judged(view, TRAPPED, few, [not w for w in waited]),
        },
        "matches_that_jump": matches_that_jump(view, base),
        "fakes": fake_results(view, data, base, study.run, rules, settings),
        "model": model_counts(view, settings),
    }
