"""Find the jumps again, with other tools and other steps.

This file must not import anything from the project. It reads the rule numbers from the YAML file
itself, uses plain Python instead of polars, and follows docs/definitions.md, rules 5 to 8.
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
    stocks: dict[str, History], small: dict[str, list[bool]], days: list[int], least: int
) -> tuple[dict[int, float | None], dict[int, int]]:
    """The median one-day return of yesterday's small stocks that traded on both days."""
    returns: dict[int, list[float]] = {day: [] for day in days}
    for name, stock in stocks.items():
        flags = small[name]
        for i in range(1, len(stock.traded)):
            if flags[i - 1] and stock.traded[i - 1] and stock.traded[i]:
                change = stock.adjusted[i] / stock.adjusted[i - 1] - 1
                returns[stock.first + i].append(change)
    market = {day: middle(v) if len(v) >= least else None for day, v in returns.items()}
    return market, {day: len(values) for day, values in returns.items()}


def linked(market: dict[int, float | None], last: int, length: int) -> float | None:
    """Multiply the market returns of `length` days ending on day `last`."""
    total = 1.0
    for day in range(last - length + 1, last + 1):
        value = market.get(day)
        if value is None:
            return None
        total *= 1 + value
    return total - 1


def stock_jumps(
    stock: History, small: list[bool], market30: dict[int, float | None], rule: dict[str, Any]
) -> list[tuple[int, float]]:
    """List the jumps of one stock as day and excess return."""
    back, level = rule["return_days"], rule["excess_threshold"] - rule["tolerance"]
    known: list[tuple[int, float]] = []
    for i in range(back, len(stock.traded)):
        typical = market30[stock.first + i]
        if stock.traded[i] and typical is not None:
            known.append((i, stock.adjusted[i] / stock.adjusted[i - back] - 1 - typical))
    found: list[tuple[int, float]] = []
    for i, excess in known:
        if excess < level or not small[i - rule["eligibility_lag_days"]]:
            continue
        if found:
            last = found[-1][0]
            cooled = any(last < j < i and other < level for j, other in known)
            if i - last < rule["wait_days"] or not cooled:
                continue
        found.append((i, excess))
    return [(stock.first + i, excess) for i, excess in found]


def recount(files: list[Path], rules_file: Path, until: date) -> Recount:
    """Find every jump up to `until`. Later rows are never read into memory."""
    rules = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    stocks, dates = read_histories(files, until)
    days = sorted(dates)
    small = {name: small_days(stock, rules["small_stock"]) for name, stock in stocks.items()}
    least = rules["market_return"]["min_stocks"]
    market, used = market_by_day(stocks, small, days, least)
    rule = {**rules["jump"], "tolerance": rules["numeric"]["comparison_tolerance"]}
    market30 = {day: linked(market, day, rule["return_days"]) for day in days}
    jumps = {
        (name, day): excess
        for name, stock in stocks.items()
        for day, excess in stock_jumps(stock, small[name], market30, rule)
    }
    return Recount(jumps=jumps, dates=dates, market=market, stocks_used=used)
