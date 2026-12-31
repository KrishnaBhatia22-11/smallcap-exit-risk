"""The comparison group: who may be matched, how, and what the averages mean."""

import random
from collections.abc import Sequence
from datetime import date

import polars as pl
import pytest

from exitrisk.evaluate.comparison import compare
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import daily_measures, jumps_in
from tests.helpers import (
    RULES,
    market_of,
    outcome,
    price_rows,
    random_prices,
    study_panel,
    weekdays,
)

T = 95  # The jump day in most tests, so day t-30 is day 65.
LENGTH = 100
JUMPER = [10.0] * T + [20.0] * (LENGTH - T)


def matches(
    rows: pl.DataFrame,
    top: dict[str, set[date]] | None = None,
    threshold: float = RULES.jump.excess_threshold,
) -> dict[tuple[str, int], list[str]]:
    table = daily_measures(study_panel(rows, top), RULES)
    found = find_matches(table, jumps_in(table, RULES, threshold), RULES, threshold)
    result: dict[tuple[str, int], list[str]] = {}
    for stock_id, day, match_id in found.select("stock_id", "day", "match_id").iter_rows():
        result.setdefault((stock_id, day), []).append(match_id)
    return result


def matched(top: dict[str, set[date]] | None = None, **stocks: Sequence[float | None]) -> list[str]:
    """The matches of one stock that goes from 10 to 20 on day T."""
    rows = market_of(weekdays(LENGTH), JUMPER=JUMPER, **stocks)
    return matches(rows, top).get(("JUMPER", T), [])


def with_turnover(prices: Sequence[float | None], turnover: Sequence[float]) -> pl.DataFrame:
    """One stock named C with its own turnover, plus the market and the jumper."""
    days = weekdays(LENGTH)
    values = [value for price, value in zip(prices, turnover, strict=True) if price is not None]
    own = price_rows(days, prices, "C").with_columns(turnover=pl.Series(values, dtype=pl.Float64))
    return pl.concat([market_of(days, JUMPER=JUMPER), own])


def test_the_nearest_five_are_taken_and_ties_go_to_the_lower_stock_id() -> None:
    prices = {"C7": 10.0, "C2": 10.0, "C1": 13.0, "C3": 11.0, "C4": 12.0, "C5": 14.0, "C6": 15.0}
    rows = market_of(
        weekdays(LENGTH), JUMPER=JUMPER, **{name: [p] * LENGTH for name, p in prices.items()}
    )
    assert matches(rows)[("JUMPER", T)] == ["C2", "C7", "C3", "C4", "C1"]


def test_cheaper_and_dearer_stocks_are_equally_far_in_ratio() -> None:
    assert matched(DEAR=[12.5] * LENGTH, CHEAP=[8.0] * LENGTH) == ["CHEAP", "DEAR"]


def priced(days: list[date], name: str, price: float, turnover: float) -> pl.DataFrame:
    """A quiet stock with its own price and turnover."""
    return price_rows(days, [price] * len(days), name).with_columns(turnover=pl.lit(turnover))


def test_both_distances_are_added_together() -> None:
    # The jump has a price of 10 and a turnover of 1,000.
    days = weekdays(LENGTH)
    others = [("A", 10.0, 1900.0), ("B", 19.0, 1000.0), ("C", 12.0, 1200.0), ("D", 11.0, 1850.0)]
    rows = pl.concat(
        [market_of(days, JUMPER=JUMPER), *(priced(days, *values) for values in others)]
    )
    assert matches(rows)[("JUMPER", T)] == ["C", "A", "B", "D"]


def test_computer_noise_does_not_decide_a_tie() -> None:
    days = weekdays(LENGTH)
    near, nearer = priced(days, "A", 10.0, 1100.0 * (1 + 1e-13)), priced(days, "B", 10.0, 1100.0)
    rows = pl.concat([market_of(days, JUMPER=JUMPER), near, nearer])
    assert matches(rows)[("JUMPER", T)] == ["A", "B"]


def test_a_stock_that_beat_the_market_is_no_match_even_if_it_rose_less_than_half() -> None:
    rows = market_of(weekdays(LENGTH), JUMPER=JUMPER, C=[10.0] * LENGTH)
    table = daily_measures(study_panel(rows), RULES)
    threshold = RULES.jump.excess_threshold
    fallen = table.with_columns(  # C rose 30% while the market fell, so it is not in a jump.
        stock_return=pl.when(pl.col("stock_id") == "C").then(0.3).otherwise("stock_return"),
        excess_return=pl.when(pl.col("stock_id") == "C").then(0.6).otherwise("excess_return"),
    )
    jumps = jumps_in(fallen, RULES, threshold)
    assert set(jumps["stock_id"]) == {"JUMPER"}
    assert find_matches(fallen, jumps, RULES, threshold).is_empty()


def test_an_unknown_excess_return_never_makes_a_match() -> None:
    rows = market_of(weekdays(LENGTH), JUMPER=JUMPER, C=[10.0] * LENGTH)
    table = daily_measures(study_panel(rows), RULES)
    threshold = RULES.jump.excess_threshold
    jumps = jumps_in(table, RULES, threshold)
    assert find_matches(table, jumps, RULES, threshold)["match_id"].to_list() == ["C"]
    nearly = table.with_columns(  # Rounding noise below 0.50 still counts as 0.50.
        excess_return=pl.when(pl.col("stock_id") == "C")
        .then(threshold - 1e-12)
        .otherwise("excess_return")
    )
    assert find_matches(nearly, jumps, RULES, threshold).is_empty()
    unknown = table.with_columns(
        excess_return=pl.when(pl.col("stock_id") != "C").then("excess_return")
    )
    assert find_matches(unknown, jumps, RULES, threshold).is_empty()


@pytest.mark.parametrize(("price", "fits"), [(20.0, True), (20.02, False), (5.0, True)])
def test_the_close_must_be_within_a_factor_of_2(price: float, fits: bool) -> None:
    rows = with_turnover([price] * LENGTH, [1000.0] * LENGTH)
    assert (matches(rows).get(("JUMPER", T)) == ["C"]) is fits


@pytest.mark.parametrize(
    ("turnover", "fits"),
    [(2000.0, True), (2000.0 * (1 + 1e-13), True), (2001.0, False), (500.0, True), (499.0, False)],
)
def test_the_turnover_must_be_within_a_factor_of_2(turnover: float, fits: bool) -> None:
    rows = with_turnover([10.0] * LENGTH, [turnover] * LENGTH)
    assert (matches(rows).get(("JUMPER", T)) == ["C"]) is fits


def test_only_values_known_on_day_t_minus_30_decide_the_match() -> None:
    # Day t-89 is day 6 and t-30 is day 65. Everything outside must not matter.
    turnover = [90_000.0] * 6 + [1000.0] * 60 + [90_000.0] * 34
    assert matches(with_turnover([10.0] * 66 + [14.0] * 34, turnover))[("JUMPER", T)] == ["C"]
    # The same high turnover inside the 60 days does matter.
    assert not matches(with_turnover([10.0] * LENGTH, [90_000.0] * LENGTH))


def test_no_trade_days_count_as_zero_turnover() -> None:
    # Days 6 to 65: 15 silent days, 20 days at 1,000 and 25 days at 3,000. The median is 1,000 with
    # the silent days as zeros, and would be 3,000 without them.
    prices: list[float | None] = [10.0] * 6 + [None] * 15 + [10.0] * 79
    turnover = [1000.0] * 41 + [3000.0] * 25 + [1000.0] * 34
    assert matches(with_turnover(prices, turnover))[("JUMPER", T)] == ["C"]


def test_a_candidate_must_trade_on_the_jump_day_and_be_small_30_days_before() -> None:
    silent: list[float | None] = [10.0] * T + [None] + [10.0] * 4
    assert matched(C=silent) == []
    days = weekdays(LENGTH)
    flat = [10.0] * LENGTH
    assert matched({"C": {days[65]}}, C=flat) == []
    assert matched({"C": {days[T]}}, C=flat) == ["C"]  # Only day t-30 decides.


def test_a_candidate_needs_a_known_excess_below_the_threshold() -> None:
    assert matched(C=[10.0] * 70 + [14.9] * 30) == ["C"]
    # 10 to 15 is an excess of exactly 0.50: a jump of its own on day 90.
    assert matched(C=[10.0] * 90 + [15.0] * 10) == []


def test_a_jumper_is_never_its_own_match_nor_that_of_another_jump_on_that_day() -> None:
    assert matched(OTHER=JUMPER) == []


@pytest.mark.parametrize(("wait", "fits"), [(60, False), (61, True)])
def test_a_jump_in_the_60_days_before_rules_a_candidate_out(wait: int, fits: bool) -> None:
    length = 90 + wait + 5
    earlier = [10.0] * 90 + [15.0] * (length - 90)
    later = [15.0] * (90 + wait) + [30.0] * 5
    found = matches(market_of(weekdays(length), JUMPER=later, C=earlier))
    assert (found.get(("JUMPER", 90 + wait)) == ["C"]) is fits


def test_a_candidate_that_jumps_after_the_jump_day_stays_in() -> None:
    assert matched(C=[10.0] * (T + 1) + [20.0] * (LENGTH - T - 1)) == ["C"]


def test_one_stock_can_match_two_jumps_and_a_jump_can_have_no_match() -> None:
    days = weekdays(LENGTH)
    far = [400.0] * T + [900.0] * 5
    found = matches(market_of(days, A=JUMPER, B=JUMPER, C=[10.0] * LENGTH, FAR=far))
    assert found == {("A", T): ["C"], ("B", T): ["C"]}


def test_the_threshold_of_the_run_is_used_for_candidates_too() -> None:
    rows = market_of(weekdays(LENGTH), JUMPER=JUMPER, C=[10.0] * 90 + [14.5] * 10)
    assert matches(rows)[("JUMPER", T)] == ["C"]
    assert ("JUMPER", T) not in matches(rows, threshold=0.40)


@pytest.mark.parametrize("seed", range(4))
def test_deleting_the_future_never_changes_a_match(seed: int) -> None:
    source, days = random.Random(seed), weekdays(150)
    stocks = {f"S{number}": random_prices(source, 150) for number in range(12)}
    rows = market_of(days, **stocks)
    full = matches(rows)
    assert full, "the made-up data must contain matches, or this test proves nothing"
    for cut in range(89, 150, 6):
        shorter = matches(rows.filter(pl.col("date") <= days[cut]))
        assert shorter == {jump: ids for jump, ids in full.items() if jump[1] <= cut}, cut


# --- Averages -------------------------------------------------------------------------------------

CRASH = outcome([100.0, 100.0, 50.0] + [50.0] * 80)
CALM = outcome([100.0] * 80)
SHORT = outcome([100.0, 100.0, 50.0])
LOCKED = outcome([100.0] * 80, upper=[1, 2, 3, 4, 5])
RIGHTS = outcome([100.0, 100.0, 50.0] + [50.0] * 80, event="rights")
TRAPPED = outcome([100.0] * 80, lower=[5, 6, 7])
OLD_TRAPPED = outcome([100.0] * 80, start=date(2013, 1, 1), lower=[5, 6, 7])
OLD_CALM = outcome([100.0] * 80, start=date(2013, 1, 1))
WEEKLY = outcome([100.0 if n % 5 == 0 or n < 2 else None for n in range(80)], lower=[5, 10, 15])


def test_every_jump_counts_once_however_many_matches_it_has() -> None:
    table = compare([CRASH, CALM], [[CRASH], [CALM, CALM, CALM, CALM]], "crash")
    assert table.rate_of_matches == pytest.approx(0.5)  # Not 1 in 5.
    assert table.rate_of_compared_jumps == pytest.approx(0.5)
    assert table.difference == pytest.approx(0)
    assert (table.compared_jumps, table.matches_used) == (2, 5)


def test_only_jumps_with_a_match_are_compared_and_all_jumps_are_shown_too() -> None:
    table = compare([CRASH, CRASH, CALM], [[CALM], [], []], "crash")
    assert (table.jumps, table.jumps_without_match, table.compared_jumps) == (3, 2, 1)
    assert table.rate_of_all_jumps == pytest.approx(2 / 3)
    assert (table.rate_of_compared_jumps, table.rate_of_matches) == (1, 0)


def test_matches_follow_the_same_entry_window_and_exclusion_rules() -> None:
    table = compare([CRASH], [[SHORT, LOCKED, RIGHTS, CALM]], "crash")
    assert (table.matches_used, table.matches_left_out, table.rate_of_matches) == (1, 3, 0)
    put_back = compare([CRASH], [[RIGHTS, CALM]], "crash", version="with_corporate_actions")
    assert put_back.rate_of_matches == pytest.approx(0.5)


def test_a_jump_whose_matches_are_all_left_out_is_counted_apart() -> None:
    table = compare([CRASH, CALM], [[SHORT], [CALM]], "crash")
    assert (table.jumps_without_match, table.jumps_without_usable_match) == (0, 1)
    assert (table.compared_jumps, table.rate_of_compared_jumps) == (1, 0)


def test_jumps_left_out_of_the_rates_are_not_compared() -> None:
    table = compare([RIGHTS, CRASH], [[CALM], [CALM]], "crash", usable=[True, False])
    assert (table.jumps, table.jumps_in_rates, table.compared_jumps) == (2, 0, 0)
    assert (table.rate_of_matches, table.difference) == (None, None)


def test_trapped_comparison_starts_in_july_2014_and_leaves_weekly_windows_out() -> None:
    jumps, groups = [TRAPPED, OLD_TRAPPED, WEEKLY], [[CALM, WEEKLY], [OLD_CALM], [CALM]]
    main = compare(jumps, groups, "trapped")
    assert (main.compared_jumps, main.matches_used) == (1, 1)
    assert (main.rate_of_compared_jumps, main.rate_of_matches) == (1, 0)
    early = compare(jumps, groups, "trapped_earlier")
    assert (early.compared_jumps, early.rate_of_compared_jumps) == (1, 1)


def test_cheap_jumps_are_compared_with_cheap_matches_only() -> None:
    cheap_trapped = outcome([100.0] * 80, lower=[5, 6, 7], raw_close=9.0)
    cheap_calm = outcome([100.0] * 80, raw_close=9.0)
    jumps, groups = [TRAPPED, cheap_trapped], [[CALM, cheap_trapped], [cheap_calm, TRAPPED]]
    for name in ("trapped", "trapped_cheap"):
        table = compare(jumps, groups, name)
        assert (table.compared_jumps, table.matches_used, table.matches_left_out) == (1, 1, 1)
        assert (table.rate_of_compared_jumps, table.rate_of_matches) == (1, 0)
    only_main = compare([TRAPPED], [[CALM]], "trapped_cheap")
    assert (only_main.jumps_in_rates, only_main.compared_jumps) == (0, 0)
    # Crashes use every price.
    crashes = compare(jumps, groups, "crash")
    assert (crashes.compared_jumps, crashes.matches_used) == (2, 4)


def test_an_unknown_outcome_name_is_an_error() -> None:
    with pytest.raises(ValueError, match="outcome"):
        compare([CRASH], [[CALM]], "crashed")
