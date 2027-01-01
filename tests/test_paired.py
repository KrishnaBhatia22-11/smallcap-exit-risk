"""Each jump counts once, next to the average of its own matches."""

import random
from dataclasses import replace

import polars as pl
import pytest

from exitrisk.evaluate.comparison import compare
from exitrisk.evaluate.paired import (
    Comparison,
    compare_pairs,
    crash_or_stopped,
    make_pairs,
    outcome_value,
    stopped,
    trapped_other_windows,
    verdict,
)
from exitrisk.evaluate.rates import VERSIONS
from exitrisk.evaluate.resample import Interval, Resampling
from exitrisk.evaluate.swings import add_swings, similar_swing
from exitrisk.evaluate.waited import waited_jumps
from exitrisk.jumps.detect import daily_measures, jumps_in
from exitrisk.jumps.limits import limit_flags
from exitrisk.jumps.marks import add_marks
from exitrisk.outcomes.jump import JumpOutcome
from exitrisk.proofs.cases import KINDS, kind_of
from tests.helpers import RULES, market_of, outcome, study_panel, weekdays

HOW = Resampling(200, 0.025, 1)


def test_matches_are_averaged_first() -> None:
    pairs = make_pairs([1.0, 0.0, None, 1.0], [[1.0, 0.0, None, 0.0], [], [1.0], [None]])
    assert [(p.place, p.own, p.others, p.matches) for p in pairs] == [
        (0, 1.0, pytest.approx(1 / 3), 3),
        (1, 0.0, None, 0),
        (3, 1.0, None, 0),
    ]
    found = compare_pairs(pairs, ["a", "b", "c", "d"], HOW)
    assert (found.all_jumps, found.all_bad, found.jumps, found.bad, found.matches) == (
        3,
        2,
        1,
        1,
        3,
    )
    assert found.difference == pytest.approx(2 / 3)
    assert found.difference_range is None  # One group only.


def test_each_range_holds_its_own_rate() -> None:
    own = [1.0, 1.0, 1.0, 0.0, 1.0, 1.0] * 5 + [1.0]
    others = [[0.0, 0.0, 0.0, 1.0]] * 30 + [[]]
    pairs = make_pairs(own, others)
    found = compare_pairs(pairs, [f"g{n % 10}" for n in range(31)], Resampling(1000, 0.025, 1))
    assert found.rate == pytest.approx(25 / 30)
    assert found.all_rate == pytest.approx(26 / 31)
    assert found.match_rate == pytest.approx(0.25)
    for value, span in (
        (found.all_rate, found.all_range),
        (found.rate, found.rate_range),
        (found.match_rate, found.match_range),
        (found.difference, found.difference_range),
    ):
        assert value is not None
        assert span is not None
        assert span.low - 1e-9 <= value <= span.high + 1e-9


def test_nothing_to_compare_gives_no_rate() -> None:
    found = compare_pairs([], [], HOW)
    assert (found.rate, found.match_rate, found.difference, found.all_rate) == (None,) * 4


def some_outcome(source: random.Random) -> JumpOutcome:
    """A made-up window with a random ending."""
    closes: list[float | None] = [100.0] * 80
    if source.random() < 0.4:
        closes[30:] = [55.0] * 50
    if source.random() < 0.3:
        closes = closes[:20]
    event = source.choice([None, None, "rights", "adjusted_demerger", "price_break", "buyback"])
    item = outcome(
        closes,
        market_days=100,
        lower=(5, 6, 7) if source.random() < 0.4 else (),
        event=event,  # type: ignore[arg-type]
        raw_close=source.choice([5.0, 50.0]),
        marks=source.choice([(), ("late",), ("cheap_locks",)]),
        mass_stop=source.random() < 0.5,
    )
    return replace(item, weekly=source.random() < 0.2) if item.status == "complete" else item


def test_the_pairs_give_the_same_as_the_locked_comparison() -> None:
    source = random.Random(2)
    jumps = [some_outcome(source) for _ in range(150)]
    matches = [[some_outcome(source) for _ in range(source.randint(0, 5))] for _ in jumps]
    for version in VERSIONS:
        for name in ("crash", "trapped", "trapped_cheap"):
            value = outcome_value(name, version)
            pairs = make_pairs(
                [value(item) for item in jumps], [[value(m) for m in group] for group in matches]
            )
            own = compare_pairs(pairs, ["a", "b"] * 75, HOW)
            locked = compare(jumps, matches, name, version=version)
            assert own.all_jumps == locked.jumps_in_rates
            assert (own.jumps, own.matches) == (locked.compared_jumps, locked.matches_used)
            assert own.rate == pytest.approx(locked.rate_of_compared_jumps)
            assert own.match_rate == pytest.approx(locked.rate_of_matches)
            assert own.difference == pytest.approx(locked.difference)


def test_stops_as_crashes_with_and_without_mass_stops() -> None:
    fine = outcome([100.0] * 80)
    gone = outcome([100.0] * 20, market_days=100)
    mass = outcome([100.0] * 20, market_days=100, mass_stop=True)
    out = outcome([100.0] * 80, event="rights")
    items = [fine, gone, mass, out]
    assert [crash_or_stopped(False)(i) for i in items] == [0.0, 1.0, 1.0, None]
    assert [crash_or_stopped(True)(i) for i in items] == [0.0, 1.0, None, None]
    assert [stopped(False)(i) for i in items] == [0.0, 1.0, 1.0, None]
    assert [stopped(True)(i) for i in items] == [0.0, 1.0, None, None]
    back = outcome([100.0] * 20, market_days=100, came_back_later=True)
    assert back.stopped == "came_back_later"
    assert crash_or_stopped(False)(back) == 0.0
    assert stopped(False)(back) == 0.0
    crashed = outcome([100.0] * 2 + [50.0] * 78)
    assert crash_or_stopped(False)(crashed) == 1.0
    assert stopped(False)(crashed) == 0.0


def test_trapped_with_weekly_windows_and_without_silent_ones() -> None:
    caught = outcome([100.0] * 80, lower=(5, 6, 7))
    weekly, silent = replace(caught, weekly=True), replace(caught, weekly_or_silent=True)
    cheap = replace(caught, result_group="cheap")
    keep, leave = trapped_other_windows(True), trapped_other_windows(False)
    assert [keep(i) for i in (caught, weekly, silent, cheap)] == [1.0, 1.0, 1.0, None]
    assert [leave(i) for i in (caught, silent, cheap)] == [1.0, None, None]


def made(difference: float, low: float, high: float) -> Comparison:
    """A comparison of which only the difference matters."""
    blank = compare_pairs([], [], HOW)
    return replace(blank, difference=difference, difference_range=Interval(low, high))


@pytest.mark.parametrize(
    ("low", "high", "train", "tune", "words"),
    [
        (0.01, 0.05, 0.02, 0.04, "higher after jumps"),
        (0.01, 0.05, 0.02, -0.01, "no clear difference"),
        (0.01, 0.05, 0.02, 0.0, "no clear difference"),
        (0.0, 0.05, 0.02, 0.04, "no clear difference"),
        (-0.01, 0.05, 0.02, 0.04, "no clear difference"),
        (-0.05, -0.01, -0.02, -0.04, "lower after jumps"),
        (-0.05, -0.01, -0.02, 0.01, "no clear difference"),
        (-0.05, 0.0, -0.02, -0.01, "no clear difference"),
    ],
)
def test_the_words_need_the_range_and_both_periods(
    low: float, high: float, train: float, tune: float, words: str
) -> None:
    parts = [made(train, -1, 1), made(tune, -1, 1)]
    assert verdict(made((low + high) / 2, low, high), parts) == words


def test_no_words_without_a_range_or_without_a_period() -> None:
    blank = compare_pairs([], [], HOW)
    assert verdict(blank, [made(0.1, 0, 1)]) == "no clear difference"
    assert verdict(made(0.1, 0.05, 0.2), [blank, made(0.1, 0, 1)]) == "no clear difference"
    assert verdict(made(0.1, 0.05, 0.2), []) == "no clear difference"


def test_four_kinds_of_cases() -> None:
    fine = outcome([100.0] * 80)
    crash = outcome([100.0] * 2 + [50.0] * 78)
    caught = outcome([100.0] * 80, lower=(5, 6, 7))
    worst = outcome([100.0] * 2 + [50.0] * 78, lower=(5, 6, 7))
    assert [kind_of(i) for i in (crash, caught, worst, fine)] == list(KINDS)
    for odd in (
        replace(fine, weekly=True),
        replace(fine, result_group="cheap"),
        outcome([100.0] * 80, event="rights"),
    ):
        assert kind_of(odd) is None


def test_swings_use_days_t89_to_t30_only() -> None:
    # Only the move on day 50 is not 0. Day t sees the moves of days t-89 to t-30.
    closes = [100.0] * 50 + [110.0] * 130
    table = pl.DataFrame({"stock_id": ["A"] * 180, "day": range(180), "adj_close": closes})
    swings = add_swings(table, RULES, 30)["swing"].to_list()
    assert swings[50 + 29] == 0
    assert swings[50 + 30] > 0
    assert swings[50 + 89] > 0
    assert swings[50 + 90] == pytest.approx(0, abs=1e-9)
    # The first move is on day 1, so 30 moves are known on day 30, and day 60 looks at that day.
    assert (swings[59], swings[60]) == (None, 0)


def test_similar_swings_within_a_factor() -> None:
    assert similar_swing(0.02, 0.03, 1.5)
    assert similar_swing(0.03, 0.02, 1.5)
    assert not similar_swing(0.02, 0.031, 1.5)
    assert not similar_swing(0.0, 0.02, 1.5)
    assert not similar_swing(None, 0.02, 1.5)


def test_a_jump_that_waited_out_the_61_days_is_found() -> None:
    days = weekdays(260)
    calm, risen = [40.0] * 100, [64.0] * 5
    # A jump on day 100, back to normal, and a new rise that is complete before the wait is over.
    waited = calm + risen + [40.0] * 45 + [64.0] * 110
    later = calm + risen + [40.0] * 75 + [64.0] * 80
    panel = study_panel(market_of(days, WAITED=waited, LATER=later)).with_columns(
        limit_known=pl.lit(True)
    )
    table = add_marks(limit_flags(daily_measures(panel, RULES), RULES), RULES)
    found = jumps_in(table, RULES, 0.5).sort("stock_id", "day")
    assert found.select("stock_id", "day").rows() == [
        ("LATER", 100),
        ("LATER", 180),
        ("WAITED", 100),
        ("WAITED", 161),
    ]
    assert waited_jumps(table, found, RULES) == [False, False, False, True]


def test_waiting_looks_at_the_last_real_trade_and_needs_a_small_stock() -> None:
    def waited(inside: bool, traded: bool, eligible: bool) -> bool:
        """Day 0 is a normal trade, day 1 is described, and the jump is on day 2."""
        high = [False, inside, True]
        table = pl.DataFrame(
            {
                "stock_id": ["A"] * 3,
                "day": [0, 1, 2],
                "traded": [True, traded, True],
                "eligible": [True, eligible, True],
                "stock_return": [0.9 if x else 0.0 for x in high],
                "excess_return": [0.9 if x else 0.0 for x in high],
            }
        )
        return waited_jumps(table, pl.DataFrame({"stock_id": ["A"], "day": [2]}), RULES)[0]

    assert waited(inside=True, traded=True, eligible=True)
    assert not waited(inside=True, traded=True, eligible=False)
    assert not waited(inside=True, traded=False, eligible=True)
    assert not waited(inside=False, traded=True, eligible=True)
