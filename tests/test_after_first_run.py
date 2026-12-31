"""Checks that were added after the first real run."""

from pathlib import Path

import polars as pl
import pytest

from exitrisk.checks.after_first_run import adjusted_inside, price_bands, sure_locked_jumps
from exitrisk.checks.limits import daily_moves
from exitrisk.ingest.download import load_data_config
from tests.helpers import RULES
from tests.test_jump_checks import limit_days

SETTINGS = load_data_config(Path("config/data.yaml")).jumps


def test_price_bands_put_every_day_in_one_band() -> None:
    moves = daily_moves(limit_days([0.05, -0.05, 0.03]), RULES)
    bands = price_bands(moves, RULES, SETTINGS)
    assert bands["one-price days"].sum() == 3
    assert bands["match a real limit"].sum() == 2
    edges = pl.concat(
        [moves.head(1).with_columns(close=pl.lit(price)) for price in (4.99, 5.0, 10.0, 20.0)]
    )
    names = price_bands(edges, RULES, SETTINGS)["group"].to_list()
    assert names == ["Rs 0 to 5", "Rs 5 to 10", "Rs 10 to 20", "Rs 20 or more"]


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


def test_an_adjustment_right_after_a_no_trade_day_is_seen_and_a_jump_counts_once() -> None:
    table = pl.DataFrame({"day": list(range(1, 41))}).with_columns(
        stock_id=pl.lit("A"),
        date=pl.date(2015, 1, 1) + pl.duration(days="day"),
        adj_close=pl.lit(100.0),
        # Two splits, on days 20 and 30. The stock did not trade on day 19.
        adj_factor_cumulative=pl.when(pl.col("day") == 19)
        .then(None)
        .when(pl.col("day") < 19)
        .then(0.25)
        .when(pl.col("day") < 30)
        .then(0.5)
        .otherwise(1.0),
    )
    jump = pl.DataFrame({"stock_id": ["A"], "day": [40], "has_problem": [True]})
    none = pl.DataFrame(
        schema={"stock_id": pl.String, "effective_date": pl.Date, "type": pl.String}
    )
    row = adjusted_inside(jump, table, none, RULES, 0.10).row(0, named=True)
    assert (row["jumps"], row["already marked as a problem"]) == (1, 1)
    late = adjusted_inside(jump, table.filter(pl.col("day") < 30), none, RULES, 0.10)
    assert late["jumps"].to_list() == [1]


def test_doubtful_locked_days_are_left_out() -> None:
    need = RULES.activity.upper_locked_days
    table = pl.DataFrame({"day": list(range(1, 41))}).with_columns(
        stock_id=pl.lit("A"),
        date=pl.date(2015, 1, 1) + pl.duration(days="day"),
        upper_locked=pl.col("day") > 40 - need,
        locked_low_confidence=pl.col("day") == 40,
    )
    jump = pl.DataFrame({"stock_id": ["A"], "day": [40], "heavy_by_locked_days": [True]})
    quiet = jump.with_columns(turnover_multiple=pl.lit(2.9))
    assert sure_locked_jumps(quiet, table, RULES) == (1, 0, 1)
    clear = table.with_columns(locked_low_confidence=pl.lit(False))
    assert sure_locked_jumps(quiet, clear, RULES) == (1, 1, 0)
    # With enough turnover it is heavy anyway, and with unknown turnover it is not.
    busy = jump.with_columns(turnover_multiple=pl.lit(3.0))
    assert sure_locked_jumps(busy, table, RULES) == (1, 0, 0)
    unknown = jump.with_columns(turnover_multiple=pl.lit(None, dtype=pl.Float64))
    assert sure_locked_jumps(unknown, table, RULES) == (1, 0, 1)
