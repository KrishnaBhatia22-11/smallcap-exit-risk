"""The old rules live on only to count what changed. No real price is used."""

from dataclasses import fields, replace
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.checks.evidence import by_year
from exitrisk.checks.old_rules import (
    SavedRun,
    VersionComparison,
    compare_versions,
    fingerprint,
    old_lists,
    old_market,
    side_by_side,
)
from exitrisk.jumps.build import OpenResult, load_companies, open_part
from exitrisk.jumps.detect import jumps_in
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


def saved_runs(result: OpenResult, table: pl.DataFrame) -> list[SavedRun]:
    """What the first runs of the two old versions would have left behind."""
    periods = period_table(result.market.select("date", "day"), RULES)
    runs = []
    for number, (name, jumps) in enumerate(old_lists(table, periods, RULES).items()):
        test = pl.DataFrame({"period": ["test"], "year": [2022], "jumps": [9 - number]})
        test = test.with_columns(pl.col("year").cast(pl.Int32), stocks=pl.lit(6, pl.Int64))
        runs.append(SavedRun(name, pl.concat([by_year(jumps), test]), fingerprint(jumps)))
    return runs


def compared(
    result: OpenResult,
    table: pl.DataFrame,
    new: pl.DataFrame,
    saved: list[SavedRun] | None = None,
) -> VersionComparison:
    periods = period_table(result.market.select("date", "day"), RULES)
    test = pl.DataFrame({"year": [2022], "jumps": [7], "stocks": [6]}).with_columns(
        pl.col("year").cast(pl.Int32)
    )
    runs = saved_runs(result, table) if saved is None else saved
    return compare_versions(table, new, periods, test, runs, "now", RULES)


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
    assert found.names == ["1.0.0", "1.1.0-rc1", "now"]
    total = found.totals.row(2, named=True)
    assert total["period"] == "train and tune"
    assert total["now jumps"] == result.jumps.height
    assert total["now stocks"] == result.jumps["stock_id"].n_unique()
    assert [(change.earlier, change.later) for change in found.changes] == [
        ("1.0.0", "1.1.0-rc1"),
        ("1.1.0-rc1", "now"),
    ]
    for change in found.changes:
        assert change.stayed + change.left == total[f"{change.earlier} jumps"]
        assert change.stayed + change.joined == total[f"{change.later} jumps"]
    for name in found.names:
        assert found.years[f"{name} jumps"].sum() == total[f"{name} jumps"] > 0
    assert total["now: own rise under 50%"] == 0
    assert found.same_as_first_run == {"1.0.0": True, "1.1.0-rc1": True}
    assert found.test.rows() == [(2022, 9, 6, 8, 6, 7, 6)]


def test_the_two_old_lists_have_no_test_for_the_own_rise(result: OpenResult) -> None:
    # In this market the middle stock falls, so some jumps rise less than 50% themselves.
    fallen = result.table.with_columns(
        market_period_return=pl.lit(-0.2), excess_return=pl.col("stock_return") + 0.2
    )
    periods = period_table(result.market.select("date", "day"), RULES)
    low = pl.col("stock_return") < 0.5 - 1e-9
    before = old_lists(fallen, periods, RULES)["1.1.0-rc1"]
    assert before.filter(low).height > 0
    now = jumps_in(fallen, RULES, 0.5).join(fallen, on=["stock_id", "day"], how="semi")
    now = now.join(fallen.select("stock_id", "day", "stock_return"), on=["stock_id", "day"])
    assert now.filter(low).is_empty()
    found = compared(result, fallen, before.filter(~low))
    assert found.left_for_own_rise == before.filter(low).height == found.changes[1].left


def test_an_old_jump_could_even_have_a_falling_stock(result: OpenResult) -> None:
    fallen = result.table.with_columns(excess_return=pl.col("stock_return") + 0.9)
    periods = period_table(result.market.select("date", "day"), RULES)
    old = old_lists(fallen, periods, RULES)["1.1.0-rc1"]
    assert old.filter(pl.col("stock_return") < 0).height > 0


def test_left_counts_old_jumps_and_joined_counts_new_ones(result: OpenResult) -> None:
    whole = compared(result, result.table, result.jumps).changes[1]
    old = whole.stayed + whole.left
    none = compared(result, result.table, result.jumps.clear()).changes[1]
    assert (none.stayed, none.left, none.joined) == (0, old, 0)


def test_old_jumps_at_the_end_of_a_period_are_dropped_too(result: OpenResult) -> None:
    periods = period_table(result.market.select("date", "day"), RULES)
    generous = periods.with_columns(last_usable_day=pl.col("last_day"))
    lists = [old_lists(result.table, p, RULES) for p in (periods, generous)]
    for version in ("1.0.0", "1.1.0-rc1"):
        kept, all_of_them = (some[version] for some in lists)
        assert 0 < kept.height < all_of_them.height
        for name, last in periods.select("period", "last_usable_day").iter_rows():
            assert kept.filter(pl.col("period") == name)["day"].max() <= last


def test_the_share_of_days_with_a_lower_old_line_is_counted(result: OpenResult) -> None:
    high = result.table.with_columns(market_period_return=pl.lit(9.0))
    low = result.table.with_columns(market_period_return=pl.lit(-0.9))
    assert compared(result, high, result.jumps).old_lower == 1
    assert compared(result, low, result.jumps).old_lower == 0


def test_the_first_runs_are_compared_with_the_old_lists_and_not_the_new_one(
    result: OpenResult,
) -> None:
    found = compared(result, result.table, result.jumps.head(3))
    assert found.same_as_first_run == {"1.0.0": True, "1.1.0-rc1": True}


def test_the_first_two_versions_differ_on_made_up_data(result: OpenResult) -> None:
    found = compared(result, result.table, result.jumps)
    assert found.changes[0].left > 0
    assert found.old_market != pytest.approx(found.new_market)


@pytest.mark.parametrize("version", [0, 1])
def test_another_first_run_is_noticed(result: OpenResult, version: int) -> None:
    runs = saved_runs(result, result.table)
    good = runs[version]
    for wrong in (
        replace(good, counts=good.counts.with_columns(pl.col("jumps") + 1)),
        replace(good, mark="x"),
    ):
        changed = [wrong if run is good else run for run in runs]
        found = compared(result, result.table, result.jumps, changed)
        assert [name for name, same in found.same_as_first_run.items() if not same] == [good.name]


def test_every_old_version_needs_its_first_run(result: OpenResult) -> None:
    runs = saved_runs(result, result.table)
    with pytest.raises(ValueError, match="rc1"):
        compared(result, result.table, result.jumps, runs[:1])


def test_a_year_that_only_one_version_has_gets_a_zero_and_its_place() -> None:
    def counts(years: list[int]) -> pl.DataFrame:
        return pl.DataFrame({"year": years, "jumps": [5] * len(years), "stocks": [4] * len(years)})

    both = side_by_side({"a": counts([2013, 2014]), "b": counts([2012, 2014])}, ["year"])
    assert both.rows() == [(2012, 0, 0, 5, 4), (2013, 5, 4, 0, 0), (2014, 5, 4, 5, 4)]


def test_the_fingerprint_knows_the_list_and_not_only_its_size() -> None:
    days = [date(2015, 1, 5), date(2015, 1, 6)]
    jumps = pl.DataFrame({"stock_id": ["A", "B"], "date": days, "other": [1, 2]})
    mark = fingerprint(jumps)
    assert len(mark) == 64
    assert fingerprint(jumps.reverse()) == mark
    assert fingerprint(jumps.with_columns(other=pl.lit(9))) == mark
    assert fingerprint(jumps.with_columns(pl.col("date").reverse())) != mark
    assert fingerprint(jumps.with_columns(stock_id=pl.lit("A"))) != mark


def test_the_comparison_says_nothing_about_days_after_a_jump(result: OpenResult) -> None:
    # An earlier version told how many old jumps fell into the wait after a new jump.
    found = compared(result, result.table, result.jumps)
    assert {field.name for field in fields(found)} == {
        *("names", "totals", "years", "test", "changes", "left_for_own_rise", "days"),
        *("old_market", "new_market", "old_lower", "same_as_first_run"),
    }
    assert {field.name for field in fields(found.changes[0])} == {
        *("earlier", "later", "stayed", "left", "joined"),
    }


def test_the_old_rule_is_used_only_to_compare_versions() -> None:
    for path in Path("src/exitrisk").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name != "old_rules.py":
            for name in ("old_market(", "old_jumps(", "old_lists(", "without_own_test("):
                assert name not in text, path
