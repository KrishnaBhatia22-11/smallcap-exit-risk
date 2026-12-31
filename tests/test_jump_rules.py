"""Small stock, market return, price limits, locked days, jumps and periods."""

import random
from collections.abc import Mapping, Sequence
from datetime import date

import polars as pl
import pytest

from exitrisk.clean.calendar import fill_no_trade_days, trading_calendar
from exitrisk.config import Definitions, load_definitions
from exitrisk.jumps.detect import daily_measures, excess_returns, jump_days, jumps_in
from exitrisk.jumps.limits import limit_flags
from exitrisk.jumps.market import market_returns
from exitrisk.jumps.periods import first_possible_jump_day, jump_period, period_table
from exitrisk.jumps.small import small_stock_flags
from tests.helpers import market_of, price_rows, random_prices, study_panel, weekdays

RULES = load_definitions()
# The hand-made markets below have a few stocks only. The minimum of 30 has its own test.
FEW = RULES.model_copy(
    update={"market_return": RULES.market_return.model_copy(update={"min_stocks": 1})}
)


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


BACK = RULES.jump.return_days  # 30


def month(first: float, last: float | None, middle: float | None = None) -> list[float | None]:
    """31 closes: day t-30, 29 days in between, and day t."""
    closes = [first, *([middle] * (BACK - 1)), last]
    return [None if close is None else float(close) for close in closes]


def on_the_last_day(
    closes: dict[str, list[float | None]],
    small_at_start: str,
    small_at_end: str = "",
    rules: Definitions = FEW,
) -> dict[str, object]:
    """The market return on day t. Every stock is small only on the days that are named."""
    flags = {
        name: [name in small_at_start.split(), *[False] * (BACK - 1), name in small_at_end.split()]
        for name in closes
    }
    quiet = {"CLOCK": [1.0] * (BACK + 1)}  # Trades every day, so that every day exists.
    panel = flat_panel({**closes, **quiet}, {**flags, "CLOCK": [False] * (BACK + 1)})
    return market_returns(panel, rules).row(BACK, named=True)


def test_market_return_is_the_median_of_30_day_returns() -> None:
    closes = {"A": month(100, 96), "B": month(100, 102), "C": month(100, 190)}
    found = on_the_last_day(closes, "A B C")
    assert found["day"] == BACK
    assert found["market_period_return"] == pytest.approx(0.02)
    assert found["market_stocks"] == 3


def test_market_return_of_an_even_number_of_stocks_is_the_middle_of_two() -> None:
    closes = {
        name: month(100, last) for name, last in zip("ABCD", (90, 100, 110, 300), strict=True)
    }
    assert on_the_last_day(closes, "A B C D")["market_period_return"] == pytest.approx(0.05)


def test_market_return_does_not_link_daily_medians() -> None:
    # Each day one stock rises 10% and two fall 1%. Every daily median is a fall of 1%, so the
    # old rule gave a loss. But over 30 days each stock rose ten times and gained about 112%.
    closes: dict[str, list[float | None]] = {}
    for turn, name in enumerate("ABC"):
        price, prices = 100.0, list[float | None]([100.0])
        for day in range(BACK):
            price *= 1.10 if day % 3 == turn else 0.99
            prices.append(price)
        closes[name] = prices
    found = on_the_last_day(closes, "A B C")["market_period_return"]
    assert found == pytest.approx(1.10**10 * 0.99**20 - 1)


def test_market_return_uses_the_small_list_of_30_days_before() -> None:
    closes = {"A": month(100, 110), "B": month(100, 150)}
    # A was small on day t-30, and B only on day t.
    found = on_the_last_day(closes, "A", small_at_end="B")
    assert (found["market_period_return"], found["market_stocks"]) == (pytest.approx(0.10), 1)


def test_market_return_looks_exactly_30_days_back() -> None:
    days = BACK + 2
    small = {"A": [True, *[False] * (days - 1)]}
    panel = flat_panel({"A": [100.0, 100.0, *[90.0] * (days - 3), 120.0]}, small)
    found = market_returns(panel, FEW)["market_period_return"].to_list()
    # On day 30 the stock is compared with day 0. On day 31, day 1 was not a small day.
    assert found == [None] * BACK + [pytest.approx(-0.10), None]


def test_market_return_leaves_out_a_stock_that_did_not_trade_on_the_last_day() -> None:
    closes = {"A": month(100, 110), "B": month(100, None, middle=300)}
    found = on_the_last_day(closes, "A B")
    assert (found["market_period_return"], found["market_stocks"]) == (pytest.approx(0.10), 1)


def test_market_return_starts_from_the_last_close_if_there_was_no_trade_30_days_before() -> None:
    names = {"A": [80.0, None, *[90.0] * (BACK - 1), 100.0]}
    small = {"A": [False, True, *[False] * BACK]}
    panel = flat_panel({**names, "CLOCK": [1.0] * (BACK + 2)}, {**small, "CLOCK": [False] * 32})
    assert market_returns(panel, FEW)["market_period_return"][-1] == pytest.approx(0.25)


def test_market_return_uses_adjusted_prices() -> None:
    days = weekdays(BACK + 1)
    rows = price_rows(days, [100.0] * BACK + [55.0], "A")
    panel = fill_no_trade_days(rows, trading_calendar(rows)).with_columns(
        small=pl.lit(True),
        adj_close=pl.when(pl.col("day") < BACK).then(50.0).otherwise(55.0),
    )
    assert market_returns(panel, FEW)["market_period_return"][-1] == pytest.approx(0.10)


def test_market_return_is_unknown_without_any_small_stock() -> None:
    found = on_the_last_day({"A": month(100, 110)}, "")
    assert (found["market_period_return"], found["market_stocks"]) == (None, 0)


def test_market_return_needs_at_least_30_stocks() -> None:
    def last_day(count: int) -> dict[str, object]:
        closes = {f"S{number}": month(100, 101) for number in range(count)}
        return on_the_last_day(closes, " ".join(closes), rules=RULES)

    assert last_day(29) == {"day": BACK, "market_period_return": None, "market_stocks": 29}
    assert last_day(30) == {
        "day": BACK,
        "market_period_return": pytest.approx(0.01),
        "market_stocks": 30,
    }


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


def jumps(
    excess: Sequence[float | None],
    own: Sequence[float | None] | None = None,
    threshold: float = RULES.jump.excess_threshold,
    **changes: list[bool],
) -> list[int]:
    """The jump days of one stock. Without `own`, the stock itself rose a lot every day."""
    count = len(excess)
    table = pl.DataFrame(
        {
            "stock_id": ["A"] * count,
            "date": weekdays(count),
            "day": list(range(count)),
            "traded": changes.get("traded", [True] * count),
            "eligible": changes.get("eligible", [True] * count),
            "stock_return": pl.Series([9.0] * count if own is None else own, dtype=pl.Float64),
            "excess_return": pl.Series(excess, dtype=pl.Float64),
        }
    )
    found: list[int] = jumps_in(table, RULES, threshold)["day"].to_list()
    return found


def test_clear_jump_and_one_just_below() -> None:
    assert jumps([0.1, 0.2, 0.8, 0.2]) == [2]
    assert jumps([0.1, 0.2, 0.4999, 0.2]) == []
    assert jumps([0.1, 0.5, 0.2]) == [1]  # Exactly 0.50 counts.


@pytest.mark.parametrize(
    ("own", "excess", "expected"),
    [
        (0.5, 0.5, True),
        (0.4999, 0.9, False),  # The market fell, but the stock itself rose less than half.
        (0.9, 0.4999, False),  # The stock rose, but so did the market.
        (0.5 - 1e-12, 0.5 - 1e-12, True),  # Computer noise does not decide.
    ],
)
def test_a_jump_needs_both_returns(own: float, excess: float, expected: bool) -> None:
    assert jumps([0.0, excess], [0.0, own]) == ([1] if expected else [])


def test_the_own_return_stays_at_its_line_in_the_other_jump_runs() -> None:
    assert jumps([0.0, 0.45], [0.0, 0.45], threshold=0.40) == []
    assert jumps([0.0, 0.45], [0.0, 0.50], threshold=0.40) == [1]
    assert jumps([0.0, 0.70], [0.0, 0.90], threshold=0.75) == []


def test_either_return_ends_the_rise() -> None:
    high = [0.9] + [0.6] * 99
    dip = [0.9] + [0.6] * 30 + [0.4] + [0.6] * 68
    assert jumps(high, high) == [0]
    assert jumps(dip, high) == [0, 61]
    assert jumps(high, dip) == [0, 61]


def test_a_day_with_an_unknown_market_does_not_end_the_rise() -> None:
    excess = [0.9] + [0.6] * 30 + [None] + [0.6] * 68
    own = [0.9] + [0.6] * 30 + [0.4] + [0.6] * 68
    assert jumps(excess, own) == [0]


def test_a_stock_that_only_beats_a_falling_market_does_not_jump() -> None:
    days = weekdays(100)
    fallen = [50.0] * 95 + [35.0] * 5  # The market loses 30%.
    quiet = [price_rows(days, fallen, f"QUIET{n}") for n in range(30)]
    some = price_rows(days, [10.0] * 95 + [14.9] * 5, "A")  # Up 49%, so 79% above the market.
    enough = price_rows(days, [10.0] * 95 + [15.0] * 5, "B")
    assert run_detection(pl.concat([*quiet, some, enough])) == {("B", days[95])}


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


def excess_on_the_last_day(market_period_return: float | None) -> list[float | None]:
    rows = price_rows(weekdays(BACK + 1), [100.0] * BACK + [170.0], "A")
    panel = fill_no_trade_days(rows, trading_calendar(rows))
    market = pl.DataFrame(
        {"day": range(BACK + 1), "market_period_return": [0.5] * BACK + [market_period_return]},
        schema_overrides={"market_period_return": pl.Float64},
    )
    found: list[float | None] = excess_returns(panel, market, RULES)["excess_return"].to_list()
    return found


def test_excess_is_stock_return_minus_the_market_return_of_the_same_day() -> None:
    assert excess_on_the_last_day(0.10) == [None] * BACK + [pytest.approx(0.60)]


def test_excess_is_unknown_when_the_market_return_is_unknown() -> None:
    assert excess_on_the_last_day(None)[-1] is None


def run_detection(
    rows: pl.DataFrame,
    top: dict[str, set[date]] | None = None,
    days_without_list: Sequence[date] = (),
) -> set[tuple[str, date]]:
    panel = study_panel(rows, top, days_without_list)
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
    # No valid top-500 list on days 100 to 110, so nothing was small and the market return is
    # unknown on days 130 to 140. Day 156 is still 61 trading days after day 95.
    days = weekdays(160)
    rows = market_of(days, A=[10.0] * 95 + [20.0] * 61 + [40.0] * 4)
    found = run_detection(rows, days_without_list=days[100:111])
    assert found == {("A", days[95]), ("A", days[156])}
    unknown = daily_measures(study_panel(rows, days_without_list=days[100:111]), RULES)
    empty = unknown.filter(pl.col("market_period_return").is_null())["day"].unique().sort()
    assert empty.to_list() == [*range(89), *range(130, 141)]


def test_first_possible_jump_day_needs_history_plus_the_return() -> None:
    first = first_possible_jump_day(RULES)
    assert first == 89  # The 90th trading day.
    days = weekdays(100)
    early = market_of(days, A=[10.0] * (first - 1) + [20.0] * (100 - first + 1))
    exact = market_of(days, A=[10.0] * first + [20.0] * (100 - first))
    assert run_detection(early) == {("A", days[first])}  # Seen late, never before day 89.
    assert run_detection(exact) == {("A", days[first])}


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
