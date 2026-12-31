"""Checks that were added after the first real run."""

from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.checks.after_first_run import (
    adjusted_inside,
    direct_returns,
    market_line,
    price_bands,
    sure_locked_jumps,
)
from exitrisk.checks.limits import daily_moves
from exitrisk.ingest.download import load_data_config
from exitrisk.jumps.build import OpenResult, load_companies, open_part
from tests.helpers import RULES
from tests.study_files import made_up_panel, write_dataset
from tests.test_jump_checks import limit_days

SETTINGS = load_data_config(Path("config/data.yaml")).jumps
UNTIL = date(2021, 12, 31)


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("later")
    write_dataset(folder, made_up_panel(seed=11))
    return folder


@pytest.fixture(scope="module")
def result(data: Path) -> OpenResult:
    return open_part(
        load_companies(data / "panel", UNTIL),
        pl.read_parquet(data / "events.parquet"),
        pl.read_parquet(data / "calendar.parquet"),
        RULES,
    )


def one_day(returns: list[float], **columns: object) -> pl.DataFrame:
    base = {"day": 40, "eligible": True, "traded": True, "market_period_return": -0.06}
    return pl.DataFrame({"stock_return": returns}).with_columns(
        **{name: pl.lit(value) for name, value in {**base, **columns}.items()}
    )


def test_the_direct_market_is_the_middle_of_stocks_that_could_jump() -> None:
    enough = RULES.market_return.min_stocks
    counted = one_day([0.01] * (enough - 1) + [0.9])
    ignored = pl.concat([one_day([5.0] * 50, eligible=False), one_day([5.0] * 50, traded=False)])
    row = direct_returns(pl.concat([counted, ignored]), RULES).row(0, named=True)
    assert row["direct"] == pytest.approx(0.01)
    assert row["linked"] == pytest.approx(-0.06)
    assert row["stocks"] == enough
    assert direct_returns(counted.head(enough - 1), RULES).is_empty()


def test_the_market_line_counts_the_same_jumps_as_the_build(data: Path, result: OpenResult) -> None:
    calendar = pl.read_parquet(data / "calendar.parquet").filter(pl.col("date") <= UNTIL)
    line = market_line(result.table, calendar, RULES)
    assert line.jumps == result.jumps.height
    below = result.jumps.filter(pl.col("stock_return") < RULES.jump.excess_threshold - 1e-9)
    assert line.own_rise_below == below.height
    assert 0 < line.in_both <= min(line.jumps, line.jumps_direct)


def test_a_line_equal_to_the_direct_market_changes_nothing(data: Path, result: OpenResult) -> None:
    calendar = pl.read_parquet(data / "calendar.parquet").filter(pl.col("date") <= UNTIL)
    direct = direct_returns(result.table, RULES).select("day", "direct")
    same = (
        result.table.join(direct, on="day", how="left")
        .with_columns(market_period_return=pl.col("direct"))
        .with_columns(excess_return=pl.col("stock_return") - pl.col("direct"))
        .drop("direct")
        .sort("stock_id", "date")
    )
    line = market_line(same, calendar, RULES)
    assert line.linked == pytest.approx(line.direct)
    assert line.linked_too_low == 0
    assert line.jumps == line.jumps_direct == line.in_both


def test_price_bands_put_every_day_in_one_band() -> None:
    moves = daily_moves(limit_days([0.05, -0.05, 0.03]), RULES)
    bands = price_bands(moves, RULES, SETTINGS)
    assert bands["one-price days"].sum() == 3
    assert bands["match a real limit"].sum() == 2
    edges = pl.concat(
        [moves.head(1).with_columns(close=pl.lit(price)) for price in (4.99, 5.0, 100.0)]
    )
    names = price_bands(edges, RULES, SETTINGS)["group"].to_list()
    assert names == ["Rs 0 to 5", "Rs 5 to 10", "Rs 100 or more"]


@pytest.mark.parametrize(("step_day", "inside"), [(10, False), (11, True), (40, True), (41, False)])
def test_adjustments_count_only_inside_the_return_window(step_day: int, inside: bool) -> None:
    days = list(range(1, 50))
    table = pl.DataFrame({"day": days}).with_columns(
        stock_id=pl.lit("A"),
        date=pl.date(2015, 1, 1) + pl.duration(days="day"),
        adj_factor_cumulative=pl.when(pl.col("day") < step_day).then(0.5).otherwise(1.0),
        adj_close=pl.when(pl.col("day") < step_day).then(100.0).otherwise(105.0),
    )
    when = table.filter(pl.col("day") == step_day)["date"][0]
    actions = pl.DataFrame({"stock_id": ["A"], "effective_date": [when], "type": ["split"]})
    jump = pl.DataFrame({"stock_id": ["A"], "day": [40], "has_problem": [False]})
    found = adjusted_inside(jump, table, actions, RULES, 0.10)
    assert found.height == int(inside)
    if inside:
        row = found.row(0, named=True)
        assert (row["kind"], row["jumps"]) == ("split", 1)
        assert row["largest one-day move"] == pytest.approx(0.05)
        unnamed = adjusted_inside(jump, table, actions.clear(), RULES, 0.10)
        assert unnamed["kind"].to_list() == ["no action in the data"]


def test_doubtful_locked_days_are_left_out() -> None:
    need = RULES.activity.upper_locked_days
    table = pl.DataFrame({"day": list(range(1, 41))}).with_columns(
        stock_id=pl.lit("A"),
        date=pl.date(2015, 1, 1) + pl.duration(days="day"),
        upper_locked=pl.col("day") > 40 - need,
        locked_low_confidence=pl.col("day") == 40,
    )
    jump = pl.DataFrame({"stock_id": ["A"], "day": [40], "heavy_by_locked_days": [True]})
    assert sure_locked_jumps(jump, table, RULES) == (1, 0)
    clear = table.with_columns(locked_low_confidence=pl.lit(False))
    assert sure_locked_jumps(jump, clear, RULES) == (1, 1)
