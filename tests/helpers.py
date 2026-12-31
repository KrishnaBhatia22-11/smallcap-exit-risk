"""Tiny made-up tables shared by the rule tests. No real price is used anywhere."""

import random
from collections.abc import Sequence
from datetime import date, timedelta

import polars as pl

from exitrisk.clean.calendar import fill_no_trade_days, trading_calendar
from exitrisk.config import EventKind, load_definitions
from exitrisk.outcomes.exclusions import StockEvent
from exitrisk.outcomes.jump import JumpOutcome, evaluate_jump
from exitrisk.outcomes.path import StockPath

RULES = load_definitions()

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
    came_back_later: bool = False,
    mass_stop: bool = False,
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
        came_back_later=came_back_later,
        mass_stop=mass_stop,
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
            "turnover": [close * 100 for _, close in rows],
            "adj_factor_cumulative": [factor] * len(rows),
            "adj_close": [close * factor for _, close in rows],
        }
    )


def market_of(days: list[date], **stocks: Sequence[float | None]) -> pl.DataFrame:
    """A quiet market of 30 small stocks, plus the stocks under test, in source-row form."""
    quiet = [price_rows(days, [50.0] * len(days), f"QUIET{n}") for n in range(30)]
    return pl.concat(quiet + [price_rows(days, prices, name) for name, prices in stocks.items()])


def study_panel(
    rows: pl.DataFrame,
    top: dict[str, set[date]] | None = None,
    days_without_list: Sequence[date] = (),
) -> pl.DataFrame:
    """Fill the rows and add what the small-stock rule needs. Every stock is a company."""
    panel = fill_no_trade_days(rows, trading_calendar(rows)).with_columns(is_company=pl.lit(True))
    members = [(name, day) for name, days in (top or {}).items() for day in days]
    listed = pl.DataFrame(
        members, schema={"stock_id": pl.String, "date": pl.Date}, orient="row"
    ).with_columns(in_top_list=pl.lit(True))
    panel = panel.join(listed, on=["stock_id", "date"], how="left").with_columns(
        in_top_list=pl.when(pl.col("date").is_in(list(days_without_list)))
        .then(None)
        .otherwise(pl.col("in_top_list").fill_null(False))
    )
    return panel


def random_prices(source: random.Random, length: int) -> list[float | None]:
    price, prices = 20.0, list[float | None]()
    for _ in range(length):
        price = max(3.0, price * (1 + source.choice([-0.05, -0.02, 0.0, 0.02, 0.05, 0.10])))
        prices.append(None if source.random() < 0.15 else round(price, 2))
    prices[0] = 20.0
    return prices


def outcome(
    closes: Sequence[float | None],
    start: date = START,
    event: EventKind | None = None,
    raw_close: float = 100.0,
    marks: Sequence[str] = (),
    **extra: object,
) -> JumpOutcome:
    """Evaluate one stock whose jump is on day 0, with the base rules."""
    stock = path(closes, **extra)  # type: ignore[arg-type]
    return evaluate_jump(
        stock,
        0,
        weekdays(stock.market_days, start),
        [] if event is None else [StockEvent(20, event)],
        RULES,
        raw_close=raw_close,
        window_days=RULES.outcome.window_days,
        crash_fall=RULES.outcome.crash_fall,
        marks=marks,
    )
