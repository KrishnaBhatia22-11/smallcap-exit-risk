import ast
import json
import random
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from exitrisk.checks import charts, future, provenance
from exitrisk.checks.agreement import compare
from exitrisk.checks.evidence import (
    by_month,
    by_result_group,
    by_year,
    market_by_year,
    market_extremes,
    match_quality,
    matches_in_group,
    spread,
    usable_days,
)
from exitrisk.checks.false_jumps import add_doubts, group_counts, groups, reasons
from exitrisk.checks.future import FACTS, cut_after, differences, future_test, sample_days
from exitrisk.checks.limits import (
    all_groups,
    beyond_the_limit,
    bunching,
    daily_moves,
    match_rates,
    verdict,
)
from exitrisk.checks.provenance import UncommittedCodeError, committed_version, first_run
from exitrisk.checks.second_method import History, Recount, market_by_day, recount, stock_jumps
from exitrisk.config import DEFINITIONS_PATH, Definitions
from exitrisk.ingest.download import load_data_config
from exitrisk.jumps.build import NEEDED, OpenResult, load_companies, open_part
from exitrisk.jumps.periods import period_table
from tests.helpers import RULES, weekdays
from tests.study_files import made_up_panel, write_dataset

SETTINGS = load_data_config(Path("config/data.yaml")).jumps
UNTIL = date(2021, 12, 31)
SECOND_RULE = {**RULES.jump.model_dump(), "tolerance": RULES.numeric.comparison_tolerance}


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("checks")
    write_dataset(folder, made_up_panel(seed=11))
    return folder


@pytest.fixture(scope="module")
def result(data: Path) -> OpenResult:
    return open_part(
        load_companies(data / "panel", UNTIL, RULES),
        pl.read_parquet(data / "events.parquet"),
        pl.read_parquet(data / "calendar.parquet"),
        RULES,
    )


@pytest.fixture(scope="module")
def second(data: Path) -> Recount:
    return recount(list((data / "panel").glob("*.parquet")), DEFINITIONS_PATH, UNTIL)


# --- The second method ---


def test_the_second_method_imports_nothing_from_the_project() -> None:
    tree = ast.parse(Path("src/exitrisk/checks/second_method.py").read_text(encoding="utf-8"))
    names = [
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    ]
    names += [node.module or "." for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    assert not [name for name in names if name.startswith((".", "exitrisk", "polars"))]


def test_both_methods_find_the_same_jumps(result: OpenResult, second: Recount) -> None:
    found = compare(result.every_jump, result.market, second)
    assert found.ours == found.theirs > 20
    assert found.agrees(1e-9)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_both_methods_agree_when_prices_jump_wildly(tmp_path: Path, seed: int) -> None:
    source = random.Random(seed)
    panel = made_up_panel(seed=seed, wild=8)
    noise = pl.Series([source.choice([1.0, 1.0, 1.4, 0.8]) for _ in range(panel.height)])
    top = pl.Series([source.random() < 0.3 for _ in range(panel.height)])
    wild = pl.col("stock_id").str.starts_with("RISER")
    panel = panel.with_columns(
        adj_close=pl.when(wild).then(pl.col("adj_close") * noise).otherwise("adj_close"),
        in_top_list=pl.when(top & wild).then(None).otherwise("in_top_list"),
    )
    write_dataset(tmp_path, panel)
    ours = open_part(
        load_companies(tmp_path / "panel", UNTIL, RULES),
        pl.read_parquet(tmp_path / "events.parquet"),
        pl.read_parquet(tmp_path / "calendar.parquet"),
        RULES,
    )
    theirs = recount(list((tmp_path / "panel").glob("*.parquet")), DEFINITIONS_PATH, UNTIL)
    found = compare(ours.every_jump, ours.market, theirs)
    assert found.ours > 20
    assert found.agrees(1e-9), found


def test_the_second_method_never_reads_past_its_last_day(data: Path) -> None:
    until = date(2020, 6, 30)
    found = recount(list((data / "panel").glob("*.parquet")), DEFINITIONS_PATH, until)
    assert max(found.dates.values()) == until


@pytest.mark.parametrize("until", [date(2022, 1, 1), date(2022, 1, 3), date(2023, 1, 2)])
def test_the_second_method_refuses_the_test_period(data: Path, until: date) -> None:
    with pytest.raises(ValueError, match="sealed"):
        recount(list((data / "panel").glob("*.parquet")), DEFINITIONS_PATH, until)


@pytest.mark.parametrize(
    ("end", "typical", "expected"),
    [(150.0, 0.0, True), (149.0, -0.3, False), (190.0, 0.45, False), (150.0, None, False)],
)
def test_the_second_method_needs_both_returns(
    end: float, typical: float | None, expected: bool
) -> None:
    stock = History(first=0, traded=[True] * 31, adjusted=[100.0] * 30 + [end])
    market = {30: typical}
    assert bool(stock_jumps(stock, [True] * 31, market, SECOND_RULE)) is expected


@pytest.mark.parametrize(
    ("own", "typical", "second"),
    [(1.6, 0.0, False), (1.4, -0.3, True), (1.6, 0.3, True), (1.4, None, False)],
)
def test_the_second_method_ends_a_rise_if_either_return_falls(
    own: float, typical: float | None, second: bool
) -> None:
    # Up 60% on every day from day 30 to day 100. Only on day 40 the two returns are other ones.
    length, adjusted = 101, [100.0]
    for day in range(1, length):
        adjusted.append(100.0 if day < 30 else adjusted[day - 30] * (own if day == 40 else 1.6))
    market: dict[int, float | None] = {day: 0.0 for day in range(30, length)}
    market[40] = typical
    stock = History(first=0, traded=[True] * length, adjusted=adjusted)
    days = [day for day, _ in stock_jumps(stock, [True] * length, market, SECOND_RULE)]
    assert days == ([30, 91] if second else [30])


def test_the_future_test_looks_at_both_marks() -> None:
    assert {"late", "sure_locked_days"} <= set(FACTS)


def test_the_second_method_takes_the_middle_of_30_day_returns() -> None:
    names = [f"S{n}" for n in range(5)]
    ends = {"S0": 90.0, "S1": 105.0, "S2": 300.0, "S3": 107.0, "S4": 500.0}
    stocks = {
        name: History(
            first=7,
            traded=[True] * 30 + [name != "S4"],  # S4 does not trade on the last day.
            adjusted=[100.0, *[50.0] * 29, ends[name]],
        )
        for name in names
    }
    small = {name: [name != "S3", *[True] * 30] for name in names}  # S3 was not small on day t-30.
    market, used = market_by_day(stocks, small, list(range(7, 38)), 30, 3)
    assert market[37] == pytest.approx(0.05)
    assert used[37] == 3
    assert market[36] is None
    assert market_by_day(stocks, small, list(range(7, 38)), 30, 4)[0][37] is None


def test_the_comparison_sees_every_kind_of_difference(result: OpenResult, second: Recount) -> None:
    jumps, market = result.every_jump, result.market
    assert compare(jumps[1:], market, second).only_theirs
    assert compare(jumps.with_columns(stock_id=pl.lit("NOBODY")), market, second).only_ours
    moved = jumps.with_columns(pl.col("date").dt.offset_by("1d"))
    assert compare(moved, market, second).wrong_dates == jumps.height
    wrong = [
        (jumps.with_columns(pl.col("excess_return") + 1e-6), market),
        (jumps, market.with_columns(pl.col("market_period_return") + 1e-6)),
        (jumps, market.with_columns(pl.col("market_stocks") + 1)),
        (jumps, market.with_columns(market_period_return=pl.lit(None, dtype=pl.Float64))),
        (moved, market),
        (jumps[1:], market),
    ]
    for some_jumps, some_market in wrong:
        assert not compare(some_jumps, some_market, second).agrees(1e-9)


# --- The future test ---


def test_the_future_test_passes_for_the_real_rules(data: Path, result: OpenResult) -> None:
    events = pl.read_parquet(data / "events.parquet")
    found = future_test(result.table.select(NEEDED), events, result, RULES, 6, 1)
    assert (found.jump_days, found.ordinary_days) == (6, 6)
    assert found.cuts <= 12
    assert found.changed == []
    assert found.largest_gap <= 1e-9


@pytest.mark.parametrize(
    "column",
    ["excess_return", "stock_return", "turnover_multiple", "upper_locked_days", "sure_locked_days"],
)
def test_the_future_test_catches_a_rule_that_looks_ahead(
    data: Path, monkeypatch: pytest.MonkeyPatch, column: str
) -> None:
    from exitrisk.jumps import build

    honest = build.measure

    def cheat(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
        tomorrow = pl.col("adj_close").shift(-1).over("stock_id").is_not_null().cast(pl.Int64)
        return honest(panel, rules).with_columns(pl.col(column) + tomorrow)

    monkeypatch.setattr(build, "measure", cheat)
    monkeypatch.setattr(future, "measure", cheat)
    events = pl.read_parquet(data / "events.parquet")
    calendar = pl.read_parquet(data / "calendar.parquet")
    wrong = open_part(load_companies(data / "panel", UNTIL, RULES), events, calendar, RULES)
    assert future_test(wrong.table.select(NEEDED), events, wrong, RULES, 5, 1).changed


def test_cutting_also_removes_added_rows_that_only_later_trades_explain() -> None:
    rows = pl.DataFrame(
        {
            "stock_id": ["A"] * 5 + ["B"] * 5,
            "day": list(range(5)) * 2,
            "traded": [True, True, False, False, True, True, False, True, True, True],
        }
    )
    left = cut_after(rows, 3)
    assert left.filter(pl.col("stock_id") == "A")["day"].to_list() == [0, 1]
    assert left.filter(pl.col("stock_id") == "B")["day"].to_list() == [0, 1, 2, 3]


def test_sampled_days_are_fixed_by_the_seed_and_ordinary_days_are_not_jumps(
    result: OpenResult,
) -> None:
    picked = sample_days(result, 10, 1)
    assert picked.equals(sample_days(result, 10, 1))
    assert not picked.equals(sample_days(result, 10, 2))
    keys = ["stock_id", "day"]
    ordinary = picked.filter(~pl.col("is_jump"))
    assert ordinary.join(result.every_jump, on=keys, how="semi").is_empty()
    assert picked.filter("is_jump").join(result.jumps, on=keys, how="anti").is_empty()


@pytest.mark.parametrize(
    ("column", "value"),
    [("small", False), ("excess_return", 0.7), ("excess_return", None), ("matched_with", "X")],
)
def test_any_changed_answer_is_seen(column: str, value: object) -> None:
    row = {
        "stock_id": ["A"],
        "day": [5],
        "small": [True],
        "excess_return": [0.6],
        "matched_with": ["B C"],
    }
    before = pl.DataFrame(row)
    assert differences(before, before, 1e-9) == ([], 0.0)
    after = pl.DataFrame({**row, column: [value]}, schema=before.schema)
    assert differences(after, before, 1e-9)[0] == [("A", 5)]


# --- Price limits ---


def limit_days(moves: list[float], one_price: bool = True) -> pl.DataFrame:
    """One stock with a previous close of 1000 on every day."""
    days = weekdays(len(moves))
    closes = [1000.0 * (1 + move) for move in moves]
    return pl.DataFrame(
        {
            "stock_id": ["A"] * len(moves),
            "symbol": ["SA"] * len(moves),
            "date": days,
            "day": list(range(len(moves))),
            "traded": [True] * len(moves),
            "limit_known": [True] * len(moves),
            "series": ["EQ"] * len(moves),
            "in_top_list": [False] * len(moves),
            "price_break": [False] * len(moves),
            "last_traded_date": [None, *days[:-1]],
            "prev_close": [1000.0] * len(moves),
            "high": closes,
            "low": [close if one_price else close - 1 for close in closes],
            "close": closes,
        },
        schema_overrides={"last_traded_date": pl.Date},
    )


def test_real_and_fake_matches_are_counted_apart() -> None:
    moves = daily_moves(limit_days([0.05, -0.05, 0.20, 0.07, 0.011, 0.0]), RULES)
    row = match_rates(moves, RULES, SETTINGS.fake_levels, "every").row(0, named=True)
    assert row["one-price days"] == 5  # A day without a move is not counted.
    assert (row["match a real limit"], row["match a fake limit"]) == (3, 1)
    assert row["luck"] == pytest.approx(1 / 3)
    assert row["match both"] == 0
    # At Rs 1 one step of Rs 0.05 is 5%, and it also lies near 3% and 7%.
    penny = limit_days([0.05]).with_columns(
        pl.lit(1.0).alias("prev_close"), *(pl.lit(1.05).alias(n) for n in ("high", "low", "close"))
    )
    row = match_rates(daily_moves(penny, RULES), RULES, SETTINGS.fake_levels, "every").row(
        0, named=True
    )
    assert (row["match a real limit"], row["match a fake limit"], row["match both"]) == (1, 1, 1)
    wide = daily_moves(limit_days([0.05, 0.07], one_price=False), RULES)
    assert match_rates(wide, RULES, SETTINGS.fake_levels, "every").is_empty()


def test_days_with_an_unknown_limit_or_no_trade_are_not_tested() -> None:
    table = limit_days([0.05, 0.05, 0.05, 0.05]).with_columns(
        limit_known=pl.Series([True, False, True, True]),
        traded=pl.Series([True, True, False, True]),
        prev_close=pl.Series([1000.0, 1000.0, 1000.0, None]),
    )
    assert daily_moves(table, RULES)["day"].to_list() == [0]


def test_bunching_compares_a_level_with_the_moves_beside_it() -> None:
    smooth = [n / 10_000 for n in range(300, 701)]  # From 3% to 7% in even steps.
    flat = bunching(daily_moves(limit_days(smooth), RULES), [0.05], SETTINGS)
    assert flat["times as many"][0] == pytest.approx(1, abs=0.1)
    assert flat["times as many"][1] is None
    peak = bunching(daily_moves(limit_days(smooth + [0.05] * 84), RULES), [0.05], SETTINGS)
    assert peak["times as many"][0] == pytest.approx(5, abs=0.4)


@pytest.mark.parametrize(
    ("all_luck", "group_luck", "matches", "word"),
    [
        (0.05, 0.10, 500, "strong"),
        (0.05, 0.11, 500, "usable with care"),
        (0.05, 0.90, 99, "strong"),
        (0.33, 0.33, 500, "usable with care"),
        (0.34, 0.34, 500, "weak"),
    ],
)
def test_the_verdict_follows_the_limits_set_in_advance(
    all_luck: float, group_luck: float, matches: int, word: str
) -> None:
    rates = pl.DataFrame(
        {
            "group": ["all days", "under Rs 10"],
            "match a real limit": [10_000, matches],
            "luck": [all_luck, group_luck],
        }
    )
    assert verdict(rates, SETTINGS).word == word


def test_groups_split_by_price_series_and_year() -> None:
    cheap = limit_days([0.05, 0.05]).with_columns(
        pl.lit(9.0).alias("prev_close"), *(pl.lit(9.45).alias(n) for n in ("high", "low", "close"))
    )
    table = pl.concat([limit_days([0.05]), cheap.with_columns(series=pl.lit("BE"))])
    rates = all_groups(daily_moves(table, RULES), RULES, SETTINGS)
    assert rates["group"].to_list() == [
        "all days",
        "Rs 10 or more",
        "under Rs 10",
        "BE",
        "EQ",
        "2024",
    ]
    assert rates["one-price days"].to_list() == [3, 1, 2, 2, 1, 3]


def test_moves_beyond_20_percent_get_the_first_cause_that_fits() -> None:
    table = limit_days([0.5, 0.205, 0.206, -0.3, 0.4, 0.5, 0.6]).with_columns(
        in_top_list=pl.Series([True, False, False, False, True, False, False]),
        price_break=pl.Series([True, False, False, False, True, True, False]),
    )
    days = table.select("date", "day")
    # A long silence before the last day.
    table = table.with_columns(
        day=pl.Series([0, 1, 2, 3, 4, 5, 40]),
    )
    calendar = days.vstack(pl.DataFrame({"date": [date(2030, 1, 1)], "day": [40]}))
    actions = pl.DataFrame({"stock_id": ["A"], "effective_date": [days["date"][3]]})
    found = beyond_the_limit(daily_moves(table, RULES), actions, calendar, RULES, SETTINGS)
    assert found["day"].to_list() == [0, 2, 3, 4, 5, 40]
    assert [cause.split(",")[0] for cause in found["cause"]] == [
        "first trade in the data",
        "not explained",
        "a corporate action took effect that day",
        "price break without an action in the data",
        "price break without an action in the data",
        "first trade after more than 10 days of silence",
    ]


# --- False jumps ---


def doubt_table(prices: list[float], **columns: object) -> pl.DataFrame:
    """One stock with these adjusted closes."""
    traded = columns.pop("traded", [True] * len(prices))
    rows: dict[str, object] = {
        "stock_id": ["A"] * len(prices),
        "date": weekdays(len(prices)),
        "day": list(range(len(prices))),
        "traded": traded,
        "limit_known": [True] * len(prices),
        "adj_close": prices,
        "close": prices,
        "prev_close": [prices[0], *prices[:-1]],
        "last_raw_close": prices,
    }
    return pl.DataFrame({**rows, **columns})


def doubts(prices: list[float], raw: float = 50.0, **columns: object) -> dict[str, Any]:
    """The doubt marks of a jump on the last day."""
    jump = pl.DataFrame(
        {
            "stock_id": ["A"],
            "day": [len(prices) - 1],
            "stock_return": [prices[-1] / prices[-31] - 1],
            "last_raw_close": [raw],
            "has_problem": [False],
            "late": [False],
        }
    )
    return add_doubts(jump, doubt_table(prices, **columns), RULES, SETTINGS).row(0, named=True)


def test_one_day_share_is_the_largest_day_of_the_window() -> None:
    steady = [100 * 1.02**n for n in range(31)]
    assert doubts(steady)["one_day_share"] == pytest.approx(1 / 30)
    assert doubts(steady)["one_day"] is False
    one = [100.0] * 30 + [170.0]
    assert doubts(one)["one_day_share"] == pytest.approx(1)
    assert doubts(one)["one_day"] is True
    # A huge day before the window does not count.
    before = [10.0, *[100.0 * 1.02**n for n in range(31)]]
    assert doubts(before)["one_day_share"] == pytest.approx(1 / 30)
    falling = doubts([100.0 - n for n in range(31)])
    assert falling["one_day_share"] is None
    assert falling["one_day"] is False


@pytest.mark.parametrize(("missing", "expected"), [(9, False), (10, True)])
def test_quiet_days_are_counted_inside_the_window(missing: int, expected: bool) -> None:
    traded = [False] + [True] * 30  # Day t-30 itself is outside the window.
    traded[1 : missing + 1] = [False] * missing
    found = doubts([100.0] * 30 + [170.0], traded=traded)
    assert found["no_trade_days"] == missing
    assert found["quiet"] is expected


@pytest.mark.parametrize(("length", "expected"), [(90, True), (150, True), (151, False)])
def test_early_means_sixty_days_after_the_first_possible_day(length: int, expected: bool) -> None:
    found = doubts([100.0] * (length - 1) + [170.0])
    assert found["days_after_first_possible"] == length - 90
    assert found["early"] is expected


def test_low_price_and_moves_beyond_the_limit() -> None:
    steady = [100 * 1.02**n for n in range(31)]
    assert doubts(steady, raw=9.99)["low_price"] is True
    assert doubts(steady, raw=10.0)["low_price"] is False
    assert doubts(steady)["beyond_limit"] is False
    wild = [100.0] * 20 + [170.0] * 11
    assert doubts(wild)["beyond_limit"] is True
    assert doubts(wild, limit_known=[False] * 31)["beyond_limit"] is False


@pytest.mark.parametrize(
    ("day", "ratio", "expected"),
    [(5, 2.0, True), (30, 0.5, True), (1, 2.0, True), (0, 2.0, False), (5, 1.009, False)],
)
def test_another_previous_close_is_seen_inside_the_window(
    day: int, ratio: float, expected: bool
) -> None:
    prices = [100 * 1.02**n for n in range(31)]
    before = [prices[0], *prices[:-1]]
    before[day] *= ratio
    assert doubts(prices, prev_close=before)["other_close"] is expected
    quiet = [n != day for n in range(31)]
    assert doubts(prices, prev_close=before, traded=quiet)["other_close"] is False


def test_groups_count_jumps_stocks_and_clean_ones() -> None:
    marks = list(groups(SETTINGS))
    assert {"has_problem", "is_flagged", "other_close", "one_day", "quiet"} <= set(marks)
    rows = pl.DataFrame(
        {"stock_id": ["A", "A", "B"], **{name: [False, False, False] for name in marks}}
    ).with_columns(quiet=pl.Series([True, True, False]), early=pl.Series([True, False, False]))
    counts = {row[0]: row[1:] for row in group_counts(rows, SETTINGS).iter_rows()}
    assert counts["10 or more days without a trade in the 30 days"] == (2, 1, pytest.approx(2 / 3))
    assert counts["in none of these groups"][:2] == (1, 1)
    assert "without a trade" in reasons(rows.row(0, named=True), SETTINGS)
    assert reasons(rows.row(2, named=True), SETTINGS) == "none found by the checks"


# --- Evidence ---


def jump_list() -> pl.DataFrame:
    dates = [date(2013, 1, 2)] * 3 + [date(2013, 2, 1)] * 2 + [date(2014, 7, 1), date(2020, 5, 4)]
    return pl.DataFrame(
        {
            "stock_id": ["A", "B", "C", "A", "D", "A", "E"],
            "symbol": ["SA", "SB", "SC", "SA", "SD", "SA", "SE"],
            "date": dates,
            "period": ["train"] * 6 + ["tune"],
            "has_problem": [False, True, False, False, False, False, True],
        }
    )


def test_spread_counts_months_stocks_and_what_is_left() -> None:
    settings = SETTINGS.model_copy(update={"busiest_months": 2, "frequent_stocks": 1})
    found = spread(jump_list(), RULES, settings)
    assert (found.jumps, found.stocks, found.months_with_jumps) == (7, 5, 4)
    assert found.busiest == [("2013-01", 3), ("2013-02", 2)]
    assert found.busiest_share == pytest.approx(5 / 7)
    assert found.frequent == [("SA", 3)]
    assert found.frequent_share == pytest.approx(3 / 7)
    assert (found.after_problems, found.after_problems_stocks) == (5, 3)
    assert (found.since_trapped_start, found.since_trapped_start_clean) == (2, 1)
    assert by_year(jump_list())["jumps"].to_list() == [5, 1, 1]
    assert by_year(jump_list())["stocks"].to_list() == [4, 1, 1]
    assert by_month(jump_list())["jumps"].sum() == 7


def test_match_quality_counts_each_jump_once(result: OpenResult) -> None:
    found = match_quality(result.jumps, result.every_jump, result.matches, result.table, RULES)
    assert found.counts["jumps"].sum() == result.jumps.height
    number = result.matches.group_by("stock_id", "day").len()
    for row in found.counts.iter_rows(named=True):
        size = {"0": [], "1 to 4": [1, 2, 3, 4], "5": [5]}[row["matches"]]
        if size:
            assert row["jumps"] == number.filter(pl.col("len").is_in(size)).height
    assert found.without["jumps"].sum() == result.jumps.height - number.height
    for row in found.ratios.iter_rows(named=True):
        assert 0.5 - 1e-9 <= row["10%"] <= row["middle"] <= row["90%"] <= 2 + 1e-9
    assert found.candidates_per_jump > 5


def test_market_tables_average_and_sort() -> None:
    market = pl.DataFrame(
        {
            "date": weekdays(6),
            "day": [0, 1, 2, 3, 4, 5],
            "market_period_return": [None, 0.10, -0.10, 0.20, 0.19, -0.05],
            "market_stocks": [0, 30, 50, 40, 40, 40],
        }
    )
    year = market_by_year(market).row(0, named=True)
    assert (year["trading days"], year["unknown days"]) == (6, 1)
    assert (year["fewest stocks"], year["most stocks"]) == (0, 50)
    assert year["average 30-day return"] == pytest.approx(0.34 / 5)
    up, down = market_extremes(market, 2, 1)
    assert up["market_period_return"].to_list() == [0.20, 0.19]
    assert down["market_period_return"].to_list() == [-0.10, -0.05]
    # Two days beside each other show nearly the same 30 days, so only one of them is listed.
    up, down = market_extremes(market, 2, 2)
    assert up["market_period_return"].to_list() == [0.20, 0.10]
    assert down["market_period_return"].to_list() == [-0.10, -0.05]


def test_result_groups_and_their_matches_are_counted() -> None:
    jumps = pl.DataFrame(
        {
            "stock_id": ["A", "B", "C", "D"],
            "day": [5, 5, 6, 7],
            "result_group": ["main", "main", "cheap", "earlier"],
            "has_problem": [True, False, False, False],
        }
    )
    counts = {row[0]: row[1:] for row in by_result_group(jumps).iter_rows()}
    assert counts == {"main": (2, 2, 1), "cheap": (1, 1, 1), "earlier": (1, 1, 1)}
    matches = pl.DataFrame(
        {"stock_id": ["A", "A", "B", "C"], "day": [5, 5, 5, 6], "match_id": ["X", "Y", "Y", "X"]}
    )
    table = pl.DataFrame(
        {"stock_id": ["X", "Y", "X"], "day": [5, 5, 6], "last_raw_close": [10.0, 9.99, 1.0]}
    )
    assert matches_in_group(jumps, matches, table, RULES) == (2, 1, 3, 1)


def test_usable_days_leave_out_the_warm_up_and_the_dropped_days() -> None:
    dates = [day for day in weekdays(700, date(2018, 6, 1)) if day < date(2021, 1, 1)]
    calendar = pl.DataFrame({"date": dates, "day": list(range(len(dates)))})
    found = dict(usable_days(calendar, period_table(calendar, RULES), RULES).iter_rows())
    in_year = {year: sum(day.year == year for day in dates) for year in (2018, 2019, 2020)}
    assert found[2018] == in_year[2018] - 89
    assert found[2019] == in_year[2019] - 95
    assert found[2020] == in_year[2020] - 95


# --- Charts and the owner's list ---


def test_charts_use_train_jumps_spread_over_the_years() -> None:
    days = [date(year, 6, day) for year in (2013, 2014, 2015) for day in (3, 4, 5, 6)]
    jumps = pl.DataFrame(
        {
            "stock_id": [f"S{n:02}" for n in range(13)],
            "date": [*days, date(2020, 6, 1)],
            "day": list(range(13)),
            "period": ["train"] * 12 + ["tune"],
        }
    )
    picked = charts.pick_jumps(jumps, 5, 1)
    assert picked.equals(charts.pick_jumps(jumps, 5, 1))
    assert set(picked["period"]) == {"train"}
    assert sorted(picked["date"].dt.year().to_list()) == [2013, 2013, 2014, 2014, 2015]
    assert charts.pick_jumps(jumps, 50, 1).height == 12


def test_a_chart_ends_on_the_jump_day_and_starts_at_100(result: OpenResult) -> None:
    jump = result.jumps.row(0, named=True)
    rows = charts.chart_rows(result.table, jump["stock_id"], jump["day"], RULES)
    assert rows["days_before"].to_list() == list(range(-30, 1))
    assert rows["date"][-1] == jump["date"]
    assert rows["price"][0] == pytest.approx(100, abs=1e-9)
    assert rows["market"][0] == pytest.approx(100, abs=1e-9)
    assert rows["price"][-1] == pytest.approx(100 * (1 + jump["stock_return"]))
    assert rows["market"][-1] == pytest.approx(100 * (1 + jump["market_period_return"]))
    assert rows["price"][-1] / 100 - 1 == pytest.approx(jump["stock_return"])
    assert rows["market"][-1] / 100 - 1 == pytest.approx(jump["market_period_return"])


def test_a_split_does_not_look_like_more_trading(result: OpenResult) -> None:
    jump = result.jumps.row(0, named=True)
    split = jump["day"] - 10
    old = pl.col("day") < split
    table = result.table.with_columns(
        adj_factor_cumulative=pl.when(old).then(0.5).otherwise(1.0),
        volume=pl.when(old).then(100).otherwise(200),
    )
    rows = charts.chart_rows(table, jump["stock_id"], jump["day"], RULES)
    assert rows["volume"].to_list() == [200.0] * 31


def test_a_chart_needs_every_day_before_the_jump(result: OpenResult) -> None:
    with pytest.raises(ValueError, match="every day"):
        charts.chart_rows(result.table, "RISER00", 10, RULES)


def test_the_market_line_of_a_chart_follows_the_stocks_that_were_small_at_the_start() -> None:
    rows = [("A", 0, 100.0, True, True), ("A", 1, 110.0, True, False), ("A", 30, 120.0, True, True)]
    rows += [("B", 0, 10.0, True, True), ("B", 1, 13.0, True, True), ("B", 30, 14.0, True, False)]
    rows += [("C", 0, 1.0, True, False), ("C", 1, 9.0, True, True), ("C", 30, 9.0, True, True)]
    rows += [("D", 0, 5.0, False, True), ("D", 1, 50.0, False, True), ("D", 30, 6.5, True, True)]
    rows += [(name, 31, 999.0, True, True) for name in "ABC"]  # The day after must not be used.
    table = pl.DataFrame(
        rows, schema=["stock_id", "day", "adj_close", "traded", "small"], orient="row"
    )
    path = dict(charts.market_path(table, 30, RULES).iter_rows())
    # Day 1: +10% and +30%; D did not trade. Day 30: +20%, +40% and +30%. C was not small.
    assert path == {0: 100.0, 1: pytest.approx(120), 30: pytest.approx(130)}


# --- Where an output comes from ---


def test_a_real_run_needs_committed_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        provenance, "git", lambda *words: " M src/x.py" if words[0] == "status" else "abc"
    )
    with pytest.raises(UncommittedCodeError, match=r"src/x\.py"):
        committed_version()
    monkeypatch.setattr(provenance, "git", lambda *words: "" if words[0] == "status" else "abc")
    assert committed_version() == "abc"


def test_the_first_run_is_remembered_for_ever(tmp_path: Path) -> None:
    path = tmp_path / "first.json"
    first = first_run(path, "one", "1.1.0")
    assert first["commit"] == "one"
    assert datetime.fromisoformat(first["started_utc"]).tzinfo is not None
    assert first_run(path, "two", "1.1.0") == first
    assert first_run(path, "three", "1.2.0")["commit"] == "three"
    assert first_run(path, "four", "1.1.0") == first
    assert set(json.loads(path.read_text(encoding="utf-8"))) == {"1.1.0", "1.2.0"}


def test_no_ordinary_day_is_ever_a_jump_day(result: OpenResult) -> None:
    everything = sample_days(result, 10**9, seed=1)
    ordinary = everything.filter(~pl.col("is_jump"))
    assert ordinary.height > 1000
    assert ordinary.join(result.every_jump, on=["stock_id", "day"], how="semi").is_empty()


def test_both_methods_count_one_long_rise_once(tmp_path: Path) -> None:
    # The excess stays above 0.50 for far more than 61 days, so the wait alone is not enough.
    panel = made_up_panel(seed=4, wild=1)
    rises = pl.when(pl.col("day") < 200).then(0).otherwise((pl.col("day") - 200).clip(0, 200))
    panel = panel.with_columns(
        adj_close=pl.when(pl.col("stock_id") == "RISER00")
        .then(40.0 * (rises * 0.02).exp())
        .otherwise("adj_close")
    )
    write_dataset(tmp_path, panel)
    ours = open_part(
        load_companies(tmp_path / "panel", UNTIL, RULES),
        pl.read_parquet(tmp_path / "events.parquet"),
        pl.read_parquet(tmp_path / "calendar.parquet"),
        RULES,
    )
    theirs = recount(list((tmp_path / "panel").glob("*.parquet")), DEFINITIONS_PATH, UNTIL)
    found = compare(ours.every_jump, ours.market, theirs)
    assert (found.ours, found.theirs) == (1, 1)
    assert found.agrees(1e-9)
