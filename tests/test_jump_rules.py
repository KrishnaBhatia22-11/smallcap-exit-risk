"""Small stock, market return, price limits, locked days, jumps and periods."""

import random
from collections.abc import Mapping, Sequence
from datetime import date

import polars as pl
import pytest

from exitrisk.clean.calendar import fill_no_trade_days, trading_calendar
from exitrisk.config import load_definitions
from exitrisk.jumps.detect import excess_returns, find_jumps, jump_days
from exitrisk.jumps.limits import limit_flags
from exitrisk.jumps.market import market_returns
from exitrisk.jumps.periods import first_possible_jump_day, jump_period, period_table
from exitrisk.jumps.small import small_stock_flags
from tests.helpers import price_rows, weekdays

RULES = load_definitions()


# --- Small stock ----------------------------------------------------------------------------------


def small(
    closes: Sequence[float | None], in_top: bool | None = False, company: bool = True
) -> list[bool]:
    days = weekdays(len(closes))
    rows = pl.concat([price_rows(days, [9.0] * len(days), "MARKET"), price_rows(days, closes, "A")])
    panel = fill_no_trade_days(rows, trading_calendar(rows)).with_columns(
        is_company=pl.lit(company), in_top_list=pl.lit(in_top, dtype=pl.Boolean)
    )
    flags = small_stock_flags(panel, RULES).filter(pl.col("stock_id") == "A")
    return flags["small"].to_list()


def test_history_needs_60_days_counting_today() -> None:
    flags = small([10.0] * 61)
    assert flags[58] is False  # 59 days of history.
    assert flags[59] is True  # 60 days, counting today.


def test_needs_45_traded_days_in_the_last_60_counting_today() -> None:
    enough: list[float | None] = [10.0] * 44 + [None] * 15 + [10.0]
    too_few: list[float | None] = [10.0] * 43 + [None] * 16 + [10.0]
    assert small(enough)[59] is True
    assert small(too_few)[59] is False


def test_trades_from_61_days_ago_do_not_count() -> None:
    # 45 traded days in the last 61, but only 44 in the last 60.
    closes = [10.0] * 45 + [None] * 15 + [10.0]
    assert small([10.0, *closes[1:]])[60] is True  # Days 1 to 60 hold 45 trades.
    assert small([10.0] * 44 + [None] * 16 + [10.0])[60] is False  # Days 1 to 60 hold 44.


def test_raw_close_must_be_5_rupees_or_more() -> None:
    assert small([10.0] * 59 + [5.0])[59] is True
    assert small([10.0] * 59 + [4.99])[59] is False


def test_no_trade_day_uses_the_last_real_close() -> None:
    assert small([10.0] * 59 + [None, 10.0])[59] is True
    assert small([10.0] * 58 + [4.0, None, 10.0])[59] is False


def test_top_list_member_or_unknown_list_is_not_small() -> None:
    assert small([10.0] * 60, in_top=True)[59] is False
    assert small([10.0] * 60, in_top=None)[59] is False


def test_fund_is_never_small() -> None:
    assert small([10.0] * 60, company=False)[59] is False


def test_missing_security_type_is_an_error() -> None:
    days = weekdays(3)
    rows = price_rows(days, [10.0, None, 10.0])
    other = price_rows(days, [10.0] * 3, "M")
    panel = fill_no_trade_days(pl.concat([rows, other]), trading_calendar(other)).with_columns(
        is_company=pl.when(pl.col("traded")).then(True), in_top_list=pl.lit(False)
    )
    with pytest.raises(ValueError, match="is_company"):
        small_stock_flags(panel, RULES)


# --- Market return --------------------------------------------------------------------------------


def flat_panel(
    closes: Mapping[str, Sequence[float | None]], small_days: dict[str, list[bool]]
) -> pl.DataFrame:
    length = len(next(iter(closes.values())))
    days = weekdays(length)
    rows = pl.concat([price_rows(days, prices, name) for name, prices in closes.items()])
    panel = fill_no_trade_days(rows, trading_calendar(rows))
    marks = pl.concat(
        [
            pl.DataFrame({"stock_id": [name] * length, "date": days, "small": flags})
            for name, flags in small_days.items()
        ]
    )
    return panel.join(marks, on=["stock_id", "date"], how="left")


def test_market_return_is_the_median() -> None:
    panel = flat_panel(
        {"A": [100.0, 101.0], "B": [100.0, 102.0], "C": [100.0, 190.0]},
        {name: [True, True] for name in "ABC"},
    )
    assert market_returns(panel, RULES)["market_return"].to_list() == [None, pytest.approx(0.02)]


def test_market_return_uses_yesterdays_small_list() -> None:
    panel = flat_panel(
        {"A": [100.0, 110.0], "B": [100.0, 150.0]},
        {"A": [True, False], "B": [False, True]},  # Only A was small yesterday.
    )
    assert market_returns(panel, RULES)["market_return"].to_list()[1] == pytest.approx(0.10)


def test_market_return_needs_a_trade_on_both_days() -> None:
    panel = flat_panel(
        {"A": [100.0, 100.0, 110.0], "B": [100.0, None, 300.0]},
        {name: [True] * 3 for name in "AB"},
    )
    result = market_returns(panel, RULES)["market_return"].to_list()
    assert result[1:] == [pytest.approx(0.0), pytest.approx(0.10)]


def test_market_return_leaves_out_a_stock_that_did_not_trade_today() -> None:
    panel = flat_panel(
        {"A": [100.0, 110.0, 110.0], "B": [100.0, None, 100.0]},
        {name: [True] * 3 for name in "AB"},
    )
    assert market_returns(panel, RULES)["market_return"].to_list()[1] == pytest.approx(0.10)


def test_market_return_is_unknown_without_any_small_stock() -> None:
    panel = flat_panel({"A": [100.0, 110.0]}, {"A": [False, False]})
    assert market_returns(panel, RULES)["market_return"].to_list() == [None, None]


# --- Price limits and locked days -----------------------------------------------------------------


def limits(
    prev: float, high: float, low: float, close: float, known: bool = True
) -> dict[str, object]:
    row = pl.DataFrame(
        {
            "traded": [True],
            "high": [high],
            "low": [low],
            "close": [close],
            "prev_close": [prev],
            "limit_known": [known],
        }
    )
    return limit_flags(row, RULES).row(0, named=True)


@pytest.mark.parametrize(
    ("close", "level"),
    [(102.0, 0.02), (105.0, 0.05), (110.0, 0.10), (120.0, 0.20), (95.0, -0.05), (80.0, -0.20)],
)
def test_each_limit_is_recognised(close: float, level: float) -> None:
    assert limits(100.0, close, close, close)["limit_level"] == pytest.approx(level)


def test_tolerance_is_five_paise_or_a_tenth_of_a_percent_if_larger() -> None:
    assert limits(20.0, 21.05, 21.05, 21.05)["limit_level"] == pytest.approx(0.05)  # Rs 0.05 off.
    assert limits(20.0, 21.051, 21.051, 21.051)["limit_level"] is None
    assert limits(1000.0, 1051, 1051, 1051)["limit_level"] == pytest.approx(0.05)  # 0.1% off.
    assert limits(1000.0, 1051.1, 1051.1, 1051.1)["limit_level"] is None


def test_nearest_limit_is_used_when_two_match() -> None:
    # At Rs 2 the 2% limit is 2.04 and the 5% limit is 2.10. Both are within Rs 0.05 of 2.09.
    assert limits(2.0, 2.09, 2.09, 2.09)["limit_level"] == pytest.approx(0.05)


def test_upper_and_lower_locked_days() -> None:
    up = limits(100.0, 105.0, 105.0, 105.0)
    down = limits(100.0, 95.0, 95.0, 95.0)
    assert (up["upper_locked"], up["lower_locked"]) == (True, False)
    assert (down["upper_locked"], down["lower_locked"]) == (False, True)


def test_not_locked_when_the_price_moved_or_no_limit_matches() -> None:
    assert limits(100.0, 105.0, 104.0, 105.0)["upper_locked"] is False
    assert limits(100.0, 107.0, 107.0, 107.0)["upper_locked"] is False
    assert limits(100.0, 100.0, 100.0, 100.0)["lower_locked"] is False


def test_unknown_limit_is_never_locked() -> None:
    row = limits(100.0, 105.0, 105.0, 105.0, known=False)
    assert (row["limit_level"], row["upper_locked"], row["lower_locked"]) == (None, False, False)


def test_locked_day_under_10_rupees_is_low_confidence() -> None:
    assert limits(9.5, 9.98, 9.98, 9.98)["locked_low_confidence"] is True
    assert limits(9.52, 9.99, 9.99, 9.99)["locked_low_confidence"] is True
    assert limits(9.52, 10.0, 10.0, 10.0)["locked_low_confidence"] is False


def test_no_trade_day_is_never_locked() -> None:
    row = pl.DataFrame(
        {
            "traded": [False],
            "high": [None],
            "low": [None],
            "close": [None],
            "prev_close": [None],
            "limit_known": [True],
        },
        schema_overrides={n: pl.Float64 for n in ("high", "low", "close", "prev_close")},
    )
    found = limit_flags(row, RULES).row(0, named=True)
    assert (found["upper_locked"], found["lower_locked"]) == (False, False)


# --- Jumps ----------------------------------------------------------------------------------------


def jumps(excess: Sequence[float | None], **changes: list[bool]) -> list[int]:
    count = len(excess)
    return find_jumps(
        excess,
        changes.get("traded", [True] * count),
        changes.get("eligible", [True] * count),
        RULES.jump.excess_threshold,
        RULES,
    )


def test_clear_jump_and_one_just_below() -> None:
    assert jumps([0.1, 0.2, 0.8, 0.2]) == [2]
    assert jumps([0.1, 0.2, 0.4999, 0.2]) == []
    assert jumps([0.1, 0.5, 0.2]) == [1]  # Exactly 0.50 counts.


def test_one_long_rise_is_a_single_jump() -> None:
    assert jumps([0.0] + [0.9] * 200) == [1]


def test_new_jump_after_61_days_but_not_60() -> None:
    def second_after(days: int) -> list[int]:
        return jumps([0.9] + [0.0] * (days - 1) + [0.9, 0.0])

    assert second_after(60) == [0]
    assert second_after(61) == [0, 61]


def test_new_jump_needs_the_excess_to_fall_below_the_threshold_first() -> None:
    never_fell = [0.9] + [0.6] * 100
    fell_once = [0.9] + [0.6] * 30 + [0.4] + [0.6] * 60
    assert jumps(never_fell) == [0]
    assert jumps(fell_once) == [0, 61]


def test_a_fall_on_a_no_trade_day_does_not_count() -> None:
    excess = [0.9] + [0.6] * 30 + [0.4] + [0.6] * 60
    traded = [True] * len(excess)
    traded[31] = False
    assert jumps(excess, traded=traded) == [0]


def test_no_jump_on_a_day_without_a_trade_or_without_eligibility() -> None:
    assert jumps([0.9, 0.9], traded=[False, True]) == [1]
    assert jumps([0.9, 0.9], eligible=[False, True]) == [1]
    assert jumps([None, 0.9]) == [1]


def test_excess_is_stock_return_minus_compounded_market_return() -> None:
    lag = RULES.jump.return_days
    days = weekdays(lag + 1)
    rows = price_rows(days, [100.0] * lag + [170.0], "A")
    panel = fill_no_trade_days(rows, trading_calendar(rows))
    market = pl.DataFrame({"day": range(lag + 1), "market_return": [None] + [0.01] * lag})
    result = excess_returns(panel, market, RULES)["excess_return"].to_list()
    assert result[:-1] == [None] * lag
    assert result[-1] == pytest.approx(0.70 - (1.01**lag - 1))


def test_excess_is_unknown_when_one_market_day_is_unknown() -> None:
    lag = RULES.jump.return_days
    rows = price_rows(weekdays(lag + 1), [100.0] * lag + [170.0], "A")
    panel = fill_no_trade_days(rows, trading_calendar(rows))
    market = pl.DataFrame(
        {"day": range(lag + 1), "market_return": [None, None] + [0.0] * (lag - 1)}
    )
    assert excess_returns(panel, market, RULES)["excess_return"].to_list()[-1] is None


def market_of(days: list[date], **stocks: Sequence[float | None]) -> pl.DataFrame:
    """A quiet market of five small stocks, plus the stocks under test, in source-row form."""
    quiet = [price_rows(days, [50.0] * len(days), f"QUIET{n}") for n in range(5)]
    return pl.concat(quiet + [price_rows(days, prices, name) for name, prices in stocks.items()])


def run_detection(
    rows: pl.DataFrame,
    top: dict[str, set[date]] | None = None,
    days_without_list: Sequence[date] = (),
) -> set[tuple[str, date]]:
    panel = fill_no_trade_days(rows, trading_calendar(rows)).with_columns(is_company=pl.lit(True))
    members = [(name, day) for name, days in (top or {}).items() for day in days]
    listed = pl.DataFrame(
        members, schema={"stock_id": pl.String, "date": pl.Date}, orient="row"
    ).with_columns(in_top_list=pl.lit(True))
    panel = panel.join(listed, on=["stock_id", "date"], how="left").with_columns(
        in_top_list=pl.when(pl.col("date").is_in(list(days_without_list)))
        .then(None)
        .otherwise(pl.col("in_top_list").fill_null(False))
    )
    found = jump_days(panel, RULES, RULES.jump.excess_threshold)
    return set(found.select("stock_id", "date").iter_rows())


def test_eligibility_is_checked_30_days_before_the_jump() -> None:
    days = weekdays(100)
    prices = [10.0] * 95 + [20.0] * 5
    rows = market_of(days, A=prices)
    assert run_detection(rows) == {("A", days[95])}
    # In the top list on the jump day only: still a jump, because day t-30 decides.
    assert run_detection(rows, {"A": {days[95]}}) == {("A", days[95])}
    # In the top list on day t-30: the jump moves to the first day whose t-30 is allowed.
    assert run_detection(rows, {"A": {days[65]}}) == {("A", days[96])}


def test_wait_counts_trading_days_even_when_the_market_return_is_unknown() -> None:
    # No valid top-500 list on day 100, so the excess return is unknown on days 101 to 130.
    # Day 156 is still 61 trading days after day 95.
    days = weekdays(160)
    rows = market_of(days, A=[10.0] * 95 + [20.0] * 61 + [40.0] * 4)
    found = run_detection(rows, days_without_list=[days[100]])
    assert found == {("A", days[95]), ("A", days[156])}


def test_first_possible_jump_day_needs_history_plus_the_return() -> None:
    first = first_possible_jump_day(RULES)
    assert first == 89  # The 90th trading day.
    days = weekdays(100)
    early = market_of(days, A=[10.0] * (first - 1) + [20.0] * (100 - first + 1))
    exact = market_of(days, A=[10.0] * first + [20.0] * (100 - first))
    assert run_detection(early) == {("A", days[first])}  # Seen late, never before day 89.
    assert run_detection(exact) == {("A", days[first])}


def random_prices(source: random.Random, length: int) -> list[float | None]:
    price, prices = 20.0, list[float | None]()
    for _ in range(length):
        price = max(3.0, price * (1 + source.choice([-0.05, -0.02, 0.0, 0.02, 0.05, 0.10])))
        prices.append(None if source.random() < 0.15 else round(price, 2))
    prices[0] = 20.0
    return prices


@pytest.mark.parametrize("seed", range(4))
def test_deleting_the_future_never_changes_a_jump(seed: int) -> None:
    source = random.Random(seed)
    days = weekdays(150)
    stocks = {f"S{number}": random_prices(source, 150) for number in range(6)}
    top = {name: {day for day in days if source.random() < 0.1} for name in stocks}
    rows = market_of(days, **stocks)
    full = run_detection(rows, top)
    assert full, "the made-up data must contain jumps, or this test proves nothing"
    for cut in range(89, 150, 4):
        shorter = run_detection(rows.filter(pl.col("date") <= days[cut]), top)
        assert shorter == {jump for jump in full if jump[1] <= days[cut]}, f"cut at day {cut}"


def test_a_later_split_that_rescales_old_prices_does_not_change_a_jump() -> None:
    days = weekdays(100)
    rows = market_of(days, A=[10.0] * 95 + [20.0] * 5)
    rescaled = rows.with_columns(pl.col("adj_close") * 0.1)
    assert run_detection(rows) == run_detection(rescaled) == {("A", days[95])}


# --- Periods --------------------------------------------------------------------------------------


def test_periods_drop_the_last_95_trading_days() -> None:
    calendar = pl.DataFrame({"date": weekdays(1400, date(2019, 1, 1))}).with_row_index("day")
    calendar = calendar.with_columns(pl.col("day").cast(pl.Int64))
    table = period_table(calendar, RULES)
    train = table.filter(pl.col("period") == "train").row(0, named=True)
    assert calendar["date"][train["last_day"]] == date(2019, 12, 31)
    assert jump_period(train["last_day"] - 95, table) == ("train", True)
    assert jump_period(train["last_day"] - 94, table) == ("train", False)
    assert jump_period(train["last_day"] + 1, table) == ("tune", True)
    test = table.filter(pl.col("period") == "test").row(0, named=True)
    assert test["last_day"] == 1399  # The last period runs to the end of the dataset.
    assert jump_period(1399, table) == ("test", False)


def test_calendar_that_starts_before_the_study_is_refused() -> None:
    calendar = pl.DataFrame({"day": [0, 1], "date": [date(2011, 12, 30), date(2012, 1, 2)]})
    with pytest.raises(ValueError, match="before the study"):
        period_table(calendar, RULES)
