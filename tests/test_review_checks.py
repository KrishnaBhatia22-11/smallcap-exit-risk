"""The checks that two outside reviews asked for: stuck holders, wild stocks, and wider ranges."""

import ast
import math
import random
from datetime import date
from pathlib import Path
from statistics import mean, stdev
from typing import Any

import matplotlib.pyplot as plt
import polars as pl
import pytest
from matplotlib.colors import to_rgba

from exitrisk.config import DEFINITIONS_PATH
from exitrisk.evaluate.fall_score import fall_score, highest_score
from exitrisk.evaluate.resample import Resampling, interval_of_sums, interval_two_ways
from exitrisk.evaluate.stuck import blocked_spans, worst_stuck_loss
from exitrisk.features.build import swings_before
from exitrisk.ingest.download import CONFIG_PATH, load_data_config
from exitrisk.proofs import cases
from exitrisk.proofs.second_outcomes import follow, read
from exitrisk.proofs.second_review import review_window
from exitrisk.reporting.added_later import first_locked_level
from exitrisk.reporting.review_checks import remains, stuck_loss, touches
from tests.helpers import RULES, outcome, path, weekdays
from tests.stress_market import write_stress

FEATURES = load_data_config(CONFIG_PATH).features
FLAT = [100.0] * 80


def test_blocked_spans_have_any_length_and_keep_their_days() -> None:
    stock = path([100.0] * 5 + [None] + [100.0] * 74, lower=(6, 9, 61))
    assert list(blocked_spans(stock, 2, 61)) == [(5, 6), (9, 9), (61, 61)]
    assert list(blocked_spans(stock, 2, 60)) == [(5, 6), (9, 9)]
    assert list(blocked_spans(path(FLAT), 2, 61)) == []


def closes_with(changes: dict[int, float | None]) -> list[float | None]:
    """100 until a change, and then the new price. None is a day without a trade."""
    now, closes = 100.0, list[float | None]()
    for day in range(80):
        value = changes.get(day, now)
        closes.append(value)
        now = now if value is None else value
    return closes


@pytest.mark.parametrize(
    ("changes", "lower", "during", "until_sale"),
    [
        # Two locked days: 100 to 90.25. On the next day, when a sale is possible, 85.
        ({10: 95.0, 11: 90.25, 12: 85.0}, (10, 11), -0.0975, -0.15),
        # The price falls on a day on which everybody could sell. Nobody was stuck.
        ({10: 80.0}, (), 0.0, 0.0),
        # Without a trade the price stands still, and the fall shows at the next trade.
        ({10: None, 11: None, 12: 70.0}, (), 0.0, -0.30),
        # Two runs: the worst one counts, they are not added up.
        ({10: 95.0, 11: 95.0, 12: 90.25}, (10, 12), -0.05, -0.05),
        # The run ends with the window, on day 61. Day 62 must not be seen.
        ({60: 95.0, 61: 90.25, 62: 50.0}, (60, 61), -0.0975, -0.0975),
        # A gain while stuck is no loss.
        ({10: None, 11: 120.0}, (), 0.0, 0.0),
        # The entry day itself is not in the window, and the first day of the window is.
        ({1: 100.0, 2: 90.0, 3: 90.0}, (2,), -0.10, -0.10),
    ],
)
def test_the_worst_loss_while_stuck(
    changes: dict[int, float | None], lower: tuple[int, ...], during: float, until_sale: float
) -> None:
    closes = closes_with(changes)
    item, stock = outcome(closes, lower=lower), path(closes, lower=lower)
    assert item.entry_day == 1
    assert item.window_end == 61
    assert worst_stuck_loss(stock, 2, 61, until_sale=False) == pytest.approx(during)
    assert worst_stuck_loss(stock, 2, 61, until_sale=True) == pytest.approx(until_sale)


def test_the_loss_while_stuck_against_a_slow_second_way() -> None:
    source = random.Random(4)
    for _ in range(300):
        closes: list[float | None] = [100.0]
        last = 100.0
        for _ in range(79):
            last = round(last * source.choice([0.9, 0.95, 1.0, 1.02]), 4)
            closes.append(None if source.random() < 0.2 else last)
            last = 100.0 if last < 1 else last
        lower = tuple(day for day in range(80) if closes[day] and source.random() < 0.3)
        stock = path(closes, lower=lower)
        text = "".join("b" if day in lower or closes[day] is None else "-" for day in range(2, 62))
        losses = [0.0]
        for start in range(60):
            if text[start] == "b" and (start == 0 or text[start - 1] == "-"):
                stop = start
                while stop < 59 and text[stop + 1] == "b":
                    stop += 1
                losses.append(stock.price(stop + 2) / stock.price(start + 1) - 1)
        assert worst_stuck_loss(stock, 2, 61, until_sale=False) == pytest.approx(min(losses))


def test_the_fall_is_measured_on_the_day_of_the_lowest_close() -> None:
    closes = closes_with({5: 70.0, 10: 60.0, 20: 80.0, 30: 60.0, 62: 10.0})
    # Entry on day 1, so day 10 is 9 days later. Day 30 has the same close but comes later.
    expected = math.log(100 / 60) / (0.05 * math.sqrt(9))
    assert fall_score(path(closes), 1, 61, 0.05) == pytest.approx(expected)
    # Day 5: a smaller fall, but after only 4 days.
    quick = math.log(100 / 70) / (0.05 * math.sqrt(4))
    assert quick > expected
    assert highest_score(path(closes), 1, 61, 0.05) == pytest.approx(quick)


def test_no_fall_gives_zero_and_an_unknown_swing_gives_nothing() -> None:
    rising = path(closes_with({5: 120.0}))
    assert fall_score(rising, 1, 61, 0.05) == 0
    assert highest_score(rising, 1, 61, 0.05) == 0
    for swing in (None, 0.0):
        assert fall_score(rising, 1, 61, swing) is None
        assert highest_score(rising, 1, 61, swing) is None


def test_a_carried_price_is_no_close_for_the_fall() -> None:
    silent = path([100.0, 100.0, 70.0] + [None] * 77)
    assert fall_score(silent, 1, 61, 0.05) == pytest.approx(math.log(100 / 70) / 0.05)


def test_the_entry_is_not_a_fall_and_the_last_day_counts() -> None:
    closes = closes_with({0: 100.0, 1: 80.0, 2: 90.0, 61: 40.0})
    expected = math.log(80 / 40) / (0.05 * math.sqrt(60))
    assert fall_score(path(closes), 1, 61, 0.05) == pytest.approx(expected)


def test_swings_before_work_for_any_stock_and_day_and_for_doubles() -> None:
    source = random.Random(2)
    growth = [1 + source.uniform(-0.05, 0.05) for _ in range(150)]
    closes = [100.0]
    for step in growth[1:]:
        closes.append(closes[-1] * step)
    days = weekdays(150)
    table = pl.DataFrame(
        {
            "stock_id": ["A"] * 150,
            "day": range(150),
            "date": days,
            "adj_close": closes,
            "traded": [True] * 150,
            "lower_locked": [False] * 150,
            "locked_low_confidence": [False] * 150,
        }
    )
    breaks = pl.DataFrame({"stock_id": ["A"], "day": [70]})
    wanted = pl.DataFrame({"stock_id": ["A", "A", "A"], "day": [130, 130, 20]})
    found = swings_before(table, wanted, breaks, RULES, FEATURES)
    moves = [closes[d] / closes[d - 1] - 1 for d in range(41, 101) if d != 70]
    assert found.to_list()[:2] == pytest.approx([stdev(moves)] * 2)
    assert found[2] is None


def test_drawing_two_ways_is_the_same_as_drawing_rows_of_every_cell() -> None:
    how = Resampling(400, 0.025, 9)
    rows = [("q1", "a", (1.0, 1.0)), ("q1", "b", (0.0, 1.0)), ("q2", "a", (1.0, 1.0))]
    found = interval_two_ways(rows, lambda s: s[0] / s[1], how)
    source, results = random.Random(9), []
    for _ in range(400):
        quarters = source.choices(["q1", "q2"], k=2)
        stocks = source.choices(["a", "b"], k=2)
        drawn = [
            numbers
            for quarter in quarters
            for stock in stocks
            for q, s, numbers in rows
            if (q, s) == (quarter, stock)
        ]
        if drawn:
            results.append(mean(one for one, _ in drawn))
    results.sort()
    assert found is not None
    assert found.low == results[round(0.025 * (len(results) - 1))]
    assert found.high == results[round(0.975 * (len(results) - 1))]


def test_two_ways_is_wider_when_both_matter_and_needs_two_of_each() -> None:
    source, rows = random.Random(1), []
    stock_part = {s: source.gauss(0, 1) for s in range(25)}
    for quarter in range(25):
        part = source.gauss(0, 1)
        rows += [(f"q{quarter}", f"s{s}", (part + stock_part[s], 1.0)) for s in range(25)]
    how = Resampling(800, 0.025, 1)
    two = interval_two_ways(rows, lambda s: s[0] / s[1], how)
    one = interval_of_sums([(q, n) for q, _, n in rows], lambda s: s[0] / s[1], how)
    assert two is not None
    assert one is not None
    assert two.high - two.low > 1.2 * (one.high - one.low)
    assert interval_two_ways([r for r in rows if r[0] == "q1"], lambda s: s[0], how) is None
    assert interval_two_ways([r for r in rows if r[1] == "s1"], lambda s: s[0], how) is None


def test_a_window_touches_covid_from_its_entry_to_its_last_day() -> None:
    days = [date(2020, 1, 30), date(2020, 1, 31), date(2020, 2, 3), date(2020, 4, 30)]
    days += [date(2020, 5, 4), date(2020, 5, 5)]
    span = (date(2020, 2, 1), date(2020, 4, 30))
    assert not touches(days, 0, 1, span)
    assert touches(days, 1, 2, span)
    assert touches(days, 3, 5, span)
    assert not touches(days, 4, 5, span)
    assert touches(days, 0, 5, span)
    assert not touches(days, None, None, span)


@pytest.mark.parametrize(
    ("new", "low", "high", "words"),
    [
        (0.040, 0.02, 0.06, "most of it remains"),
        (0.020, 0.01, 0.03, "part of it remains"),
        (0.019, 0.01, 0.03, "little remains"),
        (0.050, 0.0, 0.10, "not shown any more"),
        (-0.01, -0.02, -0.005, "the other way round"),
    ],
)
def test_the_words_for_what_remains(new: float, low: float, high: float, words: str) -> None:
    old = {"difference": 0.06}
    assert words in remains({"difference": new, "difference_range": [low, high]}, old)


def test_locked_days_stay_visible_under_every_other_mark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All marks fall on one day. Each locked mark must be on top, and the others are open."""
    closes = closes_with({2: 95.0, 3: 90.0, 4: 55.0})
    item = outcome(closes, lower=(3, 4))
    assert item.exit is not None
    assert item.exit.decision_day == 3
    assert item.crash_day == 4
    rows = pl.DataFrame(
        {
            "after_jump": range(62),
            "day": range(62),
            "price": [c or 0.0 for c in closes[:62]],
            "traded": [True] * 62,
            "upper_locked": [False] * 62,
            "lower_locked": [day in (3, 4) for day in range(62)],
        }
    )
    kept: list[Any] = []
    monkeypatch.setattr(plt, "close", kept.append)
    cases.draw_case(rows, "title", item, RULES, "code", tmp_path / "case.png")
    points = kept[0].axes[0].collections
    locked = [c for c in points if "locked" in str(c.get_label())]
    events = [c for c in points if "locked" not in str(c.get_label())]
    assert len(locked) == 1
    assert len(events) == 4
    assert min(c.get_zorder() for c in locked) > max(c.get_zorder() for c in events)
    for mark in events:
        assert mark.get_facecolor().size == 0 or mark.get_facecolor()[0][3] == 0
        assert mark.get_sizes()[0] > 1.5 * locked[0].get_sizes()[0]
        assert tuple(mark.get_edgecolor()[0]) != to_rgba("white")


def test_the_second_implementation_imports_no_project_code_but_the_other_second_one() -> None:
    text = Path("src/exitrisk/proofs/second_review.py").read_text(encoding="utf-8")
    names = [
        node.module if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    ]
    assert {n for n in names if str(n).startswith("exitrisk")} <= {
        "exitrisk.proofs.second_outcomes"
    }
    assert "polars" not in names


def test_a_stock_drawn_twice_counts_twice() -> None:
    """With three stocks the weights matter. Each row is copied as often as it was drawn."""
    how = Resampling(300, 0.1, 4)
    values = {"a": 1.0, "b": 0.0, "c": 0.0}
    rows = [(q, s, (value, 1.0)) for q in ("q1", "q2") for s, value in values.items()]
    source, results = random.Random(4), []
    for _ in range(300):
        source.choices(["q1", "q2"], k=2)
        results.append(mean(values[s] for s in source.choices(["a", "b", "c"], k=3)))
    results.sort()
    found = interval_two_ways(rows, lambda s: s[0] / s[1], how)
    assert found is not None
    assert found.high == pytest.approx(results[round(0.9 * 299)])
    assert found.high == pytest.approx(2 / 3)


def test_too_few_moves_give_no_swing() -> None:
    closes = [100.0 + day % 7 for day in range(140)]
    table = pl.DataFrame(
        {
            "stock_id": ["A"] * 140,
            "day": range(140),
            "date": weekdays(140),
            "adj_close": closes,
            "traded": [True] * 140,
            "lower_locked": [False] * 140,
            "locked_low_confidence": [False] * 140,
        }
    )
    wanted = pl.DataFrame({"stock_id": ["A"], "day": [130]})
    for broken, known in ((30, True), (31, False)):  # 60 moves, and at least 30 must be left.
        breaks = pl.DataFrame({"stock_id": ["A"] * broken, "day": range(41, 41 + broken)})
        found = swings_before(table, wanted, breaks, RULES, FEATURES)[0]
        assert (found is not None) is known


def test_the_limit_is_that_of_the_first_locked_day_of_the_run_itself() -> None:
    """A single locked day just before the run has another limit, and does not count."""
    lower = (7, 9, 10, 11)
    closes = [100.0] * 80
    levels = {("A", 7): -0.10, ("A", 9): -0.05, ("A", 10): -0.02, ("A", 11): -0.02}
    item = outcome(closes, lower=lower)
    found = first_locked_level("A", item, path(closes, lower=lower), levels, RULES)
    assert found == 0.05


def test_the_second_implementation_agrees_in_a_market_full_of_locks(tmp_path: Path) -> None:
    """Random windows of the market with locks, silence and stops. Both ways of every answer."""
    data = write_stress(tmp_path, 3)
    source = read(tmp_path, DEFINITIONS_PATH)
    covid = (date(2014, 5, 1), date(2014, 6, 30))
    compared = stuck = 0
    for stock, place in sorted(data.market.paths.items()):
        for day in range(95, 250, 12):
            if not place.first_day <= day < place.first_day + len(place.traded):
                continue
            if not place.did_trade(day):
                continue
            known = follow(source, stock, day)
            if known["status"] != "complete":
                continue
            other = review_window(source, (stock, day), known, set(), covid)
            first, end = known["entry_day"], known["entry_day"] + 60
            losses = [worst_stuck_loss(place, first + 1, end, until_sale=u) for u in (False, True)]
            assert losses == pytest.approx([other["stuck"], other["stuck_until_sale"]])
            assert touches(data.market.dates, first, end, covid) == other["covid"]
            compared += 1
            stuck += losses[0] < 0
    assert compared > 200
    assert stuck > 50


def test_a_lock_on_the_entry_day_is_not_part_of_the_window(tmp_path: Path) -> None:
    """A buyer on a locked-down day pays that price. Only later days can hold him."""
    closes = closes_with({1: 90.0, 2: 81.0, 3: 81.0})
    item, stock = outcome(closes, lower=(1, 2)), path(closes, lower=(1, 2))
    assert item.entry_day == 1
    assert stuck_loss(item, stock, until_sale=False) == pytest.approx(-0.10)
