"""Work out every outcome again, with other tools and other steps.

This file must not import anything from the project. It reads the rule numbers from the YAML file
itself, uses plain Python instead of polars, and follows docs/definitions.md, rules 9 to 19 and 23,
as they stand in version 1.1.0. Each window becomes a line of letters, one per trading day, and the
runs are found in that text.
"""

import re
from array import array
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import groupby
from math import isnan, nan
from pathlib import Path
from random import Random
from typing import Any

import pyarrow.parquet as pq
import yaml

Key = tuple[str, int]
NUMBERS = ["high", "low", "close", "prev_close", "adj_close", "last_raw_close"]
DEMERGER = ("adjusted_demerger", "unadjusted_demerger", "unclear_demerger")
CODE_LENGTH = 7  # The company code inside an ISIN: country, type letter and four more.


@dataclass
class Book:
    """One company. Numbers of a day without a trade are nan, apart from the carried ones."""

    first: int
    traded: list[bool] = field(default_factory=list)
    known: list[bool] = field(default_factory=list)
    numbers: dict[str, array[float]] = field(
        default_factory=lambda: {name: array("d") for name in NUMBERS}
    )
    last_trade: int = -1
    label: str = "trading"
    mass: bool = False


@dataclass
class Source:
    """Everything read from the files."""

    books: dict[str, Book]
    dates: list[date]
    events: dict[str, list[tuple[int, str]]]
    rules: dict[str, Any]


def read(folder: Path, rules_file: Path) -> Source:
    """Read a folder whose data ends before the test period. Anything later stops the run."""
    rules = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    sealed = next(p["start"] for p in rules["periods"]["list"] if p["name"] == "test")
    calendar = pq.read_table(folder / "calendar.parquet").sort_by("day").to_pydict()
    books: dict[str, Book] = {}
    wanted = ["stock_id", "day", "date", "traded", "is_company", "limit_known", *NUMBERS]
    for file in sorted((folder / "panel").glob("panel_*.parquet")):
        table = pq.read_table(file, columns=wanted)
        table = table.filter(table["is_company"]).sort_by(
            [("stock_id", "ascending"), ("day", "ascending")]
        )
        columns = [table[name].to_pylist() for name in wanted]
        for stock, day, when, traded, _, known, *numbers in zip(*columns, strict=True):
            if when >= sealed:
                raise ValueError(f"{file.name} reaches into the sealed test period")
            book = books.setdefault(stock, Book(first=day))
            book.traded.append(traded)
            book.known.append(known)
            for name, value in zip(NUMBERS, numbers, strict=True):
                book.numbers[name].append(nan if value is None else value)
            if traded:
                book.last_trade = day
    events: dict[str, list[tuple[int, str]]] = defaultdict(list)
    listed = pq.read_table(folder / "events.parquet").to_pydict()
    for stock, day, kind in zip(listed["stock_id"], listed["day"], listed["kind"], strict=True):
        events[stock].append((day, kind))
    source = Source(books, calendar["date"], events, rules)
    label_stops(source)
    return source


def label_stops(source: Source) -> None:
    """Rule 16, with the last day of the files as the end of the data."""
    end, rule = len(source.dates) - 1, source.rules["outcome"]
    starts: dict[str, list[int]] = defaultdict(list)
    for name, book in source.books.items():
        starts[name[:CODE_LENGTH]].append(book.first)
    together = Counter(book.last_trade for book in source.books.values())
    for name, book in source.books.items():
        silent = end - book.last_trade
        if silent == 0:
            continue
        if any(first > book.last_trade for first in starts[name[:CODE_LENGTH]]):
            book.label = "came_back_later"
        elif silent >= rule["stop_confirm_days"]:
            book.label = "stopped"
            book.mass = together[book.last_trade] >= rule["mass_stop_companies"]
        else:
            book.label = "stop_unconfirmed"


def letter(book: Book, day: int, limit: dict[str, Any], noise: float) -> str:
    """Rules 2, 9 and 10. N: no trade. U, L: locked. u, l: locked at a very low price. T: normal."""
    at = day - book.first
    if day > book.last_trade or not book.traded[at]:
        return "N"
    high, low, close, before = (book.numbers[name][at] for name in NUMBERS[:4])
    if isnan(before) or before <= 0 or not book.known[at] or close == before:
        return "T"
    if abs(high - low) > noise * close:
        return "T"
    room = max(limit["tolerance_rupees"], before * limit["tolerance_fraction"]) + noise * before
    prices = [before * (1 + side * level) for level in limit["levels"] for side in (1, -1)]
    if all(abs(close - price) > room for price in prices):
        return "T"
    name = "U" if close > before else "L"
    return name.lower() if close < limit["low_confidence_below_rupees"] else name


def weekly_windows(
    traded: list[bool], dates: list[date], rule: dict[str, Any]
) -> tuple[bool, bool]:
    """Rule 17: weekly trading with some trades, and the same if silence counts too."""
    weeks = []
    pairs = zip(dates, traded, strict=True)
    for _, days in groupby(pairs, key=lambda pair: pair[0] - timedelta(days=pair[0].weekday())):
        trades = [traded for _, traded in days]
        if len(trades) >= rule["min_market_days_in_week"]:
            weeks.append(sum(trades))
    quiet = "".join(
        "-" if count > rule["max_traded_days_per_week"] else ("t" if count else "s")
        for count in weeks
    )
    runs = [run for run in quiet.split("-") if len(run) >= rule["weeks_in_a_row"]]
    return any(run.count("t") >= rule["min_weeks_with_a_trade"] for run in runs), bool(runs)


def follow(source: Source, stock: str, day: int) -> dict[str, Any]:
    """Rules 11 to 19 for one stock that jumped, or was compared, on one day."""
    rules, book = source.rules, source.books[stock]
    noise, end = rules["numeric"]["comparison_tolerance"], len(source.dates) - 1

    def letters(start: int, stop: int) -> str:
        days = range(start, stop + 1)
        return "".join(letter(book, one, rules["price_limit"], noise) for one in days)

    def price(one: int) -> float:
        return float(book.numbers["adj_close"][min(one, book.last_trade) - book.first])

    raw = book.numbers["last_raw_close"][day - book.first]
    periods = rules["periods"]
    early = source.dates[day] < periods["trapped_main_from"]
    dear = raw >= periods["trapped_main_min_raw_close"]
    result: dict[str, Any] = {"group": "earlier" if early else ("main" if dear else "cheap")}
    wait = rules["entry"]["max_wait_days"]
    tries = re.search("[TLl]", letters(day + 1, min(day + wait, end)))
    last = (
        day + wait if tries is None else day + 1 + tries.start() + rules["outcome"]["window_days"]
    )
    first = day - rules["jump"]["return_days"] + 1
    kinds = {kind for when, kind in source.events.get(stock, []) if first <= when <= last}
    barred = kinds & set(rules["corporate_actions"]["exclude"])
    result["demerger"] = bool(barred & set(DEMERGER))
    result["other_action"] = bool(barred - set(DEMERGER))
    result["price_break"] = "price_break" in kinds

    def stop_between(start: int) -> str:
        return book.label if start <= book.last_trade + 1 <= last else "trading"

    if tries is None:
        result["status"] = "incomplete" if day + wait > end else "not_enterable"
        if result["status"] == "not_enterable":
            result["stop"] = stop_between(day + 1)
            result["mass"] = book.mass and result["stop"] == "stopped"
        return result
    entry = day + 1 + tries.start()
    result["entry_day"] = entry
    if last > end:
        return {**result, "status": "incomplete"}
    text, paid = letters(entry + 1, last), price(entry)
    traded = [mark != "N" for mark in text]
    closes = {entry + 1 + i: price(entry + 1 + i) for i, real in enumerate(traded) if real}
    rule = rules["outcome"]
    fallen = [d for d, close in closes.items() if close <= paid * (1 - rule["crash_fall"] + noise)]
    runs = [run for run in re.findall("[LlN]+", text) if len(run) >= rule["trapped_run_days"]]
    weekly, quiet = weekly_windows(
        traded, source.dates[entry + 1 : last + 1], rules["weekly_trading"]
    )
    stop = stop_between(entry + 1)
    result |= {
        "status": "complete",
        "crashed": bool(fallen),
        "crash_day": min(fallen, default=None),
        "trapped": any(re.search("[Ll]", run) for run in runs),
        "silent_runs": any(set(run) == {"N"} for run in runs),
        "stop": stop,
        "mass": book.mass and stop == "stopped",
        "weekly": weekly and stop == "trading",
        "quiet": quiet,
        "return_at_end": price(last) / paid - 1,
        "exit_status": "no_decision",
        "exit_gap": None,
    }
    decided = [
        d for d, close in closes.items() if close <= paid * (1 - rule["decision_fall"] + noise)
    ]
    if decided:
        later = [d for d in closes if d > decided[0] and text[d - entry - 1] not in "Ll"]
        result["exit_status"] = "exited" if later else "no_exit"
        if later:
            result["exit_gap"] = closes[later[0]] / closes[decided[0]] - 1
    return result


def counts(result: dict[str, Any]) -> bool:
    """True if the window is in the main rates."""
    barred = result["demerger"] or result["other_action"] or result["price_break"]
    return result["status"] == "complete" and not barred


def second_result(
    source: Source,
    found: dict[Key, dict[str, Any]],
    matches: dict[Key, list[Key]],
    outcome: str,
    draws: int,
    seed: int,
) -> dict[str, float]:
    """Rule 23: the jump rate, the match rate, their difference, and a range by quarters.

    `outcome` is `crashed`, for every price, or `trapped`, for the main group without weekly ones.
    """

    def value(key: Key) -> float | None:
        item = found[key]
        if not counts(item):
            return None
        if outcome == "trapped" and (item["group"] != "main" or item["weekly"]):
            return None
        return float(item[outcome])

    quarters: dict[tuple[int, int], list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for jump, others in matches.items():
        own = value(jump)
        known = [v for v in map(value, others) if v is not None]
        if own is None or not known:
            continue
        when = source.dates[jump[1]]
        cell = quarters[when.year, (when.month + 2) // 3]
        for place, number in enumerate((1.0, own, sum(known) / len(known))):
            cell[place] += number
    cells = list(quarters.values())
    jumps, bad, other = (sum(cell[place] for cell in cells) for place in range(3))
    dice, drawn = Random(f"second {seed}"), []
    for _ in range(draws):
        some = [cells[int(dice.random() * len(cells))] for _ in cells]
        drawn.append(sum(c[1] - c[2] for c in some) / sum(c[0] for c in some))
    drawn.sort()
    tail = draws // 40
    return {
        "jumps": jumps,
        "rate": bad / jumps,
        "match_rate": other / jumps,
        "difference": (bad - other) / jumps,
        "low": drawn[tail],
        "high": drawn[-tail - 1],
    }
