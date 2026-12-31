"""Profiler tests on tiny made-up tables."""

from collections.abc import Sequence
from datetime import date

import polars as pl
import pytest

from exitrisk.ingest.checks import (
    adjustment_changes,
    count_duplicates,
    impossible_prices,
    instrument_type,
    missing_days,
    resolve_action_symbols,
    unexplained_price_steps,
    value_differences,
    weekly_traders,
    with_previous_row,
    zero_volume_rows,
)
from exitrisk.ingest.coverage import last_full_window_day
from exitrisk.ingest.markdown import to_markdown

D1, D2, D3, D4 = (date(2024, 1, day) for day in (1, 2, 3, 4))


def prices(rows: Sequence[tuple[date, str, float, float, float, float]]) -> pl.DataFrame:
    """Build a price table from (date, symbol, open, high, low, close)."""
    return pl.DataFrame(
        rows, schema=["date", "symbol", "open", "high", "low", "close"], orient="row"
    ).with_columns(
        series=pl.lit("EQ"),
        isin=pl.lit("INE000A01011"),
        prev_close=pl.col("close"),
        volume=pl.lit(10),
        adj_factor_cumulative=pl.lit(1.0),
    )


def test_duplicates_are_found() -> None:
    table = prices([(D1, "A", 1, 1, 1, 1), (D1, "A", 1, 1, 1, 1), (D2, "A", 1, 1, 1, 1)])
    assert count_duplicates(table, ["date", "symbol", "series"]) == 1
    assert count_duplicates(table.unique(), ["date", "symbol", "series"]) == 0


def test_bad_prices_are_found() -> None:
    table = prices(
        [
            (D1, "GOOD", 10, 12, 9, 11),
            (D1, "HIGH_BELOW_LOW", 10, 9, 12, 10),
            (D1, "CLOSE_ABOVE_HIGH", 10, 12, 9, 13),
            (D1, "OPEN_BELOW_LOW", 8, 12, 9, 11),
            (D1, "ZERO", 0, 12, 0, 11),
        ]
    )
    found = impossible_prices(table)
    assert found["high below low"] == 1
    assert found["close outside low-high"] == 2  # HIGH_BELOW_LOW is also outside
    assert found["open outside low-high"] == 2
    assert found["zero, negative or missing price"] == 1
    assert sum(impossible_prices(table.head(1)).values()) == 0


def test_zero_volume_rows_are_counted() -> None:
    table = prices([(D1, "A", 1, 1, 1, 1), (D2, "A", 1, 1, 1, 1)])
    table = table.with_columns(volume=pl.Series([0, 5]))
    assert zero_volume_rows(table) == 1


def test_weekly_traders_are_found() -> None:
    weekly = [(date(2024, 1, day), "WEEKLY", 1, 1, 1, 1) for day in (1, 8, 15, 23)]
    daily = [(date(2024, 1, day), "DAILY", 1, 1, 1, 1) for day in (1, 2, 3, 4)]
    found = weekly_traders(prices(weekly + daily), min_weeks=3)
    assert found["symbol"].to_list() == ["WEEKLY"]


def test_missing_days_only_between_first_and_last_row() -> None:
    table = prices(
        [(day, "FULL", 1, 1, 1, 1) for day in (D1, D2, D3, D4)]
        + [(D1, "GAP", 1, 1, 1, 1), (D4, "GAP", 1, 1, 1, 1)]
        + [(D2, "LATE", 1, 1, 1, 1), (D3, "LATE", 1, 1, 1, 1)]
    )
    result = dict(missing_days(table).select("symbol", "missing").iter_rows())
    assert result == {"GAP": 2, "FULL": 0, "LATE": 0}


@pytest.mark.parametrize(
    ("isin", "kind"),
    [
        ("INE144J01027", "company share"),
        ("INE753W20010", "rights entitlement"),
        ("INF204KB19I1", "fund or ETF"),
        ("IN9155A01020", "DVR or partly paid share"),
        ("", "other"),
    ],
)
def test_instrument_type(isin: str, kind: str) -> None:
    assert pl.DataFrame({"isin": [isin]}).select(instrument_type()).item() == kind


def test_value_differences_reports_each_changed_column() -> None:
    raw = prices([(D1, "A", 1, 1, 1, 1), (D2, "A", 2, 2, 2, 2)])
    changed = raw.with_columns(close=pl.Series([1.0, 9.0]))
    keys = ["date", "symbol", "series"]
    assert sum(value_differences(raw, raw, keys).values()) == 0
    assert value_differences(raw, changed, keys)["close"] == 1
    assert value_differences(raw, changed.head(1), keys)["rows in only one file"] == 1


def test_split_step_is_explained_but_missing_adjustment_is_flagged() -> None:
    table = prices(
        [
            (D1, "SPLIT", 100, 100, 100, 100),
            (D2, "SPLIT", 50, 50, 50, 50),
            (D1, "BROKEN", 1, 1, 1, 1),
            (D2, "BROKEN", 100, 100, 100, 100),
        ]
    ).with_columns(adj_factor_cumulative=pl.Series([0.5, 1.0, 1.0, 1.0]))
    linked = with_previous_row(table)
    assert unexplained_price_steps(linked, 1.5)["symbol"].to_list() == ["BROKEN"]


def test_action_filed_under_a_later_name_is_matched_by_isin() -> None:
    table = prices([(D1, "OLD", 10, 10, 10, 10), (D2, "OLD", 5, 5, 5, 5)])
    table = table.with_columns(adj_factor_cumulative=pl.Series([0.5, 1.0]))
    actions = pl.DataFrame(
        {"symbol": ["NEW"], "isin": ["INE000A01011"], "ex_date": [D2], "type": ["split"]}
    )
    history = pl.DataFrame(
        {
            "isin": ["INE000A01011"] * 2,
            "symbol": ["OLD", "NEW"],
            "valid_from": [D1, D3],
            "valid_to": [D2, D4],
        }
    )
    resolved = resolve_action_symbols(actions, history)
    changes = adjustment_changes(with_previous_row(table), resolved)
    assert changes.rows() == [("split", 1, 0)]


def test_last_full_window_day_counts_trading_days() -> None:
    calendar = [date(2024, 1, day) for day in range(1, 11)]  # 10 trading days
    # Entry can take 1 day and the window 3 days, so the jump needs 4 days after it.
    assert last_full_window_day(calendar, entry_wait=1, window=3) == date(2024, 1, 6)


def test_markdown_table_escapes_pipes() -> None:
    text = to_markdown(pl.DataFrame({"a": ["x|y", None], "n": [1234, 5]}))
    assert text.splitlines() == ["| a | n |", "|---|---|", "| x\\|y | 1,234 |", "|  | 5 |"]
