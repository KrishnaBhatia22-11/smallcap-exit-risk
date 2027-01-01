"""Ranges must come from whole groups, be repeatable, and hold a known truth."""

import random
from collections.abc import Sequence
from statistics import median

import pytest

from exitrisk.evaluate.resample import (
    Interval,
    Resampling,
    interval_of_median,
    interval_of_sums,
    point,
    weighted_median,
)
from exitrisk.ingest.download import RangeCheckSettings, load_data_config
from exitrisk.proofs.range_check import CASES, check_ranges
from exitrisk.reporting.outcomes import CONFIG_PATH

HOW = Resampling(draws=4000, tail=0.025, seed=1)


def rate(sums: Sequence[float]) -> float:
    return sums[0] / sums[1]


def test_a_point_between_two_values_lies_on_a_line() -> None:
    assert point([0.0, 10.0], 0.25) == 2.5
    assert point([1.0, 2.0, 9.0], 0.5) == 2.0
    assert (point([1.0, 2.0], 0), point([1.0, 2.0], 1)) == (1.0, 2.0)


def test_whole_groups_are_drawn() -> None:
    # Two groups: all bad, or none. Only 0%, 50% and 100% are possible, whatever the group size.
    rows = [("a", (1.0, 1.0))] * 50 + [("b", (0.0, 1.0))] * 50
    seen = set[float]()

    def watch(sums: Sequence[float]) -> float:
        seen.add(rate(sums))
        return rate(sums)

    assert interval_of_sums(rows, watch, HOW) == Interval(0.0, 1.0)
    assert seen == {0.0, 0.5, 1.0}


def test_the_range_is_the_known_one_for_separate_rows() -> None:
    # 400 rows in 400 groups with 30% bad. The textbook range is 30% plus or minus 4.5 points.
    rows = [(f"{n}", (float(n < 120), 1.0)) for n in range(400)]
    found = interval_of_sums(rows, rate, HOW)
    assert found is not None
    assert found.low == pytest.approx(0.255, abs=0.006)
    assert found.high == pytest.approx(0.345, abs=0.006)


def test_same_seed_same_range_and_the_order_of_rows_does_not_matter() -> None:
    source = random.Random(8)
    rows = [(f"g{n % 29}", (source.random(), 1.0)) for n in range(300)]
    shuffled = rows[:]
    random.Random(4).shuffle(shuffled)
    own, again = (interval_of_sums(some, rate, HOW) for some in (rows, shuffled))
    assert own is not None
    assert again is not None
    assert (own.low, own.high) == pytest.approx((again.low, again.high))
    other = Resampling(HOW.draws, HOW.tail, 2)
    assert interval_of_sums(rows, rate, other) != interval_of_sums(rows, rate, HOW)


def test_no_range_from_one_group_or_from_nothing() -> None:
    assert interval_of_sums([("a", (1.0, 2.0))], rate, HOW) is None
    assert interval_of_sums([], rate, HOW) is None
    assert interval_of_median([("a", 1.0, 1.0)], HOW) is None
    assert interval_of_sums([("a", (1.0,)), ("b", (1.0,))], lambda _: None, HOW) is None


def test_weighted_median() -> None:
    assert weighted_median([(3.0, 1.0), (1.0, 1.0), (2.0, 1.0)]) == 2.0
    assert weighted_median([(1.0, 1.0), (2.0, 1.0)]) == 1.5
    assert weighted_median([(1.0, 5.0), (2.0, 1.0), (3.0, 1.0)]) == 1.0
    assert weighted_median([(1.0, 0.0), (2.0, 1.0)]) == 2.0
    assert weighted_median([]) is None


def test_range_of_a_median_holds_the_middle_and_draws_groups() -> None:
    source = random.Random(9)
    rows = [(f"g{n % 40}", source.gauss(5, 2), 1.0) for n in range(800)]
    found = interval_of_median(rows, HOW)
    middle = median(value for _, value, _ in rows)
    assert found is not None
    assert found.low < middle < found.high
    assert found.high - found.low < 1.0
    two = interval_of_median([("a", 1.0, 1.0)] * 9 + [("b", 7.0, 1.0)] * 9, HOW)
    assert two == Interval(1.0, 7.0)
    # A heavy row pulls the middle to itself.
    heavy = interval_of_median([("a", 1.0, 9.0), ("b", 1.0, 9.0), ("a", 7.0, 1.0)], HOW)
    assert heavy == Interval(1.0, 1.0)


def test_the_made_up_histories_have_the_truth_they_claim() -> None:
    for case in CASES:
        source, count, gap = random.Random(1), 0.0, 0.0
        for jump, match, busy in case.chances(source, 200_000):
            count += busy
            gap += busy * (jump - match)
        assert gap / count == pytest.approx(case.truth, abs=0.0007), case.name


def test_quarters_hold_the_truth_and_single_jumps_do_not() -> None:
    found = check_ranges(
        RangeCheckSettings(worlds=300, resamples=300, quarters=38, least=0.9), 0.025, 20270101
    )
    assert [line.name for line in found] == [case.name for case in CASES]
    for line in found:
        assert line.held >= 0.87, line  # 300 histories are few. The real check uses 1,000.
    waves = found[1]
    assert waves.held_by_single_jumps < waves.held - 0.05


def test_the_plan_and_the_settings_say_the_same() -> None:
    settings = load_data_config(CONFIG_PATH).outcomes
    assert (settings.seed, settings.resamples, settings.tail) == (20270101, 10000, 0.025)
    assert (settings.swing_factor, settings.few, settings.fake_sets) == (1.5, 30, 20)
    assert settings.model_cases == {"train": 100, "tune": 30}
    assert settings.range_check.worlds == 1000
    assert settings.range_check.least == 0.90
    assert (settings.fake_limit, settings.fake_ranges_off) == (0.01, 4)
    assert settings.old_guesses["crash_rate"] == (0.05, 0.20)
    assert settings.old_guesses["match_crash_rate"] == (0.02, 0.08)


def test_as_many_groups_are_drawn_as_there_are() -> None:
    # Two draws of two groups give 1 and 1 a quarter of the time, 1 and 7 half of the time.
    middle = Resampling(draws=4000, tail=0.4, seed=1)
    both = interval_of_median([("a", 1.0, 1.0), ("a", 4.0, 3.0), ("b", 4.0, 3.0)], middle)
    assert both == Interval(4.0, 4.0)
    three = [("a", 1.0, 1.0), ("b", 4.0, 1.0), ("c", 7.0, 1.0)]
    # The middle of three draws is 4 in 13 of 27 cases. With two draws the lower value would count.
    assert interval_of_median(three, Resampling(4000, 0.3, 1)) == Interval(4.0, 4.0)


def test_a_range_that_misses_on_either_side_is_a_miss() -> None:
    # A range from the 25% to the 75% point should hold the truth about half of the time.
    settings = RangeCheckSettings(worlds=300, resamples=100, quarters=38, least=0.9)
    for line in check_ranges(settings, 0.25, 1):
        assert 0.35 < line.held < 0.62, line
