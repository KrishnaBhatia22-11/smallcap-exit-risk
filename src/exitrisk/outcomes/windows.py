"""Work out the outcome of many jumps or comparison stocks, and write one row for each.

Every column whose name starts with `future_` is known only after the jump day. It may never become
a feature.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import polars as pl

from exitrisk.config import Definitions
from exitrisk.evaluate.runs import Run
from exitrisk.outcomes.exclusions import StockEvent
from exitrisk.outcomes.jump import JumpOutcome, evaluate_jump
from exitrisk.outcomes.later import LaterMove, later_move
from exitrisk.outcomes.path import StockPath

FUTURE = "future_"
COMPLETE = "complete"


@dataclass(frozen=True)
class Market:
    """What the outcome rules need to know about every stock up to the last open day."""

    paths: Mapping[str, StockPath]
    dates: Sequence[date]
    events: Mapping[str, Sequence[StockEvent]]


@dataclass(frozen=True)
class Windows:
    """Stock-days and what followed them, in the same order as the rows of `days`."""

    days: pl.DataFrame
    outcomes: list[JumpOutcome]
    moves: list[LaterMove | None]


def events_by_stock(events: pl.DataFrame, last_date: date) -> dict[str, list[StockEvent]]:
    """Group the events. An event is placed on the next trade after its official date.

    If that trade comes after the last day, the placement itself would use the future. Then the run
    stops, and somebody has to look.
    """
    if events.filter(pl.col("date") > last_date).height:
        raise ValueError("there are events after the last open day")
    grouped: dict[str, list[StockEvent]] = defaultdict(list)
    for stock, day, kind in events.select("stock_id", "day", "kind").iter_rows():
        grouped[stock].append(StockEvent(day, kind))
    return grouped


def marks_of(late: bool, cheap_locks: bool) -> frozenset[str]:
    """The marks of rule 26 by name."""
    return frozenset(
        name for name, carried in (("late", late), ("cheap_locks", cheap_locks)) if carried
    )


def follow(days: pl.DataFrame, market: Market, run: Run, rules: Definitions) -> Windows:
    """Apply every outcome rule to each row.

    `days` needs `stock_id`, `day` and `last_raw_close`. The columns `late` and
    `heavy_only_cheap_locks` are the marks of a jump. A comparison stock has none.
    """
    marked = "late" in days.columns
    names = ["stock_id", "day", "last_raw_close"]
    outcomes, moves = [], list[LaterMove | None]()
    marks = (
        days.select("late", "heavy_only_cheap_locks").rows()
        if marked
        else [(False, False)] * days.height
    )
    for (stock, day, close), (late, cheap) in zip(
        days.select(names).iter_rows(), marks, strict=True
    ):
        path = market.paths[stock]
        item = evaluate_jump(
            path,
            day,
            market.dates,
            market.events.get(stock, ()),
            rules,
            raw_close=close,
            window_days=run.window_days,
            crash_fall=run.crash_fall,
            marks=marks_of(late, cheap),
        )
        outcomes.append(item)
        if item.status == COMPLETE and item.entry_day is not None and item.window_end is not None:
            moves.append(later_move(path, item.entry_day, item.window_end))
        else:
            moves.append(None)
    return Windows(days, outcomes, moves)


def future_columns(windows: Windows, market: Market) -> pl.DataFrame:
    """One row per window, and only columns that know the future."""
    rows = []
    stocks = windows.days["stock_id"].to_list()
    for stock, item, move in zip(stocks, windows.outcomes, windows.moves, strict=True):
        path, gap = market.paths[stock], item.exit
        entry = item.entry_day
        rows.append(
            {
                "status": item.status,
                "entry_day": entry,
                "entry_date": None if entry is None else market.dates[entry],
                "entry_price": None if entry is None else path.price(entry),
                "window_end": item.window_end,
                "crashed": item.crashed,
                "crash_day": item.crash_day,
                "trapped": item.trapped,
                "trapped_from_silent_tail": item.trapped_depends_on_silent_tail,
                "trapped_from_low_confidence": item.trapped_depends_on_low_confidence,
                "no_trade_only_run": item.no_trade_only_run,
                "stop_status": item.stopped,
                "mass_stop": item.mass_stop,
                "silent_days_at_end": item.silent_days_at_end,
                "exit_status": None if gap is None else gap.status,
                "decision_day": None if gap is None else gap.decision_day,
                "exit_day": None if gap is None else gap.exit_day,
                "exit_gap": None if gap is None else gap.gap,
                "days_remaining": None if gap is None else gap.days_remaining,
                "weekly": item.weekly,
                "weekly_or_silent": item.weekly_or_silent,
                "other_action": item.exclusions.other_action,
                "demerger": item.exclusions.demerger,
                "price_break": item.exclusions.price_break,
                "buyback": "buyback" in item.exclusions.kinds,
                "return_at_end": None if move is None else move.at_end,
                "highest_rise": None if move is None else move.highest,
            }
        )
    empty = {
        "status": pl.String,
        "entry_day": pl.Int64,
        "entry_date": pl.Date,
        "entry_price": pl.Float64,
        "window_end": pl.Int64,
        "crashed": pl.Boolean,
        "crash_day": pl.Int64,
        "trapped": pl.Boolean,
        "trapped_from_silent_tail": pl.Boolean,
        "trapped_from_low_confidence": pl.Boolean,
        "no_trade_only_run": pl.Boolean,
        "stop_status": pl.String,
        "mass_stop": pl.Boolean,
        "silent_days_at_end": pl.Int64,
        "exit_status": pl.String,
        "decision_day": pl.Int64,
        "exit_day": pl.Int64,
        "exit_gap": pl.Float64,
        "days_remaining": pl.Int64,
        "weekly": pl.Boolean,
        "weekly_or_silent": pl.Boolean,
        "other_action": pl.Boolean,
        "demerger": pl.Boolean,
        "price_break": pl.Boolean,
        "buyback": pl.Boolean,
        "return_at_end": pl.Float64,
        "highest_rise": pl.Float64,
    }
    return pl.DataFrame(rows, schema=empty).rename(lambda name: FUTURE + name)
