"""Find the jumps again, with other tools and other steps.

This file must not import anything from the project. It reads the rule numbers from the YAML file
itself, uses plain Python instead of polars, and follows docs/definitions.md, rules 5 to 8, as they
stand in version 1.1.0.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

COLUMNS = ["stock_id", "date", "day", "traded", "in_top_list", "last_raw_close", "adj_close"]


@dataclass
class History:
    """One stock, one entry per trading day, starting on day `first`."""

    first: int
    traded: list[bool] = field(default_factory=list)
    top: list[bool | None] = field(default_factory=list)
    raw: list[float] = field(default_factory=list)
    adjusted: list[float] = field(default_factory=list)


@dataclass
class Recount:
    """What the second method found."""

    jumps: dict[tuple[str, int], float]
    dates: dict[int, date]
    market: dict[int, float | None]
    stocks_used: dict[int, int]


def read_histories(files: list[Path], until: date) -> tuple[dict[str, History], dict[int, date]]:
    """Read company rows up to and including `until`, in day order for each stock."""
    stocks: dict[str, History] = {}
    dates: dict[int, date] = {}
    for file in sorted(files):
        table = pq.read_table(file, columns=[*COLUMNS, "is_company"])
        table = table.filter(
            pc.and_(table["is_company"], pc.less_equal(table["date"], until))
        ).sort_by([("day", "ascending"), ("stock_id", "ascending")])
        columns = [table[name].to_pylist() for name in COLUMNS]
        for stock, when, day, traded, top, raw, adjusted in zip(*columns, strict=True):
            dates[day] = when
            history = stocks.setdefault(stock, History(first=day))
            if day != history.first + len(history.traded):
                raise ValueError(f"{stock} has a hole before day {day}")
            history.traded.append(traded)
            history.top.append(top)
            history.raw.append(raw)
            history.adjusted.append(adjusted)
    return stocks, dates


def small_days(stock: History, rule: dict[str, Any]) -> list[bool]:
    """Say for each day if the stock was small."""
    small = []
    running = 0
    for i, traded in enumerate(stock.traded):
        running += traded
        if i >= rule["lookback_days"]:
            running -= stock.traded[i - rule["lookback_days"]]
        small.append(
            i + 1 >= rule["min_history_days"]
            and running >= rule["min_traded_days"]
            and stock.top[i] is False
            and stock.raw[i] >= rule["min_raw_close"]
        )
    return small


def middle(values: list[float]) -> float:
    """The median."""
    ordered = sorted(values)
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def market_by_day(
    stocks: dict[str, History], small: dict[str, list[bool]], days: list[int], back: int, least: int
) -> tuple[dict[int, float | None], dict[int, int]]:
    """Rule 6: the middle 30-day return of the stocks that were small on day t-30.

    A stock counts on day t if it traded on day t. `returns[t]` collects its return since day t-30.
    """
    returns: dict[int, list[float]] = {day: [] for day in days}
    for name, stock in stocks.items():
        for start, was_small in enumerate(small[name][:-back]):
            end = start + back
            if was_small and stock.traded[end]:
                growth = stock.adjusted[end] / stock.adjusted[start]
                returns[stock.first + end].append(growth - 1)
    market = {day: middle(v) if len(v) >= least else None for day, v in returns.items()}
    return market, {day: len(values) for day, values in returns.items()}


def stock_jumps(
    stock: History, small: list[bool], market: dict[int, float | None], rule: dict[str, Any]
) -> list[tuple[int, float]]:
    """Rules 7 and 8: list the jumps of one stock as day and excess return.

    A stock is in a jump on a day if its own return and its excess return are both high enough. Days
    without a trade, and days without a market return, say nothing.
    """
    back, noise = rule["return_days"], rule["tolerance"]
    excess: dict[int, float] = {}
    in_jump: dict[int, bool] = {}
    for i in range(back, len(stock.traded)):
        typical = market[stock.first + i]
        if not stock.traded[i] or typical is None:
            continue
        own = stock.adjusted[i] / stock.adjusted[i - back] - 1
        excess[i] = own - typical
        in_jump[i] = (
            own + noise >= rule["own_threshold"] and excess[i] + noise >= rule["excess_threshold"]
        )
    found: list[int] = []
    for i, inside in in_jump.items():
        if not inside or not small[i - rule["eligibility_lag_days"]]:
            continue
        if found:
            between = [in_jump[j] for j in range(found[-1] + 1, i) if j in in_jump]
            if i - found[-1] < rule["wait_days"] or all(between):
                continue
        found.append(i)
    return [(stock.first + i, excess[i]) for i in found]


def recount(files: list[Path], rules_file: Path, until: date) -> Recount:
    """Find every jump up to `until`. Later rows are never read into memory."""
    rules = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    if until >= next(p["start"] for p in rules["periods"]["list"] if p["name"] == "test"):
        raise ValueError(f"{until} is in the test period, which is sealed")
    stocks, dates = read_histories(files, until)
    days = sorted(dates)
    small = {name: small_days(stock, rules["small_stock"]) for name, stock in stocks.items()}
    least = rules["market_return"]["min_stocks"]
    rule = {**rules["jump"], "tolerance": rules["numeric"]["comparison_tolerance"]}
    market, used = market_by_day(stocks, small, days, rule["return_days"], least)
    jumps = {
        (name, day): excess
        for name, stock in stocks.items()
        for day, excess in stock_jumps(stock, small[name], market, rule)
    }
    return Recount(jumps=jumps, dates=dates, market=market, stocks_used=used)
