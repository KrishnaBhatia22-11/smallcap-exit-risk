"""A small made-up dataset on disk, in the same form as data/processed. No real price is used."""

import random
from datetime import date
from pathlib import Path

import polars as pl

from exitrisk.clean.build_mark import KEY, rules_mark
from tests.helpers import RULES, weekdays

FIRST = date(2019, 1, 1)
DAYS = 1100  # Until March 2023, so every period has some days.
ROOT = "RISER"


def market_moves(seed: int) -> list[float]:
    """One move a day that all stocks share, so that the market return is not always 0."""
    source = random.Random(seed)
    return [source.choice([-0.006, -0.002, 0.003, 0.006]) for _ in range(DAYS)]


def made_up_closes(source: random.Random, wild: bool, market: list[float]) -> list[float | None]:
    """A walk in steps of 0, 2, 5 or 10%. Wild stocks sometimes rise for weeks and skip days."""
    price, rising, closes = 40.0, 0, list[float | None]()
    for shared in market:
        if wild and rising == 0 and source.random() < 0.006:
            rising = 14
        if rising:
            rising -= 1
            step = 0.05
        else:
            step = source.choice([-0.02, 0.0, 0.0, 0.02] if wild else [-0.01, 0.0, 0.0, 0.01])
            if wild and price > 80:
                step -= 0.02
        # Rising stocks keep a clean step of 5%, so that they still match a price limit.
        price = max(4.0, round(price * (1 + step + (0 if rising else shared)), 2))
        closes.append(None if wild and source.random() < 0.08 else price)
    closes[0] = 40.0
    closes[-1] = price
    return closes


def stock_rows(
    name: str, days: list[date], source: random.Random, wild: bool, market: list[float]
) -> pl.DataFrame:
    """Panel rows of one stock, with added no-trade rows."""
    closes = made_up_closes(source, wild, market)
    rows, last = [], None
    last_date: date | None = None
    for number, (day, close) in enumerate(zip(days, closes, strict=True)):
        traded = close is not None
        now = close if close is not None else last
        busy = source.randint(50, 150) * (6 if source.random() < 0.2 else 1)
        rows.append(
            {
                "stock_id": name,
                "date": day,
                "day": number,
                "traded": traded,
                "symbol": f"S{name}",
                "series": "EQ" if traded else None,
                "is_company": True,
                "high": close,
                "low": None if close is None else (close if wild else round(close * 0.99, 2)),
                "close": close,
                "prev_close": last if traded else None,
                "volume": busy if traded else 0,
                "turnover": float(busy * close) if close is not None else None,
                "adj_factor_cumulative": 1.0 if traded else None,
                "adj_close": now,
                "last_raw_close": now,
                "in_top_list": False,
                "last_traded_date": last_date if traded else None,
                "price_break": False,
                "limit_known": True,
            }
        )
        if traded:
            last, last_date = close, day
    return pl.DataFrame(rows, infer_schema_length=None)


def made_up_panel(seed: int = 5, wild: int = 14) -> pl.DataFrame:
    """Thirty quiet stocks and some wild ones, over the end of train, tune and part of test."""
    source, days, market = random.Random(seed), weekdays(DAYS, FIRST), market_moves(seed)
    quiet = [stock_rows(f"QUIET{n:02}", days, source, False, market) for n in range(32)]
    loud = [stock_rows(f"{ROOT}{n:02}", days, source, True, market) for n in range(wild)]
    return pl.concat(quiet + loud).sort("stock_id", "date")


def write_dataset(folder: Path, panel: pl.DataFrame) -> None:
    """Save the panel by year, with a calendar, events and actions."""
    (folder / "panel").mkdir(parents=True)
    mark = {KEY: rules_mark(RULES)}
    for year, rows in panel.group_by(pl.col("date").dt.year()):
        rows.sort("stock_id", "date").write_parquet(folder / "panel" / f"panel_{year[0]}.parquet")
    panel.select("date", "day").unique().sort("day").write_parquet(folder / "calendar.parquet")
    days = panel.select("date", "day").unique().sort("day")
    events = pl.DataFrame(
        {
            "stock_id": [f"{ROOT}{n:02}" for n in range(14)] * 3,
            "day": [120 + 61 * n for n in range(42)],
            "kind": ["price_break", "rights", "buyback", "merger", "unclear_demerger", "rights"]
            * 7,
        }
    ).join(days, on="day")
    events.with_columns(ex_date=pl.lit(None, dtype=pl.Date)).select(
        "stock_id", "date", "day", "kind", "ex_date"
    ).write_parquet(folder / "events.parquet", metadata=mark)
    # The price break on day 120 is also a doubtful day. The other ones are new.
    doubtful = pl.DataFrame(
        {
            "stock_id": [f"{ROOT}{n:02}" for n in (0, 1, 2, 3)],
            "day": [120, 400, 500, 1050],
            "type": ["missing dividend"] * 4,
            "already_a_break": [True, False, False, False],
        }
    ).join(days, on="day")
    doubtful.select("stock_id", "date", "day", "type", "already_a_break").write_parquet(
        folder / "doubtful_days.parquet", metadata=mark
    )
    pl.DataFrame(
        {"stock_id": ["RISER00"], "effective_date": [date(2019, 6, 3)], "type": ["split"]}
    ).write_parquet(folder / "actions.parquet")
