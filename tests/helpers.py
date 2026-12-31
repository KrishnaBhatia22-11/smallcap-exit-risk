"""Tiny made-up tables shared by the rule tests. No real price is used anywhere."""

from collections.abc import Sequence
from datetime import date, timedelta

import polars as pl

from exitrisk.outcomes.path import StockPath

START = date(2024, 1, 1)  # A Monday.
ISIN = "INE000A01011"


def weekdays(count: int, start: date = START) -> list[date]:
    """Return consecutive Monday-to-Friday dates."""
    days: list[date] = []
    day = start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def path(
    closes: Sequence[float | None],
    upper: Sequence[int] = (),
    lower: Sequence[int] = (),
    market_days: int | None = None,
    low_confidence: Sequence[int] = (),
) -> StockPath:
    """Build one stock from day 0. None means no row that day. Prices are carried forward."""
    carried: list[float] = []
    for close in closes:
        carried.append(carried[-1] if close is None else close)
    return StockPath(
        first_day=0,
        adj_close=carried,
        traded=[close is not None for close in closes],
        upper_locked=[day in upper for day in range(len(closes))],
        lower_locked=[day in lower for day in range(len(closes))],
        low_confidence=[day in low_confidence for day in range(len(closes))],
        market_days=len(closes) if market_days is None else market_days,
    )


def price_rows(
    dates: Sequence[date],
    closes: Sequence[float | None],
    stock_id: str = ISIN,
    factor: float = 1.0,
) -> pl.DataFrame:
    """Build source rows for one stock. A None close means the row does not exist."""
    rows = [(day, close) for day, close in zip(dates, closes, strict=True) if close is not None]
    return pl.DataFrame(
        {
            "stock_id": [stock_id] * len(rows),
            "date": [day for day, _ in rows],
            "open": [close for _, close in rows],
            "high": [close for _, close in rows],
            "low": [close for _, close in rows],
            "close": [close for _, close in rows],
            "prev_close": [close for _, close in rows],
            "volume": [100] * len(rows),
            "adj_factor_cumulative": [factor] * len(rows),
            "adj_close": [close * factor for _, close in rows],
        }
    )
