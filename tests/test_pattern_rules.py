"""Heavy activity, and the pump-and-dump-like pattern."""

import random
from collections.abc import Sequence
from datetime import date

import polars as pl
import pytest

from exitrisk.evaluate.pattern import bad_ending, pattern_table
from exitrisk.features.activity import activity_measures, heavy_activity
from tests.helpers import RULES, outcome, weekdays

DAYS = 90  # 60 days of normal turnover and 30 days of the rise.


def rows(
    turnover: Sequence[float | None], locked: Sequence[int] = (), stock_id: str = "A"
) -> pl.DataFrame:
    """One stock. None means it did not trade that day."""
    count = len(turnover)
    return pl.DataFrame(
        {
            "stock_id": [stock_id] * count,
            "date": weekdays(count),
            "traded": [value is not None for value in turnover],
            "turnover": turnover,
            "upper_locked": [day in locked for day in range(count)],
        },
        schema_overrides={"turnover": pl.Float64},
    )


def heavy(table: pl.DataFrame, multiple: float | None = None) -> list[bool | None]:
    measured = activity_measures(table, RULES)
    return measured.select(heavy_activity(RULES, multiple).alias("heavy"))["heavy"].to_list()


def last(
    turnover: Sequence[float | None], locked: Sequence[int] = (), multiple: float | None = None
) -> bool | None:
    return heavy(rows(turnover, locked), multiple)[-1]


def test_heavy_from_exactly_3_times_the_normal_turnover() -> None:
    assert last([100.0] * 60 + [300.0] * 30) is True
    assert last([100.0] * 60 + [299.0] * 30) is False
    assert last([0.1] * 60 + [0.1 * 3 - 1e-13] * 30) is True  # Computer noise does not decide.


def test_the_median_of_the_last_30_days_counts_not_one_big_day() -> None:
    assert last([100.0] * 60 + [100.0] * 16 + [90_000.0] * 14) is False
    assert last([100.0] * 60 + [100.0] * 14 + [300.0] * 16) is True


def test_the_two_periods_do_not_overlap_and_end_on_the_jump_day() -> None:
    # The first 60 days are t-89 to t-30, the next 30 are t-29 to t. A day before t-89 is ignored.
    assert last([90_000.0] * 200 + [100.0] * 60 + [300.0] * 30) is True
    measured = activity_measures(rows([1.0] * 60 + [2.0] * 30), RULES).row(-1, named=True)
    assert (measured["normal_turnover"], measured["rise_turnover"]) == (1.0, 2.0)
    assert measured["turnover_multiple"] == 2.0


def test_no_trade_days_count_as_zero_in_both_periods() -> None:
    silent_rise: list[float | None] = [100.0] * 60 + [None] * 16 + [900.0] * 14
    assert last(silent_rise) is False
    silent_before: list[float | None] = [None if day % 2 else 50.0 for day in range(60)]
    measured = activity_measures(rows([*silent_before, *[90.0] * 30]), RULES)
    assert measured["normal_turnover"][-1] == 25.0  # Half are 0 and half are 50.


def test_five_upper_locked_days_are_enough_on_their_own() -> None:
    flat = [100.0] * DAYS
    assert last(flat, locked=[60, 70, 80, 88, 89]) is True
    assert last(flat, locked=[60, 70, 80, 89]) is False
    assert last(flat, locked=[59, 70, 80, 88, 89]) is False  # Day 59 is t-30, outside.


def test_too_little_history_is_unknown_unless_the_locked_days_decide() -> None:
    assert last([100.0] * 59 + [900.0] * 30) is None
    assert last([100.0] * 40, locked=[35, 36, 37, 38, 39]) is True
    assert last([100.0] * 10, locked=[5, 6, 7, 8, 9]) is True


def test_a_normal_turnover_of_zero_gives_no_multiple() -> None:
    assert last([0.0] * 60 + [100.0] * 30) is None
    assert last([0.0] * DAYS) is None


def test_other_multiples_are_reported_too() -> None:
    rising = [100.0] * 60 + [250.0] * 30
    assert [last(rising, multiple=value) for value in RULES.activity.report_multiples] == [
        True,
        False,
        False,
    ]


def test_stocks_are_never_mixed() -> None:
    both = pl.concat([rows([100.0] * DAYS), rows([900.0] * DAYS, stock_id="B")])
    assert heavy(both)[-1] is False
    alone = heavy(rows([900.0] * DAYS, stock_id="B"))
    busy_first = pl.concat([rows([1.0] * DAYS), rows([900.0] * DAYS, stock_id="B")])
    assert heavy(busy_first)[DAYS:] == alone
    assert alone[:-1] == [None] * (DAYS - 1)  # Too new on every day but the last.


@pytest.mark.parametrize("seed", range(4))
def test_deleting_the_future_never_changes_heavy_activity(seed: int) -> None:
    source = random.Random(seed)
    turnover = [
        None if source.random() < 0.1 else source.choice([50.0, 100.0]) * (4 if day > 95 else 1)
        for day in range(150)
    ]
    table = rows(turnover, locked=[day for day in range(150) if source.random() < 0.1])
    full = heavy(table)
    assert {True, False} <= set(full)
    for cut in range(1, 151, 7):
        assert heavy(table.head(cut)) == full[:cut]


# --- The pattern ----------------------------------------------------------------------------------

EARLY = date(2013, 1, 1)
CRASH = outcome([100.0, 100.0, 50.0] + [50.0] * 80)
TRAPPED = outcome([100.0] * 80, lower=[5, 6, 7])
CALM = outcome([100.0] * 80)
SHORT = outcome([100.0, 100.0, 50.0])
WEEKLY = outcome([100.0 if n % 5 == 0 or n < 2 else None for n in range(80)], lower=[5, 10, 15])


def test_a_bad_ending_is_a_crash_or_being_trapped() -> None:
    assert [bad_ending(item) for item in (CRASH, TRAPPED, CALM)] == [True, True, False]
    assert bad_ending(SHORT) is None  # The window is not over, so nobody knows yet.


def test_the_pattern_needs_heavy_activity_and_a_bad_ending() -> None:
    table = pattern_table([CRASH, TRAPPED, CALM, CRASH], [True, True, True, False])
    assert (table.jumps_in_group, table.heavy_jumps, table.pattern) == (4, 3, 2)
    assert table.pattern_share == pytest.approx(0.5)
    assert table.bad_ending_rate_after_heavy == pytest.approx(2 / 3)
    assert table.bad_ending_rate_without_heavy == 1
    assert table.bad_endings == 3  # With and without heavy activity.


def test_pattern_results_start_in_july_2014_and_earlier_jumps_are_separate() -> None:
    old = outcome([100.0, 100.0, 50.0] + [50.0] * 80, start=EARLY)
    jumps, activity = [old, CALM], [True, True]
    assert (
        pattern_table(jumps, activity).jumps_in_group,
        pattern_table(jumps, activity).pattern,
    ) == (
        1,
        0,
    )
    early = pattern_table(jumps, activity, group="earlier")
    assert (early.jumps_in_group, early.pattern) == (1, 1)


def test_cheap_jumps_have_their_own_pattern_share() -> None:
    cheap = outcome([100.0, 100.0, 50.0] + [50.0] * 80, raw_close=9.99)
    jumps, activity = [cheap, CALM], [True, True]
    main, low = pattern_table(jumps, activity), pattern_table(jumps, activity, group="cheap")
    assert (main.group, main.jumps_in_group, main.pattern) == ("main", 1, 0)
    assert (low.group, low.jumps_in_group, low.pattern) == ("cheap", 1, 1)


def test_each_pattern_group_holds_only_its_own_jumps() -> None:
    fall = [100.0, 100.0, 50.0] + [50.0] * 80
    early = outcome(fall, start=date(2013, 1, 1), raw_close=9.0)
    jumps = [outcome(fall), outcome(fall, raw_close=9.0), early, early]
    counts = {
        name: pattern_table(jumps, [True] * 4, group=name).jumps_in_group
        for name in ("main", "cheap", "earlier")
    }
    assert counts == {"main": 1, "cheap": 1, "earlier": 2}


def test_an_unknown_group_name_is_an_error() -> None:
    with pytest.raises(ValueError, match="group"):
        pattern_table([CALM], [True], group="cheaper")


def test_unknown_activity_is_counted_and_left_out() -> None:
    table = pattern_table([CRASH, CRASH], [None, True])
    assert (table.unknown_activity, table.jumps_in_group, table.pattern) == (1, 1, 1)


def test_jumps_outside_the_rates_are_not_in_the_pattern_share() -> None:
    rights = outcome([100.0, 100.0, 50.0] + [50.0] * 80, event="rights")
    jumps = [CRASH, SHORT, rights, CRASH]
    table = pattern_table(jumps, [True] * 4, usable=[True, True, True, False])
    assert (table.jumps, table.jumps_in_group, table.pattern) == (4, 1, 1)
    assert pattern_table(jumps, [True] * 4, version="with_corporate_actions").pattern == 3


def test_weekly_windows_are_left_out_of_the_main_share_and_shown_apart() -> None:
    table = pattern_table([WEEKLY, CALM], [True, True])
    assert (table.weekly_windows, table.jumps_in_group, table.pattern_share) == (1, 1, 0)
    assert table.pattern_share_with_weekly == pytest.approx(0.5)


def test_no_jump_gives_no_share() -> None:
    assert pattern_table([], []).pattern_share is None
