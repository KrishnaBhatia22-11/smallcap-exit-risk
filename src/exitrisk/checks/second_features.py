"""Work out every feature again, with other tools and other steps.

This file must not import anything from the project. It follows docs/feature_plan_phase5.md and
docs/definitions.md, reads the numbers from the YAML files itself, and uses plain Python. The jump
list is taken from the saved files, because a second program has already found the same jumps.
"""

import math
import statistics
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

COLUMNS = [
    "stock_id", "date", "day", "traded", "series", "in_top_list", "last_raw_close", "adj_close",
    "turnover", "close", "high", "low", "prev_close", "limit_known",
]  # fmt: skip
Row = dict[str, float | None]
Key = tuple[str, int]


@dataclass
class Stock:
    """One stock, one entry per trading day, starting on day `first`."""

    first: int
    rows: list[tuple[Any, ...]] = field(default_factory=list)
    close: list[float] = field(default_factory=list)
    traded: list[bool] = field(default_factory=list)
    money: list[float] = field(default_factory=list)
    small: list[bool] = field(default_factory=list)


def read_stocks(files: list[Path], until: date, rule: dict[str, Any]) -> dict[str, Stock]:
    """Read the companies up to `until`, and decide on which days each was small (rule 5)."""
    stocks: dict[str, Stock] = {}
    for file in sorted(files):
        table = pq.read_table(file, columns=[*COLUMNS, "is_company"])
        table = table.filter(pc.and_(table["is_company"], pc.less_equal(table["date"], until)))
        table = table.sort_by([("day", "ascending"), ("stock_id", "ascending")])
        for row in zip(*(table[name].to_pylist() for name in COLUMNS), strict=True):
            stock = stocks.setdefault(row[0], Stock(first=row[2]))
            if row[2] != stock.first + len(stock.rows):
                raise ValueError(f"{row[0]} has a hole before day {row[2]}")
            stock.rows.append(row)
            stock.traded.append(row[3])
            stock.close.append(row[7])
            stock.money.append(row[8] if row[3] else 0.0)
            recent = sum(stock.traded[-rule["lookback_days"] :])
            stock.small.append(
                len(stock.rows) >= rule["min_history_days"]
                and recent >= rule["min_traded_days"]
                and row[5] is False
                and row[6] >= rule["min_raw_close"]
            )
    return stocks


def locked(row: tuple[Any, ...], rule: dict[str, Any], tiny: float) -> tuple[int, bool]:
    """Rules 9 and 10: 1 for upper-locked, -1 for lower-locked, 0 otherwise. And if it is cheap."""
    _, _, _, traded, _, _, _, _, _, close, high, low, before, known = row
    if not traded or not known or not before or before <= 0 or abs(high - low) > tiny * close:
        return 0, False
    room = max(rule["tolerance_rupees"], rule["tolerance_fraction"] * before) + tiny * before
    limits = [before * (1 + sign * level) for level in rule["levels"] for sign in (1, -1)]
    if close == before or all(abs(close - limit) > room for limit in limits):
        return 0, False
    return (1 if close > before else -1), close < rule["low_confidence_below_rupees"]


def typical_values(
    stocks: dict[str, Stock], days: set[int], rule: dict[str, Any], rise: int, base: int
) -> tuple[dict[int, float], dict[int, int], dict[int, float]]:
    """For each day: the market return, the number of small stocks, and their middle turnover."""
    returns: dict[int, list[float]] = {}
    money: dict[int, list[float]] = {}
    back = rule["return_days"]
    for stock in stocks.values():
        for place in range(back, len(stock.rows)):
            day = stock.first + place
            if not stock.traded[place] or not stock.small[place - back]:
                continue
            growth = stock.close[place] / stock.close[place - back] - 1
            returns.setdefault(day, []).append(growth)
            if day in days:
                before = stock.money[place - rise - base + 1 : place - rise + 1]
                money.setdefault(day, []).append(statistics.median(before))
    return (
        {day: statistics.median(values) for day, values in returns.items()},
        {day: len(values) for day, values in returns.items()},
        {day: statistics.median(values) for day, values in money.items()},
    )


def one_jump(
    stock: Stock,
    day: int,
    breaks: set[int],
    market: dict[int, float],
    counts: dict[int, int],
    rules: dict[str, Any],
    wanted: dict[str, Any],
) -> Row:
    """The features that need only this stock and the market return."""
    rise, base = rules["activity"]["rise_days"], rules["activity"]["baseline_days"]
    tiny = rules["numeric"]["comparison_tolerance"]
    jump = rules["jump"]
    t = day - stock.first
    close = stock.close
    rising, calm = range(t - rise + 1, t + 1), range(t - rise - base + 1, t - rise + 1)
    own = close[t] / close[t - rise] - 1
    row: Row = {"own_return": own, "market_return": market[day]}

    shape = not any(stock.first + place in breaks for place in rising)
    logs = [math.log(close[place] / close[place - 1]) for place in rising]
    days = [place for place in rising if stock.traded[place]]
    top = max(close[place] for place in days)
    last = max(place for place in days if close[place] >= top * (1 - tiny))
    row["largest_day_share"] = max(logs) / math.log(close[t] / close[t - rise]) if shape else None
    row["days_since_high"] = t - last if shape else None
    row["fall_from_high"] = close[t] / top - 1 if shape else None

    for name, places, least in (
        ("swing_before", calm, wanted["swing_least_moves"]),
        ("swing_during", rising, wanted["rise_least_moves"]),
    ):
        moves = [
            close[place] / close[place - 1] - 1
            for place in places
            if place > 0 and stock.first + place not in breaks
        ]
        row[name] = statistics.stdev(moves) if len(moves) >= least else None

    normal = statistics.median(stock.money[place] for place in calm)
    busy = statistics.median(stock.money[place] for place in rising)
    row["turnover_multiple"] = busy / normal if normal > 0 else None
    row["normal"] = normal
    row["no_trade_days"] = sum(not stock.traded[place] for place in (*calm, *rising))

    locks = [locked(stock.rows[place], rules["price_limit"], tiny) for place in rising]
    row["upper_locked_days"] = sum(side == 1 and not cheap for side, cheap in locks)
    row["lower_locked_days"] = sum(side == -1 and not cheap for side, cheap in locks)
    row["cheap_locked_days"] = sum(cheap for _, cheap in locks)

    row["raw_price"] = stock.rows[t][6]
    unseen = stock.first < wanted["start_unknown_before_day"]
    oldest = wanted["longest_listing"]
    row["listed_days"] = oldest if unseen else min(t + 1, oldest)
    start = max([0, *(place - stock.first for place in breaks if place <= day)])
    usable = range(max(start, t - wanted["past_days"] + 1, 0), t - rise + 1)
    enough = shape and len(usable) >= wanted["past_least_days"]
    row["price_vs_past_high"] = (
        close[t] / max(close[place] for place in usable) - 1 if enough else None
    )

    earlier = next((place for place in range(t - 1, -1, -1) if stock.traded[place]), -1)
    old = 0
    others = counts.get(stock.first + earlier, 0)
    if earlier >= rise and others >= rules["market_return"]["min_stocks"]:
        before = close[earlier] / close[earlier - rise] - 1
        excess = before - market[stock.first + earlier]
        old = int(
            before >= jump["own_threshold"] - tiny and excess >= jump["excess_threshold"] - tiny
        )
    row["old_rise"] = old
    row["trade_to_trade"] = int(stock.rows[t][4] in wanted["trade_to_trade"])
    return row


def second_features(
    folder: Path, rules_file: Path, settings_file: Path, until: date
) -> dict[Key, Row]:
    """All features of every saved jump, from the open copy in `folder`."""
    rules = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    wanted = yaml.safe_load(settings_file.read_text(encoding="utf-8"))["features"]
    if until >= next(p["start"] for p in rules["periods"]["list"] if p["name"] == "test"):
        raise ValueError(f"{until} is in the test period, which is sealed")
    rise, base = rules["activity"]["rise_days"], rules["activity"]["baseline_days"]
    lists = {
        name: pq.read_table(folder / "jumps" / f"{name}.parquet", columns=["stock_id", "day"])
        for name in ("jumps", "dropped_jumps")
    }
    asked = [(row["stock_id"], row["day"]) for row in lists["jumps"].to_pylist()]
    every = asked + [(r["stock_id"], r["day"]) for r in lists["dropped_jumps"].to_pylist()]

    stocks = read_stocks(list((folder / "panel").glob("*.parquet")), until, rules["small_stock"])
    market, counts, middle = typical_values(
        stocks, {day for _, day in asked}, rules["jump"], rise, base
    )
    listed = {
        (row["stock_id"], row["day"])
        for row in pq.read_table(folder / "doubtful_days.parquet").to_pylist()
        if not row["already_a_break"]
    }
    breaks: dict[str, set[int]] = {}
    for event in pq.read_table(folder / "events.parquet").to_pylist():
        if event["kind"] == "price_break" and (event["stock_id"], event["day"]) not in listed:
            breaks.setdefault(event["stock_id"], set()).add(event["day"])

    history, lag = rules["small_stock"]["min_history_days"], rules["jump"]["eligibility_lag_days"]
    found: dict[Key, Row] = {}
    for name, day in asked:
        row = one_jump(stocks[name], day, breaks.get(name, set()), market, counts, rules, wanted)
        normal = row.pop("normal")
        assert normal is not None
        row["turnover_vs_market"] = normal / middle[day]
        row["earlier_jumps"] = sum(
            other == name and day - wanted["earlier_days"] <= when < day for other, when in every
        )
        others = sum(other != name and day - rise < when <= day for other, when in every)
        known = day >= history - 1 + lag + rise - 1
        row["market_jump_share"] = others / counts[day] if known else None
        found[name, day] = row
    return found
