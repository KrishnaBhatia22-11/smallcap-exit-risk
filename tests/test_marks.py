"""The two marks of rule 26. Results are shown with and without the jumps that carry them."""

from datetime import date

import polars as pl
import pytest

from exitrisk.evaluate.pattern import pattern_table
from exitrisk.evaluate.rates import summarise
from exitrisk.jumps.marks import add_marks, heavy_only_cheap_locks
from exitrisk.outcomes.jump import evaluate_jump
from tests.helpers import RULES, outcome, path, weekdays

NEED = RULES.activity.upper_locked_days


def days(**columns: object) -> pl.DataFrame:
    """Five days of one stock."""
    base: dict[str, object] = {
        "stock_id": ["A"] * 5,
        "date": weekdays(5),
        "traded": [True] * 5,
        "eligible": [True] * 5,
        "stock_return": [0.9] * 5,
        "excess_return": [0.9] * 5,
        "upper_locked": [False] * 5,
        "locked_low_confidence": [False] * 5,
    }
    return pl.DataFrame({**base, **columns}, infer_schema_length=None)


def late(**columns: object) -> bool:
    found = add_marks(days(**columns), RULES)["late"][-1]
    assert isinstance(found, bool)
    return found


NOT_YET = [True, True, True, False, True]


@pytest.mark.parametrize(
    ("own", "excess", "expected"),
    [
        (0.5, 0.5, True),
        (0.49, 0.9, False),  # It beat the market, but it was not in a jump.
        (0.9, 0.49, False),
        (0.9, None, False),
    ],
)
def test_late_means_already_in_a_jump_by_both_returns(
    own: float, excess: float | None, expected: bool
) -> None:
    assert (
        late(
            eligible=NOT_YET,
            stock_return=[0.0, 0.0, 0.0, own, 0.9],
            excess_return=[0.0, 0.0, 0.0, excess, 0.9],
        )
        is expected
    )


def test_a_stock_that_could_have_jumped_the_day_before_is_not_late() -> None:
    assert late(eligible=[True] * 5) is False


def test_a_day_with_an_unknown_market_is_not_late_and_does_not_keep_an_older_mark() -> None:
    could = [True, True, False, False, True]
    assert late(eligible=could, excess_return=[0.0, 0.0, 0.9, None, 0.9]) is False


def test_the_last_traded_day_decides_if_the_day_before_had_no_trade() -> None:
    silent = [True, True, True, False, True]
    assert late(eligible=[True, True, False, True, True], traded=silent) is True
    assert late(eligible=[True, True, True, False, True], traded=silent) is False


def test_another_stock_never_makes_a_stock_late() -> None:
    two = pl.concat([days(eligible=[False] * 5), days(stock_id=["B"] * 5)])
    found = add_marks(two, RULES).filter(pl.col("stock_id") == "B")
    assert found["late"].to_list() == [False] * 5


def cheap_only(locked: int, cheap: int, multiple: float | None) -> bool:
    count = 40
    table = pl.DataFrame(
        {
            "stock_id": ["A"] * count,
            "date": weekdays(count),
            "traded": [True] * count,
            "eligible": [True] * count,
            "stock_return": [0.0] * count,
            "excess_return": [0.0] * count,
            "upper_locked": [day >= count - locked for day in range(count)],
            "locked_low_confidence": [day >= count - cheap for day in range(count)],
            "upper_locked_days": [locked] * count,
            "turnover_multiple": pl.Series([multiple] * count, dtype=pl.Float64),
        }
    )
    marked = add_marks(table, RULES).with_columns(found=heavy_only_cheap_locks(RULES))
    answer = marked["found"][-1]
    assert isinstance(answer, bool)
    return answer


@pytest.mark.parametrize(
    ("locked", "cheap", "multiple", "expected"),
    [
        (NEED, 1, 2.9, True),
        (NEED, 1, None, True),  # Unknown turnover cannot make it heavy.
        (NEED, 1, 3.0, False),  # Heavy by turnover anyway.
        (NEED, 0, 2.9, False),  # No locked day is cheap.
        (NEED + 1, 1, 2.9, False),  # Enough other locked days are left.
        (NEED - 1, 1, 2.9, False),  # Not heavy at all.
    ],
)
def test_heavy_only_through_cheap_locked_days(
    locked: int, cheap: int, multiple: float | None, expected: bool
) -> None:
    assert cheap_only(locked, cheap, multiple) is expected


def test_only_the_last_30_days_count_for_cheap_locks() -> None:
    # The 5 other locked days lie before the rise, so they do not help.
    count = 40
    table = pl.DataFrame(
        {
            "stock_id": ["A"] * count,
            "date": weekdays(count),
            "traded": [True] * count,
            "eligible": [True] * count,
            "stock_return": [0.0] * count,
            "excess_return": [0.0] * count,
            "upper_locked": [day in (5, 6, 7, 8, 9, 10) for day in range(count)],
            "locked_low_confidence": [False] * count,
        }
    )
    found = add_marks(table, RULES)["sure_locked_days"]
    assert (found[34], found[35], found[39]) == (6, 5, 1)


def test_results_are_given_with_and_without_the_marked_jumps() -> None:
    late_crash = outcome([100.0, 100.0] + [50.0] * 78, marks=["late"])
    cheap_calm = outcome([100.0] * 80, marks=["cheap_locks"])
    plain = outcome([100.0] * 80)
    jumps = [late_crash, cheap_calm, plain]
    assert summarise(jumps).crash_rate == pytest.approx(1 / 3)
    assert (summarise(jumps).late_jumps, summarise(jumps).cheap_lock_jumps) == (1, 1)
    without = summarise(jumps, version="without_late_jumps")
    assert (without.in_rates, without.left_out_by_choice, without.crash_rate) == (2, 1, 0)
    without = summarise(jumps, version="without_cheap_locks")
    assert (without.in_rates, without.left_out_by_choice, without.crash_rate) == (2, 1, 0.5)
    heavy = [True, True, True]
    assert pattern_table(jumps, heavy).pattern_share == pytest.approx(1 / 3)
    assert pattern_table(jumps, heavy, version="without_cheap_locks").pattern_share == 0.5


def test_the_two_marks_are_counted_apart_and_only_in_the_rates() -> None:
    gone = outcome([100.0] * 80, marks=["late"], event="rights")
    late_ones = [outcome([100.0] * 80, marks=["late"]) for _ in range(2)]
    found = summarise([gone, *late_ones, outcome([100.0] * 80, marks=["cheap_locks"])])
    assert (found.late_jumps, found.cheap_lock_jumps) == (2, 1)
    back = summarise([gone, *late_ones], version="with_corporate_actions")
    assert back.late_jumps == 3


def test_only_complete_jumps_are_counted_as_jumps_with_a_demerger() -> None:
    jumps = [outcome([100.0] * days, event="adjusted_demerger") for days in (30, 80)]
    assert (summarise(jumps).incomplete, summarise(jumps).any_demerger) == (1, 1)


def test_a_misspelled_mark_is_an_error() -> None:
    with pytest.raises(ValueError, match="lat"):
        evaluate_jump(
            path([100.0] * 80),
            0,
            weekdays(80, date(2015, 1, 1)),
            [],
            RULES,
            raw_close=100.0,
            window_days=60,
            crash_fall=0.4,
            marks=["lat"],
        )


def test_every_status_keeps_its_marks() -> None:
    closes = {"incomplete": [100.0] * 30, "complete": [100.0] * 80}
    for status, prices in closes.items():
        assert outcome(prices, marks=["late"]).marks == {"late"}, status
    never = outcome([100.0] * 80, upper=[1, 2, 3, 4, 5], marks=["late"])
    assert never.status == "not_enterable"
    assert never.marks == {"late"}
    assert outcome([100.0], marks=["late"]).marks == {"late"}
