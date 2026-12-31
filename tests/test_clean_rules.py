"""Calendar, no-trade days, security type, identity, price breaks and ex-dates."""

import random
from datetime import date, timedelta

import polars as pl
import pytest

from exitrisk.clean.actions import effective_days, limit_unknown_days
from exitrisk.clean.breaks import leftover_breaks, price_steps
from exitrisk.clean.calendar import fill_no_trade_days, on_trading_days, trading_calendar
from exitrisk.clean.identity import IdentityLinks, identity_segments, later_stocks, link_identities
from exitrisk.clean.security import security_type
from exitrisk.clean.stops import stop_labels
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


def test_a_trading_day_needs_at_least_one_company_trade() -> None:
    days = weekdays(3)
    rows = pl.DataFrame(
        {
            "date": [days[0], days[0], days[1], days[2]],
            "isin": ["INE000A01011", "INF000A01011", "INF000A01011", "INE000A01011"],
        }
    )
    kept = on_trading_days(rows, RULES)
    assert kept["date"].to_list() == [days[0], days[0], days[2]]  # Only a fund traded on day 1.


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


def test_two_rows_for_one_stock_and_day_are_an_error() -> None:
    rows = price_rows(weekdays(3), [1.0, 1.0, 1.0])
    with pytest.raises(ValueError, match="more than one row"):
        fill_no_trade_days(pl.concat([rows, rows.head(1)]), trading_calendar(rows))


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


def every_day(table: pl.DataFrame) -> pl.DataFrame:
    """Trade dates for made-up stretches: every calendar day from first to last."""
    found = [
        (isin, first + timedelta(days=step))
        for _, isin, first, last in table.iter_rows()
        for step in range((last - first).days + 1)
    ]
    return pl.DataFrame(found, schema={"isin": pl.String, "date": pl.Date}, orient="row")


def link(table: pl.DataFrame) -> IdentityLinks:
    return link_identities(table, RULES, every_day(table))


def link_rows(rows: pl.DataFrame) -> IdentityLinks:
    return link_identities(identity_segments(rows), RULES, rows.select("isin", "date"))


def ids(table: pl.DataFrame) -> dict[tuple[str, str], str]:
    links = link(table)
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
    links = link(table)
    assert links.ids["stock_id"].n_unique() == 2
    assert links.doubtful["reason"].to_list() == ["same symbol, different company code"]


def test_company_code_is_seven_characters_long() -> None:
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("AAA", "INE111B01011", date(2020, 7, 2), date(2021, 1, 1)),  # Only the 7th differs.
    )
    assert link(table).ids["stock_id"].n_unique() == 2


def test_isin_that_already_traded_elsewhere_is_never_linked() -> None:
    # The new ISIN already traded under another symbol while the old one was still trading.
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("BBB", "INE111A01029", date(2020, 3, 1), date(2020, 7, 1)),
        ("AAA", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
    )
    links = link(table)
    assert links.ids["stock_id"].n_unique() == 2
    assert "new ISIN already traded before" in links.doubtful["reason"].to_list()


def test_different_kind_of_security_is_never_linked() -> None:
    table = segments(
        ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
        ("AAA", "INE111A20011", date(2020, 7, 2), date(2020, 7, 20)),
    )
    links = link(table)
    assert links.ids["stock_id"].n_unique() == 2
    assert links.doubtful["reason"].to_list() == ["same symbol, different kind of security"]


def identity_rows(*parts: tuple[str, str, list[date]]) -> pl.DataFrame:
    return pl.concat(
        [
            pl.DataFrame({"symbol": [s] * len(d), "isin": [i] * len(d), "date": d})
            for s, i, d in parts
        ]
    )


def test_a_later_stray_row_never_changes_an_earlier_link() -> None:
    days = weekdays(200)
    old, new = "INE111A01011", "INE111A01029"
    past = identity_rows(("AAA", old, days[:80]), ("AAA", new, days[80:101]))
    later = identity_rows(
        ("AAA", new, days[101:190]), ("AAA", old, days[190:191]), ("AAA", new, days[191:])
    )
    for rows in (past, pl.concat([past, later])):
        ids = link_rows(rows).ids
        assert set(ids["stock_id"]) == {old}


def test_deleting_the_future_never_changes_an_identity() -> None:
    days = weekdays(60)
    a1, a2, a3, b1 = "INE111A01011", "INE111A01029", "INE111A01037", "INE222B01011"
    rows = identity_rows(
        ("AAA", a1, days[:10]),
        ("AAA", a2, days[12:30]),
        ("ZZZ", a2, days[30:40]),
        ("BBB", a3, days[5:20]),
        ("ZZZ", a3, days[41:50]),
        ("AAA", b1, days[31:60]),
        ("AAA", a1, days[30:31]),
    )
    full = link_rows(rows).ids
    for cut in range(5, 60):
        part = rows.filter(pl.col("date") <= days[cut])
        ids = link_rows(part).ids
        joined = ids.join(full, on=["symbol", "isin"], suffix="_full")
        assert joined.height == ids.height
        assert joined.filter(pl.col("stock_id") != pl.col("stock_id_full")).is_empty(), cut


@pytest.mark.parametrize("isin", [None, ""])
def test_missing_isin_is_an_error_not_a_guess(isin: str | None) -> None:
    table = pl.DataFrame(
        [("AAA", isin, date(2020, 1, 1), date(2020, 7, 1))],
        schema={"symbol": pl.String, "isin": pl.String, "first": pl.Date, "last": pl.Date},
        orient="row",
    )
    with pytest.raises(ValueError, match="ISIN"):
        link_identities(table, RULES)


def test_chain_of_split_then_rename_is_one_stock() -> None:
    found = ids(
        segments(
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("AAA", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
            ("ZZZ", "INE111A01029", date(2021, 1, 4), date(2022, 1, 1)),
        )
    )
    assert set(found.values()) == {"INE111A01011"}


JOINED = "same company code, new symbol and ISIN"
OLD = ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1))


@pytest.mark.parametrize(
    ("first", "joined"), [(date(2020, 7, 31), True), (date(2020, 8, 1), False)]
)
def test_new_symbol_and_isin_join_up_to_30_calendar_days(first: date, joined: bool) -> None:
    links = link(segments(OLD, ("ZZZ", "INE111A01029", first, date(2021, 1, 1))))
    assert (links.ids["stock_id"].n_unique() == 1) is joined
    assert links.linked["reason"].to_list() == ([JOINED] if joined else [])
    long_gap = ["same company code, new symbol and ISIN, gap too long"]
    assert links.doubtful["reason"].to_list() == ([] if joined else long_gap)


@pytest.mark.parametrize(
    "isin",
    [
        "INE222B01011",  # Another company code.
        "INE111A20011",  # Same code, but a rights entitlement.
    ],
)
def test_new_symbol_and_isin_need_the_same_company_and_kind(isin: str) -> None:
    links = link(segments(OLD, ("ZZZ", isin, date(2020, 7, 2), date(2021, 1, 1))))
    assert links.ids["stock_id"].n_unique() == 2
    assert links.linked.is_empty()


def test_funds_of_one_fund_house_are_never_joined() -> None:
    # In a fund's ISIN these characters name the fund house, not one fund.
    links = link(
        segments(
            ("F1", "INF111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("F2", "INF111A01029", date(2020, 7, 2), date(2021, 1, 1)),
        )
    )
    assert links.ids["stock_id"].n_unique() == 2
    assert links.doubtful["reason"].to_list() == ["symbol and ISIN changed together"]


def test_two_fitting_old_stocks_are_doubtful() -> None:
    links = link(
        segments(
            OLD,
            ("BBB", "INE111A01029", date(2020, 1, 1), date(2020, 6, 25)),
            ("ZZZ", "INE111A01037", date(2020, 7, 2), date(2021, 1, 1)),
        )
    )
    assert links.ids["stock_id"].n_unique() == 3
    assert links.doubtful["reason"].to_list() == ["more than one old stock fits"] * 2


def test_two_new_stocks_on_one_day_are_doubtful() -> None:
    links = link(
        segments(
            OLD,
            ("YYY", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
            ("ZZZ", "INE111A01037", date(2020, 7, 2), date(2021, 1, 1)),
        )
    )
    assert links.ids["stock_id"].n_unique() == 3
    assert links.doubtful["reason"].to_list() == ["more than one new stock fits"] * 2


def test_an_old_stock_that_still_trades_is_never_joined() -> None:
    links = link(segments(OLD, ("ZZZ", "INE111A01029", date(2020, 7, 1), date(2021, 1, 1))))
    assert links.ids["stock_id"].n_unique() == 2


def test_isin_that_traded_before_is_not_joined_when_it_returns() -> None:
    links = link(
        segments(
            ("QQQ", "INE111A01029", date(2019, 1, 1), date(2019, 2, 1)),
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("ZZZ", "INE111A01029", date(2020, 7, 2), date(2021, 1, 1)),
        )
    )
    assert links.ids["stock_id"].n_unique() == 2


def test_join_after_an_earlier_rename_and_split_keeps_the_first_isin() -> None:
    found = ids(
        segments(
            OLD,
            ("AAA", "INE111A01029", date(2020, 7, 2), date(2020, 9, 1)),
            ("BBB", "INE111A01029", date(2020, 9, 2), date(2020, 12, 1)),
            ("ZZZ", "INE111A01037", date(2020, 12, 5), date(2021, 6, 1)),
        )
    )
    assert set(found.values()) == {"INE111A01011"}


@pytest.mark.parametrize("name", ["AAA", "CCC"])
def test_going_back_to_an_older_symbol_is_joined_like_any_new_symbol(name: str) -> None:
    links = link(
        segments(
            ("AAA", "INE111A01011", date(2019, 1, 1), date(2020, 1, 1)),
            ("BBB", "INE111A01011", date(2020, 1, 2), date(2020, 6, 1)),
            (name, "INE111A01029", date(2020, 6, 10), date(2021, 1, 1)),
        )
    )
    assert links.ids["stock_id"].n_unique() == 1
    assert links.linked["reason"].to_list() == [JOINED]
    assert links.linked["old_symbol"].to_list() == ["BBB"]
    assert links.doubtful.is_empty()


def test_one_old_stock_with_two_isins_counts_once() -> None:
    # Both old ISINs belong to one stock and ended less than 30 days before, so one stock fits.
    links = link(
        segments(
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 6, 20)),
            ("AAA", "INE111A01029", date(2020, 6, 21), date(2020, 7, 1)),
            ("ZZZ", "INE111A01037", date(2020, 7, 5), date(2021, 1, 1)),
        )
    )
    assert set(links.ids["stock_id"]) == {"INE111A01011"}
    assert links.linked["old_last"].to_list() == [date(2020, 6, 20), date(2020, 7, 1)]


def test_a_stock_that_was_linked_that_same_day_is_still_trading() -> None:
    # AAA goes on under a new ISIN on 5 July, so on that day it has not gone silent.
    links = link(
        segments(
            ("AAA", "INE111A01011", date(2020, 1, 1), date(2020, 7, 1)),
            ("AAA", "INE111A01029", date(2020, 7, 5), date(2021, 1, 1)),
            ("ZZZ", "INE111A01037", date(2020, 7, 5), date(2021, 1, 1)),
        )
    )
    ids = dict(links.ids.select("isin", "stock_id").iter_rows())
    assert ids["INE111A01029"] == "INE111A01011"
    assert ids["INE111A01037"] == "INE111A01037"


def test_only_the_last_name_of_a_silent_company_is_listed() -> None:
    links = link(
        segments(
            ("AAA", "INE111A01011", date(2019, 1, 1), date(2020, 1, 1)),
            ("BBB", "INE111A01011", date(2020, 1, 2), date(2020, 6, 1)),
            ("CCC", "INE111A01029", date(2021, 1, 1), date(2021, 6, 1)),
        )
    )
    assert links.doubtful["old_symbol"].to_list() == ["BBB"]


def test_later_stock_is_the_next_one() -> None:
    table = pl.DataFrame(
        {
            "stock_id": [
                "INE111A01011",
                "INE111A01029",
                "INE111A01037",
                "INE222B01011",
                "INE222B01029",
            ],
            "security_type": ["company"] * 5,
            "first_traded_date": [
                date(2012, 1, 1),
                date(2018, 1, 1),
                date(2015, 1, 1),
                date(2016, 1, 1),
                date(2017, 1, 1),  # Starts on the last day of the one above, not after it.
            ],
            "last_traded_date": [
                date(2013, 1, 1),
                date(2019, 1, 1),
                date(2016, 1, 1),
                date(2017, 1, 1),
                date(2019, 1, 1),
            ],
        }
    )
    found = dict(later_stocks(table, RULES).iter_rows())
    assert found == {"INE111A01011": "INE111A01037", "INE111A01037": "INE111A01029"}


def test_join_uses_the_last_trade_before_the_new_isin_not_a_later_one() -> None:
    # On day 12 the old stock has been silent for two days. That it trades again on day 20 is not
    # known yet, so the answer on day 12 must be the same with and without that row.
    days = weekdays(30)
    old, new = "INE111A01011", "INE111A01029"
    past = identity_rows(("AAA", old, days[:10]), ("ZZZ", new, days[12:15]))
    later = identity_rows(("AAA", old, days[20:21]))
    for rows in (past, pl.concat([past, later])):
        assert set(link_rows(rows).ids["stock_id"]) == {old}


def test_missing_trade_dates_are_an_error_when_they_matter() -> None:
    table = segments(OLD, ("ZZZ", "INE111A01029", date(2020, 3, 1), date(2021, 1, 1)))
    with pytest.raises(ValueError, match="trade dates"):
        link_identities(table, RULES)


@pytest.mark.parametrize("seed", range(6))
def test_deleting_the_future_never_changes_a_join(seed: int) -> None:
    source, days = random.Random(seed), weekdays(120)
    parts = []
    for company in ("INE111A", "INE222B", "INE333C", "INE444D"):
        for number in range(6):
            isin, start = f"{company}010{number}1", source.randrange(110)
            for _ in range(source.choice([1, 2])):
                end = start + source.randrange(1, 40)
                symbol = source.choice("PQRSTUV") + company[3]
                chosen = [day for day in days[start:end] if source.random() < 0.8]
                if chosen:
                    parts.append((symbol, isin, chosen))
                start = end + source.randrange(0, 20)
    rows = identity_rows(*parts).unique(["symbol", "date"], keep="first", maintain_order=True)
    full = link_rows(rows).ids
    joins = 0
    for cut in range(5, 120):
        found = link_rows(rows.filter(pl.col("date") <= days[cut]))
        joins += JOINED in found.linked["reason"].to_list()
        both = found.ids.join(full, on=["symbol", "isin"], suffix="_full")
        assert both.height == found.ids.height
        assert both.filter(pl.col("stock_id") != pl.col("stock_id_full")).is_empty(), cut
    assert joins, "the made-up data must contain joins, or this test proves nothing"


# --- Stops ---------------------------------------------------------------------------------------


def stops(*stocks: tuple[str, date, int, str | None], kind: str = "company") -> dict[str, object]:
    table = pl.DataFrame(
        stocks,
        schema={
            "stock_id": pl.String,
            "last_traded_date": pl.Date,
            "silent_days_at_end": pl.Int64,
            "later_stock_id": pl.String,
        },
        orient="row",
    ).with_columns(security_type=pl.lit(kind))
    found = stop_labels(table, RULES)
    return {name: (a, b) for name, a, b in found[["stock_id", "stop_label", "mass_stop"]].rows()}


def test_stop_labels() -> None:
    day = date(2020, 1, 1)
    assert stops(
        ("A", day, 0, None), ("B", day, 59, None), ("C", day, 60, None), ("D", day, 60, "X")
    ) == {
        "A": ("trading", False),
        "B": ("stop_unconfirmed", False),
        "C": ("stopped", False),
        "D": ("came_back_later", False),
    }


@pytest.mark.parametrize(("count", "mass"), [(9, False), (10, True)])
def test_mass_stop_needs_10_companies_with_the_same_last_trade_date(count: int, mass: bool) -> None:
    same = [(f"S{number}", date(2020, 1, 1), 100, None) for number in range(count)]
    found = stops(*same, ("OTHER", date(2020, 1, 2), 99, None))
    assert found["S0"] == ("stopped", mass)
    assert found["OTHER"] == ("stopped", False)


def test_mass_stop_is_only_for_confirmed_stops_of_companies() -> None:
    recent = [(f"S{number}", date(2020, 1, 1), 5, None) for number in range(20)]
    assert stops(*recent)["S0"] == ("stop_unconfirmed", False)
    returned = [(f"S{number}", date(2020, 1, 1), 100, "X") for number in range(20)]
    assert stops(*returned)["S0"] == ("came_back_later", False)
    funds = [(f"S{number}", date(2020, 1, 1), 100, None) for number in range(20)]
    assert stops(*funds, kind="fund")["S0"] == ("stopped", False)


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


@pytest.mark.parametrize(
    ("step", "status", "expected"),
    [
        (1.26, "adjusted", True),
        (1.25, "adjusted", False),  # The rule says above 1.25.
        (0.79, "adjusted", True),
        (0.80, "adjusted", False),
        (1.40, "not_adjusted", False),
        (1.40, "unclear", False),
        (None, "adjusted", False),
    ],
)
def test_adjusted_action_with_a_large_step_left_is_a_break(
    step: float | None, status: str, expected: bool
) -> None:
    table = pl.DataFrame(
        {"step_left": [step], "status": [status]}, schema_overrides={"step_left": pl.Float64}
    )
    assert leftover_breaks(table, RULES)["leftover_break"].to_list() == [expected]


def test_steps_never_compare_two_different_stocks() -> None:
    days = weekdays(2)
    rows = pl.concat([price_rows(days, [1.0, 1.0], "A"), price_rows(days, [100.0, 100.0], "B")])
    assert price_steps(rows, RULES)["price_break"].to_list() == [False] * 4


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


def test_effective_day_belongs_to_the_same_stock_and_is_a_real_trade() -> None:
    days = weekdays(5)
    rows = pl.concat(
        [price_rows(days, [9.0] * 5, "OTHER"), price_rows(days, [10.0, None, None, 5.0, 5.0], "A")]
    )
    actions = pl.DataFrame({"stock_id": ["A"], "ex_date": [days[1]], "type": ["split"]})
    filled = fill_no_trade_days(rows, trading_calendar(rows))
    for table in (rows, filled):  # Added no-trade rows must not count as trades.
        assert effective_days(actions, table)["effective_date"].to_list() == [days[3]]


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
    dated = effective_days(actions, rows).with_columns(cash_amount=0.1, last_raw_close=10.0)
    assert limit_unknown_days(dated, RULES)["date"].to_list() == ([days[1]] if unknown else [])


def unknown_after(*cash: float | None, close: float | None = 100.0) -> bool:
    day = date(2020, 1, 1)
    actions = pl.DataFrame(
        {
            "stock_id": ["A"] * len(cash),
            "type": ["dividend"] * len(cash),
            "effective_date": [day] * len(cash),
            "cash_amount": cash,
            "last_raw_close": [close] * len(cash),
        },
        schema_overrides={"cash_amount": pl.Float64, "last_raw_close": pl.Float64},
    )
    return limit_unknown_days(actions, RULES).height == 1


def test_limit_is_unknown_from_a_dividend_of_2_percent() -> None:
    assert unknown_after(2.0) is True
    assert unknown_after(1.99) is False
    assert unknown_after(2.3, close=115.0) is True  # Computer noise does not decide.
    assert unknown_after(0.1, close=None) is True  # Nothing to compare with.
    assert unknown_after(1.0, 1.0) is True  # Two dividends on one day add up.
    assert unknown_after(None) is True  # The amount is not in the notice, so we cannot rule it out.


def test_only_dividends_count_and_one_missing_amount_is_enough() -> None:
    assert unknown_after(0.5, None) is True
    day = date(2020, 1, 1)
    actions = pl.DataFrame(
        {
            "stock_id": ["A", "A"],
            "type": ["dividend", "buyback"],
            "effective_date": [day, day],
            "cash_amount": [0.5, 90.0],  # The price of a buyback is not a dividend.
            "last_raw_close": [100.0, 100.0],
        }
    )
    assert limit_unknown_days(actions, RULES).is_empty()
