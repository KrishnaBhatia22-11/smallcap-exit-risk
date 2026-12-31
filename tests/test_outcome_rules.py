"""Entry, window, crash, trapped, exit gap, stopped, weekly trading, exclusions and rates."""

from datetime import date

import pytest

from exitrisk.config import EventKind, load_definitions
from exitrisk.evaluate.rates import summarise
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.outcomes.crash import crash_day
from exitrisk.outcomes.entry import find_entry
from exitrisk.outcomes.exclusions import StockEvent, find_exclusions
from exitrisk.outcomes.exit_gap import exit_gap
from exitrisk.outcomes.jump import JumpOutcome, evaluate_jump, overlapping
from exitrisk.outcomes.stopped import stop_status
from exitrisk.outcomes.trapped import find_trapped
from exitrisk.outcomes.weekly import find_weekly
from tests.helpers import outcome, path, weekdays

RULES = load_definitions()
WINDOW = RULES.outcome.window_days


# --- Entry ----------------------------------------------------------------------------------------


def test_entry_is_the_next_traded_day() -> None:
    assert find_entry(path([1.0] * 10), 0, RULES) == ("entered", 1)


def test_entry_skips_upper_locked_and_no_trade_days() -> None:
    assert find_entry(path([1.0] * 10, upper=[1, 2]), 0, RULES) == ("entered", 3)
    assert find_entry(path([1.0, None, 1.0, 1.0]), 0, RULES) == ("entered", 2)


def test_entry_is_allowed_on_a_lower_locked_day() -> None:
    assert find_entry(path([1.0] * 10, lower=[1]), 0, RULES) == ("entered", 1)


def test_entry_on_day_5_but_not_day_6() -> None:
    assert find_entry(path([1.0] * 10, upper=[1, 2, 3, 4]), 0, RULES) == ("entered", 5)
    assert find_entry(path([1.0] * 10, upper=[1, 2, 3, 4, 5]), 0, RULES) == ("not_enterable", None)


def test_no_entry_yet_near_the_end_of_the_data_is_incomplete() -> None:
    assert find_entry(path([1.0] * 5, upper=[1, 2, 3, 4]), 0, RULES) == ("incomplete", None)
    assert find_entry(path([1.0] * 6, upper=[1, 2, 3, 4, 5]), 0, RULES) == ("not_enterable", None)


def test_stock_that_vanishes_after_the_jump_is_not_enterable() -> None:
    assert find_entry(path([1.0], market_days=50), 0, RULES) == ("not_enterable", None)


# --- Crash ----------------------------------------------------------------------------------------


def test_crash_at_exactly_60_percent_of_entry() -> None:
    assert crash_day(path([100.0, 100.0, 60.0]), 0, 2, 0.40, RULES) == 2
    assert crash_day(path([100.0, 100.0, 60.01]), 0, 2, 0.40, RULES) is None


def test_exact_prices_are_not_decided_by_computer_rounding() -> None:
    # 60% of every one of these entry prices is an exact number of paise.
    for paise in range(5, 60_000, 5):
        entry, close = paise / 100, paise * 60 // 100 / 100
        assert crash_day(path([entry, close]), 0, 1, 0.40, RULES) == 1, entry


def test_crash_outside_the_window_or_on_the_entry_day_does_not_count() -> None:
    assert crash_day(path([100.0, 100.0, 100.0, 10.0]), 0, 2, 0.40, RULES) is None


def test_bonus_is_not_a_crash_because_prices_are_adjusted() -> None:
    raw, factors = [200.0, 200.0, 100.0], [0.5, 0.5, 1.0]
    adjusted = [price * factor for price, factor in zip(raw, factors, strict=True)]
    assert crash_day(path(adjusted), 0, 2, 0.40, RULES) is None
    assert crash_day(path(raw), 0, 2, 0.40, RULES) == 2  # What raw prices would wrongly say.


# --- Trapped --------------------------------------------------------------------------------------


def test_two_locked_days_are_not_trapped_but_three_are() -> None:
    assert find_trapped(path([1.0] * 10, lower=[2, 3]), 1, 9, RULES).trapped is False
    assert find_trapped(path([1.0] * 10, lower=[2, 3, 4]), 1, 9, RULES).trapped is True


def test_locked_and_no_trade_days_can_mix() -> None:
    mixed = path([1.0, 1.0, 1.0, None, None, 1.0, 1.0], lower=[2])
    assert find_trapped(mixed, 1, 6, RULES).trapped is True


def test_only_no_trade_days_are_reported_separately() -> None:
    result = find_trapped(path([1.0, 1.0, None, None, None, 1.0]), 1, 5, RULES)
    assert (result.trapped, result.no_trade_only_run) == (False, True)


def test_run_must_be_inside_the_window() -> None:
    assert find_trapped(path([1.0] * 10, lower=[0, 1, 2, 3]), 2, 9, RULES).trapped is False
    assert find_trapped(path([1.0] * 10, lower=[8, 9]), 2, 8, RULES).trapped is False


def test_trapped_that_depends_on_silence_after_the_last_row_is_flagged() -> None:
    tail = path([1.0, 1.0, 1.0], lower=[2], market_days=20)
    result = find_trapped(tail, 1, 15, RULES)
    assert (result.trapped, result.depends_on_silent_tail) == (True, True)
    both = path([1.0] * 5, lower=[2, 3, 4], market_days=20)
    assert find_trapped(both, 1, 15, RULES).depends_on_silent_tail is False


# --- Exit gap -------------------------------------------------------------------------------------


def test_exit_gap_after_several_locked_days() -> None:
    stock = path([100.0, 100.0, 90.0, 80.0, 70.0, 60.0], lower=[3, 4])
    result = exit_gap(stock, 0, 5, RULES)
    assert (result.status, result.decision_day, result.exit_day) == ("exited", 2, 5)
    assert result.gap == pytest.approx(60 / 90 - 1)


def test_exit_gap_is_null_without_a_decision_day() -> None:
    result = exit_gap(path([100.0, 95.0, 90.01]), 0, 2, RULES)
    assert (result.status, result.gap) == ("no_decision", None)


def test_no_exit_when_locked_until_the_window_ends() -> None:
    result = exit_gap(path([100.0, 90.0, 80.0, 70.0, 70.0], lower=[2, 3]), 0, 3, RULES)
    assert (result.status, result.gap, result.days_remaining) == ("no_exit", None, 2)


def test_decision_on_the_last_window_day_is_no_exit_with_zero_days_left() -> None:
    result = exit_gap(path([100.0, 100.0, 80.0, 80.0]), 0, 2, RULES)
    assert (result.status, result.days_remaining) == ("no_exit", 0)


def test_exit_skips_no_trade_days() -> None:
    assert exit_gap(path([100.0, 90.0, None, 70.0]), 0, 3, RULES).exit_day == 3


# --- Stopped trading ------------------------------------------------------------------------------


def test_stopped_needs_60_silent_days() -> None:
    assert stop_status(path([1.0] * 5, market_days=65), 1, 60, RULES) == ("stopped", 60)
    assert stop_status(path([1.0] * 5, market_days=64), 1, 60, RULES) == ("stop_unconfirmed", 59)


def test_not_stopped_when_it_trades_to_the_end_or_stops_after_the_window() -> None:
    assert stop_status(path([1.0] * 100), 1, 61, RULES) == ("trading", 0)
    assert stop_status(path([1.0] * 100, market_days=300), 1, 61, RULES) == ("trading", 0)


def test_long_break_with_a_later_trade_is_not_stopped() -> None:
    assert stop_status(path([1.0, 1.0, *[None] * 80, 1.0]), 1, 61, RULES) == ("trading", 0)


# --- Weekly trading -------------------------------------------------------------------------------


def weekly(traded: list[int], length: int = 25, skip: tuple[int, ...] = ()) -> tuple[bool, bool]:
    """Trade only on the given weekday numbers; `skip` lists market holidays by day number."""
    dates = [day for number, day in enumerate(weekdays(length)) if number not in skip]
    closes = [1.0 if number in traded else None for number in range(length) if number not in skip]
    closes[0] = 1.0
    result = find_weekly(path(closes, market_days=len(dates)), dates, 0, len(dates) - 1, RULES)
    return result.weekly, result.weekly_or_silent


def test_one_trade_a_week_for_three_weeks_is_weekly_trading() -> None:
    assert weekly([0, 5, 10, *range(15, 25)])[0] is True


def test_two_weeks_are_not_enough() -> None:
    assert weekly([0, 5, *range(10, 25)])[0] is False


def test_two_trades_in_a_week_break_the_run() -> None:
    assert weekly([0, 5, 6, 10, *range(15, 25)])[0] is False


def test_total_silence_is_not_weekly_trading() -> None:
    # One trade, then nothing. Leaving this out would hide the worst cases.
    assert weekly([0]) == (False, True)


def test_two_silent_weeks_are_not_a_silent_window() -> None:
    assert weekly([0, 1, *range(15, 25)]) == (False, False)


def test_short_holiday_week_is_skipped_and_does_not_break_the_run() -> None:
    # Week 2 has one market day. Weeks 1, 3 and 4 have one trade each, so the run is three weeks.
    assert weekly([0, 5, 10, 15, *range(20, 25)], skip=(6, 7, 8, 9))[0] is True
    # Without the skipped week only two real weeks are left.
    assert weekly([0, 5, 10, *range(15, 25)], skip=(6, 7, 8, 9))[0] is False


def test_week_with_two_market_days_counts() -> None:
    # Week 2 has two market days and one trade, so weeks 1 to 3 make a run of three.
    assert weekly([0, 5, 10, *range(15, 25)], skip=(7, 8, 9))[0] is True


def test_weekly_trading_needs_three_weeks_that_have_a_trade() -> None:
    assert weekly([0, 10, *range(20, 25)])[0] is False  # One, none, one, none.
    assert weekly([0, 10, 15, *range(20, 25)])[0] is True  # One, none, one, one.


def test_a_stock_that_stops_is_never_left_out_as_weekly() -> None:
    # Three weekly locked trades, then silence for good.
    closes = [100.0, 100.0] + [None] * 3 + [90.0] + [None] * 4 + [80.0] + [None] * 4 + [70.0]
    stopped = outcome(closes, lower=[5, 10, 15], market_days=200)
    assert (stopped.stopped, stopped.trapped, stopped.weekly) == ("stopped", True, False)
    assert summarise([stopped]).trapped_rate == 1


# --- Exclusions -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "corporate", "price_break"),
    [
        ("unadjusted_demerger", True, False),
        ("unclear_demerger", True, False),
        ("rights", True, False),
        ("merger", True, False),
        ("price_break", False, True),
        ("adjusted_demerger", True, False),
        ("buyback", False, False),
    ],
)
def test_what_excludes_a_jump(kind: EventKind, corporate: bool, price_break: bool) -> None:
    result = find_exclusions(100, 161, [StockEvent(120, kind)], RULES)
    assert (result.corporate_action, result.price_break) == (corporate, price_break)
    assert result.kinds == {kind}


@pytest.mark.parametrize(("day", "inside"), [(70, False), (71, True), (161, True), (162, False)])
def test_windows_for_exclusions(day: int, inside: bool) -> None:
    # Jump on day 100: its return uses the price changes of days 71 to 100.
    result = find_exclusions(100, 161, [StockEvent(day, "rights")], RULES)
    assert result.corporate_action is inside


def test_unknown_event_name_is_an_error() -> None:
    with pytest.raises(ValueError, match="demerger"):
        StockEvent(20, "demerger")  # type: ignore[arg-type]


# --- One jump from start to end -------------------------------------------------------------------


def test_window_is_exactly_60_days_after_entry() -> None:
    full = outcome([100.0] * 62)
    assert (full.status, full.entry_day, full.window_end) == ("complete", 1, 61)
    assert outcome([100.0] * 61).status == "incomplete"
    assert outcome([100.0] * 61 + [50.0, 100.0]).crashed is True  # Day 61 is inside.
    assert outcome([100.0] * 62 + [50.0]).crashed is False  # Day 62 is outside.


def test_not_enterable_jump_is_kept() -> None:
    result = outcome([100.0] * 80, upper=[1, 2, 3, 4, 5])
    assert (result.status, result.crashed, result.entry_day) == ("not_enterable", None, None)


def test_stock_that_stops_trading_is_kept_with_an_outcome() -> None:
    result = outcome([100.0] * 10, market_days=200)
    assert (result.status, result.stopped, result.crashed) == ("complete", "stopped", False)


def test_crash_trapped_and_stopped_can_happen_together() -> None:
    result = outcome([100.0, 100.0, 80.0, 60.0, 50.0], lower=[2, 3, 4], market_days=200)
    assert (result.crashed, result.trapped, result.stopped) == (True, True, "stopped")


def test_trapped_days_start_after_entry_and_end_with_the_window() -> None:
    assert outcome([100.0] * 80, lower=[1, 2, 3]).trapped is False  # Entry is day 1.
    assert outcome([100.0] * 80, lower=[59, 60, 61]).trapped is True  # The window ends on day 61.
    assert outcome([100.0] * 80, lower=[60, 61, 62]).trapped is False


@pytest.mark.parametrize(("rows", "status"), [(61, "stopped"), (62, "trading")])
def test_stop_counts_only_if_the_first_silent_day_is_in_the_window(rows: int, status: str) -> None:
    assert outcome([100.0] * rows, market_days=300).stopped == status


def test_stop_window_starts_the_day_after_entry() -> None:
    assert outcome([100.0] * 2, market_days=300).stopped == "stopped"
    assert stop_status(path([1.0] * 2, market_days=300), 2, 61, RULES)[0] == "stopped"
    assert stop_status(path([1.0] * 1, market_days=300), 2, 61, RULES)[0] == "trading"


def test_window_and_crash_settings_are_really_used() -> None:
    stock = path([100.0] * 40 + [65.0] + [100.0] * 60)
    dates = weekdays(101)

    def crashed(window: int, fall: float) -> bool | None:
        return evaluate_jump(
            stock,
            0,
            dates,
            [],
            RULES,
            raw_close=100.0,
            window_days=window,
            crash_fall=fall,
            marks=[],
        ).crashed

    assert (crashed(60, 0.30), crashed(60, 0.40)) == (True, False)
    assert (crashed(30, 0.30), crashed(90, 0.30)) == (False, True)


def test_exclusions_cover_the_whole_time_from_the_return_to_the_window_end() -> None:
    def excluded(day: int) -> bool:
        stock, event = path([100.0] * 120), [StockEvent(day, "rights")]
        return evaluate_jump(
            stock,
            40,
            weekdays(120),
            event,
            RULES,
            raw_close=100.0,
            window_days=WINDOW,
            crash_fall=0.40,
            marks=[],
        ).exclusions.corporate_action

    assert [excluded(day) for day in (10, 11, 40, 41, 101, 102)] == [
        False,
        True,
        True,
        True,
        True,
        False,
    ]


def test_exit_on_the_last_window_day_counts() -> None:
    stuck = [100.0, 100.0] + [90.0] * 59 + [80.0] * 10  # Day 61 is the last window day.
    result = outcome(stuck, lower=list(range(3, 61)))
    assert result.exit is not None
    assert (result.exit.status, result.exit.exit_day) == ("exited", 61)


def test_low_confidence_locked_days_are_flagged() -> None:
    cheap = outcome([100.0] * 80, lower=[5, 6, 7], low_confidence=[6])
    clear = outcome([100.0] * 80, lower=[5, 6, 7])
    assert (cheap.trapped, cheap.trapped_depends_on_low_confidence) == (True, True)
    assert (clear.trapped, clear.trapped_depends_on_low_confidence) == (True, False)
    assert summarise([cheap, clear]).trapped_from_low_confidence == 1


def test_overlapping_windows_are_flagged() -> None:
    assert overlapping([(2, 61), (62, 121), (121, 180), None, (170, 230)]) == [
        False,
        False,
        True,
        False,
        True,
    ]


# --- Rates ----------------------------------------------------------------------------------------


def test_incomplete_and_not_enterable_are_counted_but_not_in_rates() -> None:
    crash = outcome([100.0, 100.0, 50.0] + [50.0] * 80)
    calm = outcome([100.0] * 80)
    short = outcome([100.0, 100.0, 50.0])
    locked = outcome([100.0] * 80, upper=[1, 2, 3, 4, 5])
    table = summarise([crash, calm, short, locked])
    assert (table.jumps, table.incomplete, table.not_enterable, table.in_rates) == (4, 1, 1, 2)
    assert table.crash_rate == pytest.approx(0.5)


def test_stopped_stock_stays_in_the_denominator() -> None:
    stopped = outcome([100.0] * 10, market_days=200)
    calm = outcome([100.0] * 80)
    table = summarise([stopped, calm])
    assert (table.in_rates, table.stopped) == (2, 1)
    assert table.crash_rate == 0
    assert table.crash_rate_if_stopped_crash == pytest.approx(0.5)


def test_rates_are_unknown_without_any_jump() -> None:
    table = summarise([])
    assert (table.crash_rate, table.trapped_rate) == (None, None)


def with_event(kind: EventKind) -> JumpOutcome:
    stock = path([100.0] * 80)
    event = [StockEvent(20, kind)]
    return evaluate_jump(
        stock,
        0,
        weekdays(80),
        event,
        RULES,
        raw_close=100.0,
        window_days=WINDOW,
        crash_fall=0.40,
        marks=[],
    )


def test_result_versions_put_excluded_jumps_back_one_kind_at_a_time() -> None:
    kinds: list[EventKind] = [
        *("rights", "price_break", "buyback"),
        *("adjusted_demerger", "unadjusted_demerger", "unclear_demerger"),
    ]
    jumps = [with_event(kind) for kind in kinds]
    assert summarise(jumps).in_rates == 1
    assert summarise(jumps).excluded_corporate_action == 4
    assert summarise(jumps).any_demerger == 3
    assert summarise(jumps).excluded_price_break == 1
    assert summarise(jumps).buybacks_in_rates == 1
    assert summarise(jumps, version="with_corporate_actions").in_rates == 5
    assert summarise(jumps, version="with_price_breaks").in_rates == 2
    with_demergers = summarise(jumps, version="with_demergers")
    assert (with_demergers.in_rates, with_demergers.excluded_corporate_action) == (4, 1)
    assert with_demergers.excluded_price_break == 1


@pytest.mark.parametrize("other", ["rights", "merger", "price_break"])
def test_a_demerger_is_put_back_only_if_it_is_the_only_reason(other: EventKind) -> None:
    events = [StockEvent(20, "adjusted_demerger"), StockEvent(21, other)]
    both = evaluate_jump(
        path([100.0] * 80),
        0,
        weekdays(80),
        events,
        RULES,
        raw_close=100.0,
        window_days=WINDOW,
        crash_fall=0.40,
        marks=[],
    )
    assert summarise([both], version="with_demergers").in_rates == 0
    assert summarise([both], version="with_all_excluded").in_rates == 1
    assert summarise([both]).any_demerger == 1


def test_jump_with_two_reasons_is_put_back_only_when_both_are_allowed() -> None:
    events = [StockEvent(20, "rights"), StockEvent(20, "price_break")]
    both = evaluate_jump(
        path([100.0] * 80),
        0,
        weekdays(80),
        events,
        RULES,
        raw_close=100.0,
        window_days=WINDOW,
        crash_fall=0.40,
        marks=[],
    )
    assert summarise([both]).in_rates == 0
    assert summarise([both], version="with_corporate_actions").in_rates == 0
    assert summarise([both], version="with_price_breaks").in_rates == 0
    assert summarise([both], version="with_all_excluded").in_rates == 1
    table = summarise([both])
    assert (table.excluded_corporate_action, table.excluded_price_break) == (1, 0)
    assert (table.any_corporate_action, table.any_price_break) == (1, 1)


def test_stock_that_vanishes_after_its_jump_is_recorded_as_stopped() -> None:
    gone = outcome([100.0], market_days=200)
    assert (gone.status, gone.stopped) == ("not_enterable", "stopped")
    assert summarise([gone]).not_enterable_and_stopped == 1


def test_every_reported_count_is_really_counted() -> None:
    tail = outcome([100.0, 100.0, 95.0], lower=[2], market_days=200)
    quiet = outcome([100.0] * 5 + [None] * 3 + [100.0] * 80)
    stuck = outcome([100.0, 100.0] + [90.0] * 60 + [90.0], lower=list(range(3, 62)))
    unsure = outcome([100.0] * 10, market_days=65)
    table = summarise([tail, quiet, stuck, unsure], overlaps=[True, False, False, False])
    assert (table.trapped, table.trapped_from_silent_tail) == (2, 1)
    assert table.no_trade_only_runs == 2  # quiet, and unsure after its last row.
    assert (table.no_exit, table.stopped, table.stop_unconfirmed) == (1, 1, 1)
    assert table.crash_rate_if_stopped_crash == pytest.approx(0.25)
    assert table.overlapping_windows == 1


def test_leaving_out_silent_windows_is_a_separate_rate() -> None:
    silent_calm = outcome([100.0] * 10, market_days=200)
    trapped = outcome([100.0] * 80, lower=[5, 6, 7])
    table = summarise([silent_calm, trapped])
    assert table.trapped_rate == pytest.approx(0.5)
    assert table.trapped_rate_leaving_out_silent == 1


def test_exit_gaps_are_summarised() -> None:
    def sold_at(price: float) -> JumpOutcome:
        return outcome([100.0, 100.0, 80.0, *[price] * 80])

    table = summarise([sold_at(80), sold_at(72), sold_at(40), outcome([100.0] * 80)])
    assert table.exited == 3
    assert table.median_exit_gap == pytest.approx(-0.10)
    assert table.worst_exit_gap == pytest.approx(-0.50)


def test_weekly_windows_leave_only_the_main_trapped_rate() -> None:
    dates = weekdays(80)
    closes: list[float | None] = [100.0 if n % 5 == 0 or n < 2 else None for n in range(80)]
    stock = path(closes, lower=[5, 10, 15])
    weekly_jump = evaluate_jump(
        stock, 0, dates, [], RULES, raw_close=100.0, window_days=WINDOW, crash_fall=0.40, marks=[]
    )
    calm = outcome([100.0] * 80)
    table = summarise([weekly_jump, calm])
    assert (weekly_jump.weekly, weekly_jump.trapped) == (True, True)
    assert table.trapped_rate == 0
    assert table.trapped_rate_with_weekly == pytest.approx(0.5)
    assert table.in_rates == 2


def test_jumps_at_the_end_of_a_period_are_dropped_and_counted() -> None:
    calm = outcome([100.0] * 80)
    table = summarise([calm, calm], usable=[True, False])
    assert (table.jumps, table.dropped_period_end, table.in_rates) == (2, 1, 1)


# --- Stops: mass stops and stocks that came back -------------------------------------------------


def test_a_stock_that_came_back_under_a_new_id_is_not_stopped() -> None:
    back = outcome([100.0] * 10, market_days=200, came_back_later=True)
    assert (back.stopped, back.mass_stop) == ("came_back_later", False)
    recent = outcome([100.0] * 10, market_days=65, came_back_later=True)
    assert recent.stopped == "came_back_later"
    table = summarise([back, outcome([100.0] * 80)])
    assert (table.stopped, table.came_back_later) == (0, 1)
    assert (table.stopped_rate, table.crash_rate_if_stopped_crash) == (0, 0)


def test_stopped_results_are_given_with_and_without_mass_stops() -> None:
    mass = outcome([100.0] * 10, market_days=200, mass_stop=True)
    alone = outcome([100.0] * 10, market_days=200)
    calm = outcome([100.0] * 80)
    table = summarise([mass, alone, calm, calm])
    assert (table.stopped, table.mass_stopped) == (2, 1)
    assert table.stopped_rate == pytest.approx(2 / 4)
    assert table.stopped_rate_without_mass_stops == pytest.approx(1 / 3)
    assert table.crash_rate_if_stopped_crash == pytest.approx(2 / 4)
    assert table.crash_rate_if_stopped_crash_without_mass_stops == pytest.approx(1 / 3)


def test_mass_stop_counts_only_when_the_stop_is_inside_the_window() -> None:
    late = outcome([100.0] * 100, market_days=300, mass_stop=True)
    assert (late.stopped, late.mass_stop) == ("trading", False)
    gone = outcome([100.0], market_days=200, mass_stop=True)
    table = summarise([gone])
    assert (table.not_enterable_and_stopped, table.not_enterable_and_mass_stopped) == (1, 1)


# --- Trapped results start on 2014-07-01 ----------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "main"),
    [(date(2014, 6, 30), False), (date(2014, 7, 1), True), (date(2024, 1, 1), True)],
)
def test_the_jump_date_decides_whether_trapped_results_are_main(day: date, main: bool) -> None:
    assert outcome([100.0] * 80, start=day).trapped_in_main is main


def test_early_jumps_count_for_crashes_but_not_for_main_trapped_results() -> None:
    early = date(2013, 1, 1)
    old_trap = outcome([100.0] * 80, start=early, lower=[5, 6, 7])
    old_crash = outcome([100.0, 100.0, 50.0] + [50.0] * 80, start=early)
    new_trap = outcome([100.0] * 80, lower=[5, 6, 7])
    calm = outcome([100.0] * 80)
    table = summarise([old_trap, old_crash, new_trap, calm, calm])
    assert table.crash_rate == pytest.approx(1 / 5)
    assert (table.trapped_main_jumps, table.trapped) == (3, 1)
    assert table.trapped_rate == table.trapped_rate_with_weekly == pytest.approx(1 / 3)
    assert (table.trapped_earlier_jumps, table.trapped_earlier) == (2, 1)
    assert table.trapped_rate_earlier == pytest.approx(1 / 2)


@pytest.mark.parametrize(
    ("day", "raw_close", "group"),
    [
        (date(2014, 7, 1), 10.0, "main"),
        (date(2014, 7, 1), 9.99, "cheap"),
        (date(2024, 1, 1), 4.0, "cheap"),
        (date(2014, 6, 30), 500.0, "earlier"),
        (date(2014, 6, 30), 9.0, "earlier"),
    ],
)
def test_the_date_and_the_raw_close_decide_where_trapped_results_belong(
    day: date, raw_close: float, group: str
) -> None:
    item = outcome([100.0] * 80, start=day, raw_close=raw_close)
    assert item.result_group == group
    assert item.trapped_in_main is (group == "main")
    unfinished = outcome([100.0] * 10, start=day, raw_close=raw_close)
    locked = outcome([100.0] * 80, start=day, raw_close=raw_close, upper=[1, 2, 3, 4, 5])
    waiting = outcome([100.0], start=day, raw_close=raw_close)
    found = [(part.status, part.result_group) for part in (unfinished, locked, waiting)]
    assert found == [("incomplete", group), ("not_enterable", group), ("incomplete", group)]


def test_cheap_jumps_count_for_crashes_but_not_for_main_trapped_results() -> None:
    cheap_trap = outcome([100.0] * 80, raw_close=9.0, lower=[5, 6, 7], low_confidence=[5, 6, 7])
    cheap_crash = outcome([100.0, 100.0, 50.0] + [50.0] * 80, raw_close=9.0)
    cheap_weekly = outcome(EVERY_FIFTH, raw_close=9.0, lower=[5, 10, 15])
    tail = outcome([100.0, 100.0, 95.0], raw_close=9.0, lower=[2], market_days=200)
    trap, calm = outcome([100.0] * 80, lower=[5, 6, 7]), outcome([100.0] * 80)
    old = outcome([100.0] * 80, start=date(2013, 1, 1), raw_close=9.0, lower=[5, 6, 7])
    table = summarise([cheap_trap, cheap_crash, cheap_weekly, tail, trap, calm, old])
    assert table.in_rates == 7
    assert table.crash_rate == pytest.approx(1 / 7)
    assert (table.trapped_main_jumps, table.trapped, table.trapped_rate) == (2, 1, 0.5)
    assert (table.trapped_earlier_jumps, table.trapped_earlier) == (1, 1)
    assert (table.trapped_cheap_jumps, table.trapped_cheap) == (4, 3)
    assert table.trapped_rate_cheap == pytest.approx(2 / 3)
    assert table.trapped_rate_cheap_with_weekly == pytest.approx(3 / 4)
    assert table.trapped_from_low_confidence == 0
    assert table.trapped_from_low_confidence_cheap == 1
    assert table.trapped_from_silent_tail_cheap == 1
    assert table.weekly_windows_cheap == 1
    assert table.no_trade_only_runs_cheap >= 1


def test_crash_and_stop_counts_hold_jumps_of_every_group() -> None:
    fall = [100.0, 100.0, 50.0] + [50.0] * 80
    crashes = [
        outcome(fall),
        outcome(fall, raw_close=9.0),
        outcome(fall, start=date(2013, 1, 1)),
    ]
    table = summarise([*crashes, outcome([100.0] * 80)])
    assert (table.crashed, table.crash_rate) == (3, 0.75)
    gone = [
        outcome([100.0, 100.0, 95.0], raw_close=price, start=day, market_days=200)
        for price, day in (
            (50.0, date(2015, 1, 1)),
            (9.0, date(2015, 1, 1)),
            (50.0, date(2013, 1, 1)),
        )
    ]
    table = summarise([*gone, outcome([100.0] * 80)])
    assert (table.stopped, table.stopped_rate) == (3, 0.75)


def test_exit_gaps_of_cheap_jumps_are_kept_apart() -> None:
    def sold_at(price: float, raw_close: float) -> JumpOutcome:
        return outcome([100.0, 100.0, 80.0, *[price] * 80], raw_close=raw_close)

    stuck = [100.0, 100.0] + [90.0] * 61
    locked = outcome(stuck, raw_close=5.0, lower=list(range(3, 62)))
    table = summarise([sold_at(40, 9.99), locked, sold_at(72, 10.0)])
    assert (table.exited, table.no_exit) == (1, 0)
    assert (table.exited_cheap, table.no_exit_cheap) == (1, 1)
    assert table.median_exit_gap == pytest.approx(-0.10)
    assert table.median_exit_gap_cheap == pytest.approx(-0.50)


EVERY_FIFTH = [100.0 if n % 5 == 0 or n < 2 else None for n in range(80)]


def test_no_early_window_is_left_out_without_a_count() -> None:
    early = date(2013, 1, 1)
    weekly = outcome(EVERY_FIFTH, start=early, lower=[5, 10, 15])
    trapped = outcome([100.0] * 80, start=early, lower=[5, 6, 7], low_confidence=[5, 6, 7])
    tail = outcome([100.0, 100.0, 95.0], start=early, lower=[2], market_days=200)
    quiet = outcome([100.0] * 5 + [None] * 3 + [100.0] * 80, start=early)
    table = summarise([weekly, trapped, tail, quiet])
    assert (table.trapped_earlier_jumps, table.weekly_windows_earlier) == (4, 1)
    assert (table.weekly_windows, table.trapped_main_jumps) == (0, 0)
    assert table.trapped_rate_earlier == pytest.approx(2 / 3)
    assert table.trapped_rate_earlier_with_weekly == pytest.approx(3 / 4)
    assert table.trapped_from_silent_tail_earlier == 1
    assert table.trapped_from_low_confidence_earlier == 1
    assert table.no_trade_only_runs_earlier >= 1
    main = (table.trapped_from_silent_tail, table.trapped_from_low_confidence)
    assert (*main, table.no_trade_only_runs, table.trapped_rate_leaving_out_silent) == (
        0,
        0,
        0,
        None,
    )


def test_early_holders_without_an_exit_are_kept_apart() -> None:
    stuck = [100.0, 100.0] + [90.0] * 60 + [90.0]
    locked = list(range(3, 62))
    old = outcome(stuck, start=date(2013, 1, 1), lower=locked)
    table = summarise([old, outcome(stuck, lower=locked), outcome(stuck, lower=locked)])
    assert (table.no_exit, table.no_exit_earlier) == (2, 1)


def test_only_mass_stops_are_counted_as_mass_stops_when_nobody_could_enter() -> None:
    locked = outcome([100.0] * 80, upper=[1, 2, 3, 4, 5], mass_stop=True)
    assert (locked.status, locked.mass_stop) == ("not_enterable", False)
    alone = outcome([100.0], market_days=200)
    table = summarise([locked, alone])
    assert (table.not_enterable_and_stopped, table.not_enterable_and_mass_stopped) == (1, 0)


def test_early_exit_gaps_are_kept_apart_too() -> None:
    def sold_at(price: float, start: date) -> JumpOutcome:
        return outcome([100.0, 100.0, 80.0, *[price] * 80], start=start)

    table = summarise([sold_at(40, date(2013, 1, 1)), sold_at(72, date(2024, 1, 1))])
    assert (table.exited, table.exited_earlier) == (1, 1)
    assert table.median_exit_gap == pytest.approx(-0.10)
    assert table.median_exit_gap_earlier == pytest.approx(-0.50)


# --- Sensitivity ----------------------------------------------------------------------------------


def test_seven_runs_that_change_one_value_at_a_time() -> None:
    runs = sensitivity_runs(RULES)
    assert len(runs) == 7
    base = runs[0]
    assert (base.excess_threshold, base.crash_fall, base.window_days) == (0.50, 0.40, 60)
    for run in runs[1:]:
        changed = [
            run.excess_threshold != base.excess_threshold,
            run.crash_fall != base.crash_fall,
            run.window_days != base.window_days,
        ]
        assert sum(changed) == 1


def test_crash_falls_mean_price_multiples_of_70_60_and_50_percent() -> None:
    stock = path([100.0, 100.0, 65.0])
    assert crash_day(stock, 0, 2, 0.30, RULES) == 2
    assert crash_day(stock, 0, 2, 0.40, RULES) is None
    assert crash_day(stock, 0, 2, 0.50, RULES) is None
