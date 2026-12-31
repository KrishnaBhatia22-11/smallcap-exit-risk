"""Calendar, no-trade days, security type, identity, price breaks and ex-dates."""

from datetime import date

import polars as pl
import pytest

from exitrisk.clean.actions import effective_days, limit_unknown_days
from exitrisk.clean.breaks import price_steps
from exitrisk.clean.calendar import fill_no_trade_days, trading_calendar
from exitrisk.clean.identity import link_identities
from exitrisk.clean.security import security_type
from exitrisk.config import load_definitions
from tests.helpers import price_rows, weekdays

RULES = load_definitions()


# --- Trading calendar and no-trade days ---------------------------------------------------------


def test_calendar_is_every_date_any_stock_traded() -> None:
    days = weekdays(4)
    rows = pl.concat(
        [
            price_rows(days, [1.0, None, None, 1.0], "A"),
            price_rows(days, [None, 1.0, None, None], "B"),
        ]
    )
    calendar = trading_calendar(rows)
    assert calendar["date"].to_list() == [days[0], days[1], days[3]]  # Nobody traded on day 2.
    assert calendar["day"].to_list() == [0, 1, 2]


def test_no_trade_days_are_added_only_between_first_and_last_row() -> None:
    days = weekdays(6)
    rows = pl.concat(
        [
            price_rows(days, [9.0] * 6, "MARKET"),
            price_rows(days, [None, 10.0, None, None, 12.0, None], "A"),
        ]
    )
    panel = fill_no_trade_days(rows, trading_calendar(rows)).filter(pl.col("stock_id") == "A")
    assert panel["date"].to_list() == days[1:5]
    assert panel["traded"].to_list() == [True, False, False, True]
    assert panel["adj_close"].to_list() == [10.0, 10.0, 10.0, 12.0]
    assert panel["volume"].to_list() == [100, 0, 0, 100]


def test_added_days_cannot_look_like_trades() -> None:
    days = weekdays(3)
    rows = pl.concat([price_rows(days, [1.0] * 3, "M"), price_rows(days, [5.0, None, 6.0], "A")])
    added = fill_no_trade_days(rows, trading_calendar(rows)).filter(~pl.col("traded"))
    assert added.height == 1
    for name in ("open", "high", "low", "close", "prev_close"):
        assert added[name].to_list() == [None]
    assert added["last_raw_close"].to_list() == [5.0]


# --- Security type --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("isin", "kind"),
    [
        ("INE000A01011", "company"),
        ("INE000A20011", "rights_entitlement"),
        ("INF000A01011", "fund"),
        ("IN9000A01011", "dvr"),
        ("INE000A07011", "other"),
        ("", "other"),
        (None, "other"),
    ],
)
def test_only_ordinary_shares_are_companies(isin: str | None, kind: str) -> None:
    table = pl.DataFrame({"isin": [isin]}, schema={"isin": pl.String})
    assert table.select(security_type(RULES.security)).item() == kind


# --- Stock identity ------------------------------------------------------------------------------


def segments(*rows: tuple[str, str, date, date]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=["symbol", "isin", "first", "last"], orient="row")


def ids(table: pl.DataFrame) -> dict[tuple[str, str], str]:
    links = link_identities(table, RULES)
    return {(s, i): k for s, i, k in links.ids.select("symbol", "isin", "stock_id").iter_rows()}


def test_new_symbol_under_the_same_isin_is_one_stock() -> None:
    found = ids(
        segments(
            ("OLD", "INE111A01011", date(2020, 1, 1), date(2020, 6, 1)),
            ("NEW", "INE111A01011", date(2021, 6, 2), date(2022, 6, 1)),
        )
    )
    assert set(found.values()) == {"INE111A01011"}


@pytest.mark.parametrize(("gap_day", "stocks"), [(31, 1), (1, 2)])
def test_new_isin_under_the_same_symbol_links_up_to_30_calendar_days(
    gap_day: int, stocks: int
) -> None:
    # The old ISIN ends on 1 July. 31 July is 30 days later, 1 August is 31 days later.
    first = date(2020, 7, 31) if gap_day == 31 else date(2020, 8, 1)
    found = ids(
        segments(
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("AAA", "INE111A01029", first, date(2021, 1, 1)),
        )
    )
    assert len(set(found.values())) == stocks


def test_reused_symbol_does_not_merge_two_companies() -> None:
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("AAA", "INE222B01011", date(2020, 7, 10), date(2021, 1, 1)),
    )
    links = link_identities(table, RULES)
    assert links.ids["stock_id"].n_unique() == 2
    assert links.doubtful["reason"].to_list() == ["same symbol, different company code"]


def test_overlapping_histories_are_never_linked() -> None:
    # The new ISIN already traded under another symbol while the old one was still trading.
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("BBB", "INE111A01029", date(2020, 3, 1), date(2020, 7, 1)),
        ("AAA", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
    )
    links = link_identities(table, RULES)
    assert links.ids["stock_id"].n_unique() == 2
    assert "histories overlap" in links.doubtful["reason"].to_list()


def test_chain_of_split_then_rename_is_one_stock() -> None:
    found = ids(
        segments(
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("AAA", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
            ("ZZZ", "INE111A01029", date(2021, 1, 4), date(2022, 1, 1)),
        )
    )
    assert set(found.values()) == {"INE111A01011"}


def test_symbol_and_isin_changing_together_is_doubtful_not_linked() -> None:
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("ZZZ", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
    )
    links = link_identities(table, RULES)
    assert links.ids["stock_id"].n_unique() == 2
    assert links.doubtful["reason"].to_list() == ["symbol and ISIN changed together"]


# --- Price breaks --------------------------------------------------------------------------------


def breaks(closes: list[float], opens: list[float], factors: list[float]) -> list[bool]:
    rows = price_rows(weekdays(len(closes)), closes).with_columns(
        open=pl.Series(opens),
        adj_factor_cumulative=pl.Series(factors),
        adj_close=pl.Series(closes) * pl.Series(factors),
    )
    return price_steps(rows, RULES)["price_break"].to_list()


@pytest.mark.parametrize(
    ("open_price", "expected"),
    [(150.0, True), (149.9, False), (100 / 1.5, True), (66.8, False), (100.0, False)],
)
def test_price_break_starts_at_exactly_one_and_a_half_times(
    open_price: float, expected: bool
) -> None:
    assert breaks([100.0, 100.0], [100.0, open_price], [1.0, 1.0]) == [False, expected]


def test_adjusted_bonus_is_not_a_price_break_but_an_unadjusted_one_is() -> None:
    assert breaks([100.0, 50.0], [100.0, 50.0], [0.5, 1.0]) == [False, False]
    assert breaks([100.0, 50.0], [100.0, 50.0], [1.0, 1.0]) == [False, True]


def test_small_dividend_adjustment_does_not_explain_a_big_break() -> None:
    assert breaks([100.0, 200.0], [100.0, 200.0], [0.99, 1.0]) == [False, True]


# --- Corporate action days ------------------------------------------------------------------------


def test_action_takes_effect_on_the_first_traded_day_from_the_ex_date() -> None:
    days = weekdays(5)
    rows = price_rows(days, [10.0, None, None, 5.0, 5.0])
    actions = pl.DataFrame(
        {
            "stock_id": [rows["stock_id"][0]] * 2,
            "ex_date": [days[1], days[4]],
            "type": ["split"] * 2,
        }
    )
    assert effective_days(actions, rows)["effective_date"].to_list() == [days[3], days[4]]


def test_action_after_the_last_trade_has_no_effective_day() -> None:
    days = weekdays(3)
    rows = price_rows(days, [10.0, 10.0, None])
    actions = pl.DataFrame(
        {"stock_id": [rows["stock_id"][0]], "ex_date": [days[2]], "type": ["split"]}
    )
    assert effective_days(actions, rows)["effective_date"].to_list() == [None]


@pytest.mark.parametrize(
    ("kind", "unknown"),
    [
        ("split", True),
        ("bonus", True),
        ("demerger", True),
        ("rights", True),
        ("dividend", False),
        ("buyback", False),
    ],
)
def test_limit_is_unknown_on_four_kinds_of_ex_date(kind: str, unknown: bool) -> None:
    days = weekdays(2)
    rows = price_rows(days, [10.0, 10.0])
    actions = pl.DataFrame(
        {"stock_id": [rows["stock_id"][0]], "ex_date": [days[1]], "type": [kind]}
    )
    found = limit_unknown_days(effective_days(actions, rows), RULES)
    assert found["date"].to_list() == ([days[1]] if unknown else [])
