"""Stock histories must look as if the data ended on the last open day."""

from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.config import DEFINITIONS_PATH
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.jumps.limits import limit_flags
from exitrisk.outcomes.build import check_placement
from exitrisk.outcomes.history import history_labels, stock_paths, without_silent_tail
from exitrisk.outcomes.later import later_move
from exitrisk.outcomes.windows import (
    FUTURE,
    Market,
    events_by_stock,
    follow,
    future_columns,
    marks_of,
)
from exitrisk.proofs.outcome_agreement import compare_windows
from exitrisk.proofs.second_outcomes import read
from tests.helpers import RULES, path, weekdays
from tests.stress_market import DAYS, name_of, stress_panel, write_stress


def rows(name: str, trades: list[int], until: int) -> pl.DataFrame:
    """One stock with a row on each day from its first trade to `until`."""
    days, dates = list(range(trades[0], until + 1)), weekdays(400, date(2020, 1, 1))
    traded = [day in trades for day in days]
    return pl.DataFrame(
        {
            "stock_id": [name] * len(days),
            "day": days,
            "date": [dates[day] for day in days],
            "traded": traded,
            "adj_close": [10.0] * len(days),
            "upper_locked": [False] * len(days),
            "lower_locked": [False] * len(days),
            "locked_low_confidence": [False] * len(days),
        }
    )


def test_added_rows_at_the_end_are_cut_because_they_give_away_a_later_trade() -> None:
    # The stock trades on day 100 and again after the cut. The panel has added rows up to the cut.
    table = pl.concat([rows(name_of(1), list(range(101)), 199), rows(name_of(2), [0, 199], 199)])
    assert without_silent_tail(table).group_by("stock_id").len().sort("stock_id")[
        "len"
    ].to_list() == [101, 200]
    found = stock_paths(table, 199, RULES)[name_of(1)]
    assert (found.last_row_day, found.last_market_day) == (100, 199)
    labels = history_labels(table, 199, RULES)
    assert labels["stop_label"].to_list() == ["stopped", "trading"]
    assert labels["silent_days_at_end"].to_list() == [99, 0]


@pytest.mark.parametrize(("last", "label"), [(139, "stopped"), (140, "stop_unconfirmed")])
def test_a_stop_needs_60_silent_days_before_the_cut(last: int, label: str) -> None:
    table = pl.concat([rows(name_of(1), [0, last], last), rows(name_of(2), [0, 199], 199)])
    assert history_labels(table, 199, RULES)["stop_label"][0] == label


def test_only_a_new_stock_that_starts_before_the_cut_means_came_back_later() -> None:
    old, other = rows(name_of(1), [0, 50], 50), rows(name_of(2), [0, 199], 199)
    back = rows(name_of(1, 2), [70, 199], 199)
    with_it = history_labels(pl.concat([old, other, back]), 199, RULES)
    without = history_labels(pl.concat([old, other]), 199, RULES)
    assert with_it["stop_label"][0] == "came_back_later"
    assert without["stop_label"][0] == "stopped"


@pytest.mark.parametrize(("companies", "mass"), [(9, False), (10, True)])
def test_a_mass_stop_needs_10_companies_with_the_same_last_trade(
    companies: int, mass: bool
) -> None:
    table = pl.concat(
        [rows(name_of(n), [0, 50], 50) for n in range(companies)]
        + [rows(name_of(99), [0, 199], 199)]
    )
    assert history_labels(table, 199, RULES)["mass_stop"].to_list() == [mass] * companies + [False]


def test_rows_after_the_last_day_are_refused() -> None:
    with pytest.raises(ValueError, match="after the last day"):
        history_labels(rows(name_of(1), [0, 60], 60), 59, RULES)
    with pytest.raises(ValueError, match="one row for each trading day"):
        stock_paths(rows(name_of(1), list(range(9)), 8).filter(pl.col("day") != 4), 8, RULES)


def test_an_event_after_the_last_day_or_placed_by_a_later_trade_stops_the_run() -> None:
    last = date(2021, 12, 31)
    events = pl.DataFrame(
        {
            "stock_id": ["A"],
            "day": [5],
            "date": [date(2022, 1, 3)],
            "kind": ["rights"],
            "ex_date": [date(2021, 12, 30)],
        }
    )
    with pytest.raises(ValueError, match="after the last open day"):
        events_by_stock(events, last)
    with pytest.raises(ValueError, match="placed by a trade in the test period"):
        check_placement(events, last)
    check_placement(events.with_columns(ex_date=pl.lit(date(2022, 1, 3))), last)


def test_later_move_uses_real_trades_and_the_last_price() -> None:
    stock = path([100, 80, 130, None, 90], market_days=10)
    move = later_move(stock, 0, 5)
    assert move.at_end == pytest.approx(-0.10)
    assert move.highest == pytest.approx(0.30)
    assert later_move(stock, 1, 1).highest is None
    assert later_move(path([100, None, None, 50]), 0, 2).highest is None


def test_marks_by_name() -> None:
    assert marks_of(True, False) == {"late"}
    assert marks_of(False, True) == {"cheap_locks"}


def test_a_sensitivity_run_changes_the_window_and_the_crash_line_and_marks_are_carried() -> None:
    # Falls 35% on day 40 and 45% on day 80 after entry.
    stock = path([100.0] * 42 + [65.0] * 40 + [55.0] * 60)
    dates = weekdays(len(stock.adj_close))
    market = Market({"A": stock}, dates, {})
    days = pl.DataFrame({"stock_id": ["A"], "day": [0], "last_raw_close": [100.0]})
    found = {}
    for run in sensitivity_runs(RULES):
        item = follow(days, market, run, RULES).outcomes[0]
        found[run.name] = (item.crashed, item.window_end - item.entry_day)  # type: ignore[operator]
    assert found["base"] == (False, 60)
    assert found["crash 0.3"] == (True, 60)
    assert found["window 30"] == (False, 30)
    assert found["window 90"] == (True, 90)
    marked = days.with_columns(late=pl.lit(True), heavy_only_cheap_locks=pl.lit(False))
    base = sensitivity_runs(RULES)[0]
    assert follow(marked, market, base, RULES).outcomes[0].marks == {"late"}
    assert follow(days, market, base, RULES).outcomes[0].marks == frozenset()


def test_both_methods_agree_on_thousands_of_hard_windows(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    seen: dict[str, set[object]] = {}
    for seed in (3, 4, 5):
        folder = tmp_path_factory.mktemp("stress") / "data"
        data = write_stress(folder, seed)
        days = data.table.filter(pl.col("traded") & (pl.col("day") >= 30)).select(
            "stock_id", "day", "last_raw_close"
        )
        windows = follow(days, data.market, sensitivity_runs(RULES)[0], RULES)
        agreement = compare_windows(windows, data, read(folder, DEFINITIONS_PATH), {})
        assert agreement.total == 0, agreement.examples
        assert agreement.windows > 5000
        columns = future_columns(windows, data.market)
        for name in columns.columns:
            if columns.schema[name] in (pl.String, pl.Boolean):
                seen.setdefault(name, set()).update(columns[name].unique().to_list())
    # The made-up market is only a test if every kind of answer really occurs in it.
    assert seen[FUTURE + "status"] == {"complete", "incomplete", "not_enterable"}
    assert seen[FUTURE + "stop_status"] >= {"trading", "came_back_later", "stopped"}
    assert seen[FUTURE + "exit_status"] >= {"no_decision", "exited", "no_exit"}
    for name in ("crashed", "trapped", "mass_stop", "weekly", "weekly_or_silent", "buyback"):
        assert seen[FUTURE + name] >= {True, False}, name
    for name in ("trapped_from_silent_tail", "trapped_from_low_confidence", "no_trade_only_run"):
        assert seen[FUTURE + name] >= {True, False}, name
    for name in ("other_action", "demerger", "price_break"):
        assert seen[FUTURE + name] >= {True, False}, name


def test_the_second_method_refuses_prices_of_the_test_period(tmp_path: Path) -> None:
    write_stress(tmp_path / "data")
    file = tmp_path / "data" / "panel" / "panel_2015.parquet"
    late = pl.read_parquet(file).with_columns(date=pl.lit(date(2022, 1, 1)))
    late.write_parquet(file)
    with pytest.raises(ValueError, match="sealed test period"):
        read(tmp_path / "data", DEFINITIONS_PATH)


def test_the_stress_market_has_the_days_it_says() -> None:
    panel, _, calendar = stress_panel()
    assert calendar.height == DAYS
    assert limit_flags(panel, RULES)["lower_locked"].sum() > 200
