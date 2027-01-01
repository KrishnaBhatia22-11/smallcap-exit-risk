"""A made-up market full of rare cases: locks, silence, weekly trading, stops and events."""

import random
from datetime import date
from pathlib import Path

import polars as pl

from exitrisk.jumps.limits import limit_flags
from exitrisk.outcomes.build import OpenData
from exitrisk.outcomes.history import stock_paths
from exitrisk.outcomes.windows import Market, events_by_stock
from tests.helpers import RULES, weekdays

DAYS = 330
STEPS = [-0.20, -0.10, -0.05, -0.05, -0.02, 0.0, 0.01, 0.02, 0.05, 0.10]
KINDS = ["adjusted_demerger", "rights", "merger", "buyback", "price_break", "unclear_demerger"]


def name_of(number: int, version: int = 1) -> str:
    """An ordinary ISIN. The first seven characters are the company."""
    return f"INE{number:03}A010{version:02}"


def stock(
    name: str, first: int, last: int, source: random.Random, dates: list[date]
) -> list[dict[str, object]]:
    """One stock from its first to its last trade, with moods that change now and then."""
    price, rows = source.choice([4.0, 9.0, 12.0, 60.0, 400.0]), list[dict[str, object]]()
    mood, before, carried = "normal", None, (price, price)
    for day in range(first, last + 1):
        if source.random() < 0.06:
            mood = source.choice(["normal", "falling", "falling", "weekly", "silent", "rising"])
        quiet = {"weekly": dates[day].weekday() != 2, "silent": source.random() < 0.9}
        trades = day in (first, last) or not quiet.get(mood, source.random() < 0.05)
        if trades:
            step = {"falling": -0.05, "rising": 0.05}.get(mood, source.choice(STEPS))
            price = max(0.5, round(price * (1 + step), 2))
            one_price = source.random() < (0.7 if mood in ("falling", "rising") else 0.2)
            carried = (price * 0.5, price)
        rows.append(
            {
                "stock_id": name,
                "day": day,
                "date": dates[day],
                "traded": trades,
                "is_company": True,
                "symbol": name,
                "limit_known": source.random() > 0.03,
                "high": price if trades else None,
                "low": (price if one_price else round(price * 0.97, 2)) if trades else None,
                "close": price if trades else None,
                "prev_close": before if trades and source.random() > 0.01 else None,
                "adj_close": carried[0],
                "last_raw_close": carried[1],
            }
        )
        if trades:
            before = price
    return rows


def stress_panel(seed: int = 3) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Panel, events and calendar. 12 stocks stop on one day, and some come back as a new stock."""
    source, dates = random.Random(seed), weekdays(DAYS, date(2014, 1, 1))
    rows: list[dict[str, object]] = []
    for number in range(70):
        first, last = source.randint(0, 20), DAYS - 1
        if number < 12:
            last = 200
        elif number < 40:
            last = source.randint(120, DAYS - 1)
        rows += stock(name_of(number), first, last, source, dates)
        if 30 <= number < 40 and last + 15 < DAYS:
            rows += stock(name_of(number, 2), last + 12, DAYS - 1, source, dates)
    panel = pl.DataFrame(rows, infer_schema_length=None).sort("stock_id", "day")
    names = panel["stock_id"].unique().sort().to_list()
    events = pl.DataFrame(
        [
            (source.choice(names), day, dates[day], source.choice(KINDS))
            for day in (source.randint(30, DAYS - 1) for _ in range(60))
        ],
        schema=["stock_id", "day", "date", "kind"],
        orient="row",
    )
    return panel, events, pl.DataFrame({"date": dates, "day": range(DAYS)})


def write_stress(folder: Path, seed: int = 3) -> OpenData:
    """Save the market in the form of the open copy, and load it the way the project does."""
    panel, events, calendar = stress_panel(seed)
    (folder / "panel").mkdir(parents=True)
    for year, rows in panel.group_by(pl.col("date").dt.year()):
        rows.write_parquet(folder / "panel" / f"panel_{year[0]}.parquet")
    events.write_parquet(folder / "events.parquet")
    calendar.write_parquet(folder / "calendar.parquet")
    table = limit_flags(panel, RULES)
    last = calendar["date"][-1]
    market = Market(
        stock_paths(table, DAYS - 1, RULES),
        calendar["date"].to_list(),
        events_by_stock(events, last),
    )
    return OpenData(table, events, calendar, DAYS - 1, market)
