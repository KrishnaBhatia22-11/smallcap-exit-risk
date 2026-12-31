"""The old market rule lives on only to count what changed. No real price is used."""

from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.checks.evidence import by_year
from exitrisk.checks.old_rules import OldAgainstNew, compare_versions, old_jumps, old_market
from exitrisk.jumps.build import OpenResult, load_companies, open_part
from exitrisk.jumps.periods import period_table
from tests.helpers import RULES, weekdays
from tests.study_files import made_up_panel, write_dataset

UNTIL = date(2021, 12, 31)
FEW = RULES.model_copy(
    update={"market_return": RULES.market_return.model_copy(update={"min_stocks": 1})}
)


@pytest.fixture(scope="module")
def result(tmp_path_factory: pytest.TempPathFactory) -> OpenResult:
    folder = tmp_path_factory.mktemp("old")
    write_dataset(folder, made_up_panel(seed=11))
    return open_part(
        load_companies(folder / "panel", UNTIL, RULES),
        pl.read_parquet(folder / "events.parquet"),
        pl.read_parquet(folder / "calendar.parquet"),
        RULES,
    )


def compared(result: OpenResult, table: pl.DataFrame, new: pl.DataFrame) -> OldAgainstNew:
    periods = period_table(result.market.select("date", "day"), RULES)
    test = pl.DataFrame({"year": [2022], "jumps": [7], "stocks": [6]}).with_columns(
        pl.col("year").cast(pl.Int32)
    )
    counts = pl.concat(
        [
            by_year(old_jumps(table, periods, RULES)),
            test.select(
                pl.lit("test").alias("period"), "year", jumps=pl.lit(9, pl.Int64), stocks="stocks"
            ),
        ]
    )
    return compare_versions(table, new, periods, test, counts, RULES)


def paths(closes: dict[str, list[float]], small: bool = True) -> pl.DataFrame:
    length = len(next(iter(closes.values())))
    return pl.concat(
        [
            pl.DataFrame(
                {
                    "stock_id": [name] * length,
                    "date": weekdays(length),
                    "day": list(range(length)),
                    "adj_close": prices,
                    "traded": [True] * length,
                    "small": [small] * length,
                }
            )
            for name, prices in closes.items()
        ]
    )


def test_the_old_market_links_the_middle_return_of_each_day() -> None:
    # Each day one of three stocks rises 10% and the others fall 1%.
    closes = {name: [100.0] for name in "ABC"}
    for turn, name in enumerate("ABC"):
        for day in range(1, 32):
            closes[name].append(closes[name][-1] * (1.1 if day % 3 == turn else 0.99))
    found = old_market(paths(closes), FEW)["old_market"].to_list()
    assert found[:30] == [None] * 30
    assert found[30] == found[31] == pytest.approx(0.99**30 - 1)
    assert set(old_market(paths(closes), RULES)["old_market"]) == {None}  # Too few stocks.


def test_the_old_market_uses_the_list_of_the_day_before_and_two_trades() -> None:
    table = paths({"A": [100 * 1.01**day for day in range(31)], "B": [100.0] * 30 + [900.0]})
    b, last = pl.col("stock_id") == "B", pl.col("day") >= 29
    only_a = table.with_columns(small=~b)
    late = table.with_columns(small=~b | (pl.col("day") == 30))
    silent = table.with_columns(traded=~(b & last) | (pl.col("day") == 30), small=~b | last)
    for changed in (only_a, late, silent):
        assert old_market(changed, FEW)["old_market"][-1] == pytest.approx(1.01**30 - 1)


def test_every_jump_is_either_kept_left_or_joined(result: OpenResult) -> None:
    found = compared(result, result.table, result.jumps)
    total = found.totals.row(2, named=True)
    assert total["period"] == "train and tune"
    assert total["new jumps"] == result.jumps.height
    assert total["new stocks"] == result.jumps["stock_id"].n_unique()
    assert found.stayed + found.left == total["old jumps"]
    assert found.stayed + found.joined == total["new jumps"]
    assert 0 <= found.left_below <= found.left
    for name in ("old jumps", "new jumps"):
        assert found.years[name].sum() == total[name]
    for name, value in (("stayed", found.stayed), ("left", found.left), ("joined", found.joined)):
        assert found.years[name].sum() == value
    low = result.jumps.filter(pl.col("stock_return") < 0.5 - 1e-9).height
    assert total["new: own rise under 50%"] == low
    assert found.same_as_first_run
    assert found.test.row(0) == (2022, 9, 6, 7, 6)


def test_old_jumps_at_the_end_of_a_period_are_dropped_too(result: OpenResult) -> None:
    periods = period_table(result.market.select("date", "day"), RULES)
    generous = periods.with_columns(last_usable_day=pl.col("last_day"))
    kept, all_of_them = (old_jumps(result.table, p, RULES) for p in (periods, generous))
    assert 0 < kept.height < all_of_them.height
    for name, last in periods.select("period", "last_usable_day").iter_rows():
        assert kept.filter(pl.col("period") == name)["day"].max() <= last


def test_the_share_of_days_with_a_lower_old_line_is_counted(result: OpenResult) -> None:
    high = result.table.with_columns(market_period_return=pl.lit(9.0))
    low = result.table.with_columns(market_period_return=pl.lit(-0.9))
    assert compared(result, high, result.jumps).old_lower == 1
    assert compared(result, low, result.jumps).old_lower == 0


def test_the_first_run_is_compared_with_the_old_list_and_not_the_new_one(
    result: OpenResult,
) -> None:
    assert compared(result, result.table, result.jumps.head(3)).same_as_first_run


def test_the_two_versions_differ_on_made_up_data(result: OpenResult) -> None:
    found = compared(result, result.table, result.jumps)
    assert found.left > 0
    assert found.old_market != pytest.approx(found.new_market)


def test_an_old_jump_that_left_is_explained_by_its_own_day(result: OpenResult) -> None:
    # A new list without one stock: its old jumps left, although they still beat the market.
    periods = period_table(result.market.select("date", "day"), RULES)
    old = old_jumps(result.table, periods, RULES)
    high = result.table.with_columns(excess_return=pl.lit(0.9))
    low = result.table.with_columns(excess_return=pl.lit(0.1))
    none = result.jumps.clear()
    assert compared(result, high, none).left_below == 0
    found = compared(result, low, none)
    assert found.left_below == found.left == old.height


def test_another_first_run_is_noticed(result: OpenResult) -> None:
    periods = period_table(result.market.select("date", "day"), RULES)
    test = pl.DataFrame({"year": [2022], "jumps": [7], "stocks": [6]})
    counts = by_year(old_jumps(result.table, periods, RULES))
    wrong = counts.with_columns(pl.col("jumps") + 1)
    test = test.with_columns(pl.col("year").cast(pl.Int32))
    found = compare_versions(result.table, result.jumps, periods, test, wrong, RULES)
    assert not found.same_as_first_run


def test_the_old_rule_is_used_only_to_compare_versions() -> None:
    allowed = {"old_rules.py"}
    for path in Path("src/exitrisk").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name not in allowed:
            assert "old_market(" not in text, path
            assert "old_jumps(" not in text, path
