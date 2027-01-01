"""Questions that came up after the first results were seen. None can support a main claim.

Most come from the reviewer. They are kept apart from the planned results on purpose.
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from statistics import median
from typing import Any

import polars as pl

from exitrisk.config import Definitions
from exitrisk.evaluate.paired import make_pairs
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.evaluate.swings import add_swings
from exitrisk.ingest.download import AddedLaterSettings, OutcomeCheckSettings
from exitrisk.jumps.comparison import find_matches
from exitrisk.outcomes.build import JumpList, OpenData, run_study
from exitrisk.outcomes.jump import JumpOutcome
from exitrisk.outcomes.path import StockPath
from exitrisk.reporting.outcome_results import (
    CRASH,
    TRAPPED,
    View,
    flat,
    judged,
    judged_lists,
    split_rates,
)

EVERY_MATCH = 1_000_000


def rise_swings(table: pl.DataFrame, rules: Definitions, least_moves: int) -> pl.DataFrame:
    """Add `rise_swing`: the standard deviation of the daily moves over days t-29 to t.

    These are the days of the rise itself. So the jump raises its own swing.
    """
    close = pl.col("adj_close")
    return (
        table.select("stock_id", "day", "adj_close")
        .sort("stock_id", "day")
        .with_columns(move=close / close.shift(1).over("stock_id") - 1)
        .select(
            "stock_id",
            "day",
            rise_swing=pl.col("move")
            .rolling_std(rules.activity.rise_days, min_samples=least_moves)
            .over("stock_id"),
        )
    )


def matches_that_swing_alike(
    data: OpenData, base: JumpList, rules: Definitions, factor: float, least_moves: int
) -> pl.DataFrame:
    """Draw new matches: the locked rule, and daily swings during the rise within this factor."""
    wide = rules.model_copy(
        update={"comparison": rules.comparison.model_copy(update={"max_matches": EVERY_MATCH})}
    )
    swings = rise_swings(data.table, rules, least_moves)
    other = swings.rename({"stock_id": "match_id", "rise_swing": "match_swing"})
    apart = pl.max_horizontal("rise_swing", "match_swing") / pl.min_horizontal(
        "rise_swing", "match_swing"
    )
    line = rules.jump.excess_threshold
    return (
        find_matches(data.table, base.every_jump.select("stock_id", "date", "day"), wide, line)
        .join(base.jumps.select("stock_id", "day"), on=["stock_id", "day"], how="semi")
        .join(swings, on=["stock_id", "day"], how="left")
        .join(other, on=["match_id", "day"], how="left")
        .filter((pl.min_horizontal("rise_swing", "match_swing") > 0) & (apart <= factor))
        .sort("day", "stock_id", "rank")
        .with_columns(rank=pl.int_range(1, pl.len() + 1).over("stock_id", "day"))
        .filter(pl.col("rank") <= rules.comparison.max_matches)
        .drop("rise_swing", "match_swing")
    )


def swing_medians(
    view: View, data: OpenData, rules: Definitions, least_moves: int
) -> list[dict[str, object]]:
    """The middle daily swing of jumps and matches, before the rise and during it."""
    before = add_swings(data.table, rules, least_moves).rename({"swing": "value"})
    during = rise_swings(data.table, rules, least_moves).rename({"rise_swing": "value"})
    sides = (("middle jump", view.study.jumps.days), ("middle match", view.study.matches.days))
    rows: list[dict[str, object]] = []
    for name, table in (("before the rise", before), ("during the rise", during)):
        line: dict[str, object] = {"daily swings": name}
        for side, days in sides:
            known = days.select("stock_id", "day").join(table, on=["stock_id", "day"])
            line[side] = f"{median(known['value'].drop_nulls().to_list()):.1%}"
        rows.append(line)
    return rows


def trap_days(path: StockPath, item: JumpOutcome, rules: Definitions) -> list[int]:
    """The third blocked day of every run that traps a holder."""
    if not item.trapped or item.entry_day is None or item.window_end is None:
        return []
    need, run, found = rules.outcome.trapped_run_days, list[int](), list[int]()
    for day in range(item.entry_day + 1, item.window_end + 2):
        inside = day <= item.window_end
        if inside and (path.is_lower_locked(day) or not path.did_trade(day)):
            run.append(day)
            continue
        if len(run) >= need and any(path.is_lower_locked(d) for d in run):
            found.append(run[need - 1])
        run = []
    return found


def below_entry(view: View, data: OpenData, rules: Definitions, few: int) -> dict[str, Any]:
    """Trapped holders who were already below entry: in the first trap, or in any trap."""
    other = view.study.matches.days["stock_id"].to_list()

    def compared(traps: int | None) -> dict[str, Any]:
        def lost(stock: str, item: JumpOutcome) -> float | None:
            value = TRAPPED(item)
            if not value or item.entry_day is None:
                return value
            path = data.market.paths[stock]
            entry = path.price(item.entry_day)
            return float(any(path.price(d) < entry for d in trap_days(path, item, rules)[:traps]))

        study = view.study
        own = [lost(s, i) for s, i in zip(view.stocks, view.outcomes, strict=True)]
        others = [
            [lost(other[p], study.matches.outcomes[p]) for p in group] for group in study.groups
        ]
        return judged_lists(view, own, others, few)

    trapped = sum(bool(TRAPPED(item)) for item in view.outcomes)
    first = compared(1)
    return {
        "trapped": trapped,
        "not_below_entry": trapped - int(first["together"]["all_bad"]),
        "compared": first,
        "any_trap": compared(None),
    }


def levels_of(data: OpenData) -> dict[tuple[str, int], float]:
    """The price limit of every lower-locked day."""
    return {
        (stock, day): level
        for stock, day, level in data.table.filter(pl.col("lower_locked"))
        .select("stock_id", "day", "limit_level")
        .iter_rows()
    }


def first_locked_level(
    stock: str,
    item: JumpOutcome,
    path: StockPath,
    levels: dict[tuple[str, int], float],
    rules: Definitions,
) -> float | None:
    """The limit of the first locked day in the first run that traps a holder, above 0."""
    since = trap_days(path, item, rules)
    if not since or item.window_end is None:
        return None
    first = since[0] - rules.outcome.trapped_run_days + 1
    days = range(first, item.window_end + 1)
    return abs(next(levels[stock, day] for day in days if (stock, day) in levels))


def locked_levels(view: View, data: OpenData, rules: Definitions) -> dict[str, int]:
    """Main trapped jumps by the price limit of the first locked day in their run."""
    levels = levels_of(data)
    found = Counter[str]()
    for stock, item in zip(view.stocks, view.outcomes, strict=True):
        if not TRAPPED(item):
            continue
        level = first_locked_level(stock, item, data.market.paths[stock], levels, rules)
        assert level is not None
        found[f"{level:.0%}"] += 1
    return dict(sorted(found.items()))


def first_jumps(stocks: Sequence[str]) -> list[bool]:
    """Marks the first jump of each stock. The list is in order of day."""
    seen = set[str]()
    marks = []
    for stock in stocks:
        marks.append(stock not in seen)
        seen.add(stock)
    return marks


def concentration(view: View, strongest: int) -> dict[str, Any]:
    """How much of the crash difference comes from a few quarters."""
    own, others = view.lists(CRASH)
    gaps: dict[str, float] = defaultdict(float)
    for pair in make_pairs(own, others):
        if pair.others is not None:
            gaps[view.quarters[pair.place]] += pair.own - pair.others
    order = sorted(gaps, key=lambda name: (-gaps[name], name))
    top = order[:strongest]
    rest = [quarter not in top for quarter in view.quarters]
    bad = Counter(
        quarter
        for quarter, value, period in zip(view.quarters, own, view.periods, strict=True)
        if value and period == "tune"
    )
    worst = max(sorted(bad), key=bad.__getitem__, default="")
    return {
        "quarters": top,
        "share": sum(gaps[name] for name in top) / sum(gaps.values()),
        "without": flat(view.compare_lists(own, others, rest)),
        "tune_worst_quarter": worst,
        "tune_worst_bad": bad[worst],
        "tune_bad": sum(bad.values()),
        "tune_worst_jumps": sum(
            quarter == worst and value is not None
            for quarter, value in zip(view.quarters, own, strict=True)
        ),
    }


def added_results(
    data: OpenData,
    base: JumpList,
    view: View,
    rules: Definitions,
    settings: OutcomeCheckSettings,
    later: AddedLaterSettings,
) -> dict[str, Any]:
    """Every number of the part called "Added later", except the extra range check."""
    few = settings.few
    days = view.study.jumps.days
    alike = matches_that_swing_alike(
        data, base, rules, later.rise_swing_factor, settings.swing_min_moves
    )
    calm = View(run_study(data, base.jumps, alike, sensitivity_runs(rules)[0], rules), view.how)
    level = rules.activity.turnover_multiple - rules.numeric.comparison_tolerance
    busy = [None if v is None else v >= level for v in days["turnover_multiple"].to_list()]
    locked = [v >= rules.activity.upper_locked_days for v in days["upper_locked_days"].to_list()]
    crash, trapped = view.lists(CRASH)[0], view.lists(TRAPPED)[0]
    first = first_jumps(view.stocks)
    used = [
        stock
        for stock, item in zip(
            view.study.matches.days["stock_id"].to_list(), view.study.matches.outcomes, strict=True
        )
        if CRASH(item) is not None
    ]
    return {
        "matched_stocks": len(set(used)),
        "swing_medians": swing_medians(view, data, rules, settings.swing_min_moves),
        "rise_swings": {
            "matches": alike.height,
            "crash": judged(calm, CRASH, few),
            "trapped": judged(calm, TRAPPED, few),
        },
        "activity": {
            "turnover_crash": split_rates(view, crash, busy, few),
            "turnover_trapped": split_rates(view, trapped, busy, few),
            "locked_crash": split_rates(view, crash, locked, few),
            "locked_trapped": split_rates(view, trapped, locked, few),
        },
        "below_entry": below_entry(view, data, rules, few),
        "locked_levels": locked_levels(view, data, rules),
        "first_jump": judged(view, CRASH, few, first),
        "concentration": concentration(view, later.strongest_quarters),
    }
