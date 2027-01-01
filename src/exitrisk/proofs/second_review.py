"""Work out the answers to the two outside reviews again, with other steps.

This file must not import anything from the project, apart from `second_outcomes`, which also uses
no project code. It follows docs/plan_phase5b.md. Each window becomes a line of letters, and the
runs are found in that text.
"""

import re
from collections import defaultdict
from datetime import date
from math import log, sqrt
from pathlib import Path
from statistics import stdev
from typing import Any

import pyarrow.parquet as pq

from exitrisk.proofs.second_outcomes import Book, Key, Source, letter

Answer = dict[str, Any]


def series_on(folder: Path, wanted: set[Key]) -> dict[Key, str | None]:
    """The series in which each stock traded on each wanted day."""
    found: dict[Key, str | None] = {}
    for file in sorted((folder / "panel").glob("panel_*.parquet")):
        table = pq.read_table(file, columns=["stock_id", "day", "series"])
        columns = [table[name].to_pylist() for name in ("stock_id", "day", "series")]
        found |= {(s, d): name for s, d, name in zip(*columns, strict=True) if (s, d) in wanted}
    return found


def breaks_known_then(folder: Path, source: Source) -> set[Key]:
    """Days of a price break, without those that are a break only through our list of 2026."""
    listed = pq.read_table(folder / "doubtful_days.parquet").to_pydict()
    only_listed = {
        (stock, day)
        for stock, day, already in zip(
            listed["stock_id"], listed["day"], listed["already_a_break"], strict=True
        )
        if not already
    }
    every = {(s, d) for s, rows in source.events.items() for d, kind in rows}
    breaks = {(s, d) for s, rows in source.events.items() for d, kind in rows if "break" in kind}
    return (breaks & every) - only_listed


def usual_swing(book: Book, stock: str, day: int, broken: set[Key], rules: Answer) -> float | None:
    """The standard deviation of the moves of days t-89 to t-30."""
    rise, base = rules["activity"]["rise_days"], rules["activity"]["baseline_days"]
    closes, moves = book.numbers["adj_close"], []
    for one in range(day - rise - base + 1, day - rise + 1):
        at = one - book.first
        if at >= 1 and (stock, one) not in broken:
            moves.append(closes[at] / closes[at - 1])
    return stdev(moves) if len(moves) >= 30 else None


def first_limit(book: Book, text: str, start: int, need: int, rules: Answer) -> float | None:
    """The limit of the first locked day in the first run that traps a holder."""
    for run in re.finditer("[LlN]+", text):
        place = re.search("[Ll]", run.group())
        if len(run.group()) >= need and place:
            at = start + run.start() + place.start() - book.first
            change = book.numbers["close"][at] / book.numbers["prev_close"][at] - 1
            levels = rules["price_limit"]["levels"]
            return float(min(levels, key=lambda level: abs(change + level)))
    return None


def review_window(
    source: Source, key: Key, known: Answer, broken: set[Key], covid: tuple[date, date]
) -> Answer:
    """Every answer for one complete window. `known` comes from `second_outcomes.follow`."""
    (stock, day), rules = key, source.rules
    book, entry = source.books[stock], known["entry_day"]
    last = entry + rules["outcome"]["window_days"]
    noise = rules["numeric"]["comparison_tolerance"]
    text = "".join(
        letter(book, one, rules["price_limit"], noise) for one in range(entry + 1, last + 1)
    )
    closes = book.numbers["adj_close"]

    def price(one: int) -> float:
        return float(closes[min(one, book.last_trade) - book.first])

    during, sold = [0.0], [0.0]
    for run in re.finditer("[LlN]+", text):
        before = price(entry + run.start())
        during.append(price(entry + run.end()) / before - 1)
        sold.append(price(min(entry + run.end() + 1, last)) / before - 1)
    swing = usual_swing(book, stock, day, broken, rules)
    score = best = None
    if swing:
        falls = [
            (log(price(entry) / price(entry + n)), n)
            for n, mark in enumerate(text, 1)
            if mark != "N"
        ]
        scores = [0.0] + [fall / (swing * sqrt(n)) for fall, n in falls]
        best = max(scores)
        deepest = max([fall for fall, _ in falls], default=0.0)
        score = next((f / (swing * sqrt(n)) for f, n in falls if f == deepest and f > 0), 0.0)
    need = rules["outcome"]["trapped_run_days"]
    return {
        "limit": first_limit(book, text, entry + 1, need, rules),
        "stuck": min(during),
        "stuck_until_sale": min(sold),
        "score": score,
        "highest_score": best,
        "covid": any(covid[0] <= source.dates[d] <= covid[1] for d in range(entry, last + 1))
        or (source.dates[entry] < covid[0] and source.dates[last] > covid[1]),
    }


def difference(
    matches: dict[Key, list[Key]], values: dict[Key, float | None]
) -> tuple[int, float, float]:
    """Jumps compared, and the rates of jumps and matches, each jump counting once."""
    totals: dict[str, float] = defaultdict(float)
    for jump, others in matches.items():
        own, known = values[jump], [v for k in others if (v := values[k]) is not None]
        if own is not None and known:
            totals["jumps"] += 1
            totals["own"] += own
            totals["others"] += sum(known) / len(known)
    count = int(totals["jumps"])
    return count, totals["own"] / max(count, 1), totals["others"] / max(count, 1)
