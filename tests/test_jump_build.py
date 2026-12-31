import ast
import subprocess
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.config import Definitions, EventKind
from exitrisk.jumps import build
from exitrisk.jumps.build import (
    DROPPED,
    JUMPS,
    MARKET,
    MATCHES,
    SEALED,
    TEST_COUNTS,
    OpenResult,
    _company_rows,
    build_jumps,
    describe,
    load_companies,
    measure,
    open_part,
    seal_test_jumps,
)
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import period_table
from exitrisk.jumps.problems import add_problems
from exitrisk.jumps.seal import SealedError, allowed_counts, read_sealed, write_sealed
from exitrisk.outcomes.exclusions import StockEvent, find_exclusions
from tests.helpers import RULES
from tests.study_files import made_up_panel, write_dataset

META = {"code_commit": "abc"}


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("study")
    write_dataset(folder, made_up_panel())
    return folder


@pytest.fixture(scope="module")
def result(data: Path) -> OpenResult:
    return build_jumps(data, data / "jumps", RULES, META)


def one_jump(day: int) -> pl.DataFrame:
    return pl.DataFrame({"stock_id": ["A"], "day": [day]})


def events_on(kind: EventKind, day: int) -> pl.DataFrame:
    return pl.DataFrame({"stock_id": ["A"], "kind": [kind], "day": [day]})


@pytest.mark.parametrize(
    ("event_day", "inside"), [(69, False), (70, False), (71, True), (100, True), (101, False)]
)
def test_a_problem_counts_only_inside_the_return_window(event_day: int, inside: bool) -> None:
    marked = add_problems(one_jump(100), events_on("rights", event_day), RULES)
    assert marked["has_problem"].item() is inside
    assert marked["has_rights"].item() is inside
    assert marked["has_price_break"].item() is False


@pytest.mark.parametrize(
    "kind",
    [
        "price_break",
        "rights",
        "merger",
        "unadjusted_demerger",
        "unclear_demerger",
        "adjusted_demerger",
        "buyback",
    ],
)
@pytest.mark.parametrize("event_day", [70, 71, 100])
def test_problems_agree_with_the_exclusion_rule_up_to_the_jump_day(
    kind: EventKind, event_day: int
) -> None:
    marked = add_problems(one_jump(100), events_on(kind, event_day), RULES)
    rule = find_exclusions(100, 100, [StockEvent(event_day, kind)], RULES)
    assert marked["has_problem"].item() is (rule.corporate_action or rule.price_break)
    # Every kind is either a problem or a flag, so none can pass unseen.
    inside = event_day > 70
    assert marked["has_problem"].item() or marked["is_flagged"].item() or not inside


@pytest.mark.parametrize(
    ("event_day", "inside"), [(70, False), (71, True), (100, True), (101, False)]
)
def test_a_buyback_is_flagged_and_stays_in(event_day: int, inside: bool) -> None:
    marked = add_problems(one_jump(100), events_on("buyback", event_day), RULES)
    row = marked.row(0, named=True)
    assert (row["is_flagged"], row["flag_buyback"]) == (inside, inside)
    assert row["has_problem"] is False


def test_an_adjusted_demerger_is_a_problem_and_no_longer_a_flag() -> None:
    marked = add_problems(one_jump(100), events_on("adjusted_demerger", 90), RULES)
    row = marked.row(0, named=True)
    assert (row["has_problem"], row["has_adjusted_demerger"]) == (True, True)
    assert row["is_flagged"] is False
    assert "flag_adjusted_demerger" not in row


def test_an_event_of_another_stock_is_not_a_problem() -> None:
    other = events_on("rights", 90).with_columns(stock_id=pl.lit("B"))
    assert add_problems(one_jump(100), other, RULES)["has_problem"].item() is False


def test_the_test_period_opens_only_with_unseal_and_a_reason(tmp_path: Path) -> None:
    path, log = tmp_path / "x.sealed", tmp_path / "log.md"
    secret = pl.DataFrame({"stock_id": ["SECRET"], "day": [1]})
    write_sealed(secret, path, META)
    with pytest.raises(SealedError, match="unseal"):
        read_sealed(path, log)
    with pytest.raises(SealedError, match="reason"):
        read_sealed(path, log, unseal=True, reason="  ")
    assert not log.exists()
    assert read_sealed(path, log, unseal=True, reason="made-up | test").equals(secret)
    read_sealed(path, log, unseal=True, reason="again")
    lines = log.read_text(encoding="utf-8").splitlines()
    assert [line.split(" | ")[2] for line in lines[4:]] == ["made-up / test |", "again |"]


def test_no_data_tool_opens_the_sealed_file_by_accident(tmp_path: Path) -> None:
    import pyarrow.parquet as pq

    path = tmp_path / "x.sealed"
    write_sealed(pl.DataFrame({"stock_id": ["SECRET"]}), path, META)
    assert path.read_bytes().startswith(b"SEALED")
    assert b"SECRET" not in path.read_bytes()
    with pytest.raises(Exception, match=r"(?i)parquet"):
        pl.read_parquet(path)
    with pytest.raises(Exception, match=r"(?i)parquet"):
        pq.read_table(path)


def test_a_log_that_cannot_be_written_keeps_the_file_closed(tmp_path: Path) -> None:
    path = tmp_path / "x.sealed"
    write_sealed(pl.DataFrame({"a": [1]}), path, META)
    with pytest.raises(OSError):
        read_sealed(path, tmp_path / "no folder" / "log.md", unseal=True, reason="test")


def test_only_the_seal_module_can_open_the_test_period() -> None:
    for path in Path("src/exitrisk").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name != "seal.py":
            assert "read_sealed" not in text, path
            assert "unseal" not in text, path


def test_the_files_hold_train_and_tune_and_only_counts_of_test(
    data: Path, result: OpenResult
) -> None:
    folder = data / "jumps"
    names = {file.name for file in folder.iterdir()}
    open_files = [JUMPS, DROPPED, MATCHES, MARKET]
    assert names == {f"{n}.parquet" for n in [*open_files, TEST_COUNTS]} | {SEALED}
    for name in open_files:
        rows = pl.read_parquet(folder / f"{name}.parquet")
        assert rows.height, name
        assert rows["date"].max() < date(2022, 1, 1), name  # type: ignore[operator]
    counts = pl.read_parquet(folder / f"{TEST_COUNTS}.parquet")
    assert counts.columns == ["year", "jumps", "stocks"]
    assert set(result.jumps["period"]) == {"train", "tune"}
    assert pl.read_parquet_metadata(folder / f"{JUMPS}.parquet")["code_commit"] == "abc"


def test_every_jump_carries_the_marks_of_rule_26(result: OpenResult) -> None:
    keys = ["stock_id", "day"]
    names = ["late", "sure_locked_days"]
    table = result.table.select(*keys, *names)
    again = result.every_jump.select(keys).join(table, on=keys, how="left", maintain_order="left")
    assert result.every_jump.select(*keys, *names).equals(again)
    only = result.every_jump["heavy_only_cheap_locks"]
    assert only.null_count() == 0
    # A jump that is heavy only through cheap locks is always heavy by its locked days.
    assert result.every_jump.filter(only & ~pl.col("heavy_by_locked_days")).is_empty()


def test_the_marks_are_saved_as_they_were_worked_out(data: Path, result: OpenResult) -> None:
    # The made-up market has no marked jump, so put the marks in by hand.
    odd = pl.col("day") % 2 == 1
    table = result.table.with_columns(
        late=odd,
        turnover_multiple=pl.lit(1.0),
        upper_locked_days=pl.lit(RULES.activity.upper_locked_days),
        sure_locked_days=pl.when(odd).then(RULES.activity.upper_locked_days).otherwise(0),
    )
    calendar = result.market.select("date", "day")
    events = pl.read_parquet(data / "events.parquet")
    found = result.every_jump.select("stock_id", "day")
    marked = describe(found, table, events, period_table(calendar, RULES), RULES)
    assert set(marked["late"]) == {True, False}
    assert marked["late"].equals(marked.select(late=odd)["late"])
    assert marked["heavy_only_cheap_locks"].equals(marked.select(x=~odd)["x"].alias("late"))


def test_the_sealed_file_holds_every_test_jump(data: Path, result: OpenResult) -> None:
    sealed = read_sealed(
        data / "jumps" / SEALED, data / "log.md", unseal=True, reason="made-up data"
    )
    table = measure(_company_rows(data / "panel", None, RULES, sealing=True).collect(), RULES)
    found = jumps_in(table, RULES, 0.5).filter(pl.col("date") >= date(2022, 1, 1))
    assert sealed.height == found.height > 0
    assert set(sealed["day"]) == set(found["day"])
    counts = pl.read_parquet(data / "jumps" / f"{TEST_COUNTS}.parquet")
    usable = sealed.filter("usable")
    assert 0 < usable.height < sealed.height
    for year, jumps, stocks in counts.iter_rows():
        rows = usable.filter(pl.col("date").dt.year() == year)
        assert (jumps, stocks) == (rows.height, len(set(rows["stock_id"])))
    assert counts["jumps"].sum() == usable.height


def test_the_allowed_counts_tell_jumps_and_stocks_apart() -> None:
    days = [date(2022, 3, 1), date(2022, 9, 1), date(2022, 9, 1), date(2023, 1, 2)]
    jumps = pl.DataFrame({"stock_id": ["A", "A", "B", "A"], "date": days})
    counts = allowed_counts(jumps)
    assert counts.to_dict(as_series=False) == {
        "year": [2022, 2023],
        "jumps": [3, 1],
        "stocks": [2, 1],
    }


@pytest.mark.parametrize("day", [date(2022, 1, 1), date(2022, 6, 1), date(2030, 1, 1)])
def test_prices_of_the_test_period_cannot_be_loaded(data: Path, day: date) -> None:
    with pytest.raises(SealedError, match="sealed"):
        load_companies(data / "panel", day, RULES)
    with pytest.raises(SealedError, match="sealed"):
        _company_rows(data / "panel", day, RULES)


def test_test_prices_need_the_clear_word_sealing(data: Path) -> None:
    with pytest.raises(SealedError, match="sealed"):
        _company_rows(data / "panel", None, RULES)
    opened = _company_rows(data / "panel", None, RULES, sealing=True).collect()
    assert opened["date"].max() > date(2022, 1, 1)  # type: ignore[operator]


def names_used(path: Path, function: str | None = None) -> set[str]:
    """Every name used in a file, or in one function of it."""
    tree: ast.AST = ast.parse(path.read_text(encoding="utf-8"))
    if function is not None:
        tree = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == function
        )
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def test_only_the_sealing_step_reads_prices_of_the_test_period() -> None:
    home = Path("src/exitrisk/jumps/build.py")
    functions = [
        node.name
        for node in ast.walk(ast.parse(home.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef)
    ]
    users = {name for name in functions if "_company_rows" in names_used(home, name)}
    assert users == {"load_companies", "seal_test_jumps"}
    assert home.read_text(encoding="utf-8").count("sealing=True") == 1
    for path in Path("src/exitrisk").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.as_posix() != home.as_posix():
            assert "company_rows" not in text, path
            assert "seal_test_jumps" not in text, path
        # The clean dataset is built and checked elsewhere. The command gives the second method
        # only files of the open years, and the second method refuses a later day.
        if path.parent.name in ("jumps", "checks", "features") and path != home:
            assert "panel_*" not in text, path


def test_the_test_jumps_never_leave_the_sealing_step(data: Path, tmp_path: Path) -> None:
    earlier, counts = seal_test_jumps(
        data / "panel",
        pl.read_parquet(data / "events.parquet"),
        pl.read_parquet(data / "calendar.parquet"),
        RULES,
        tmp_path / SEALED,
        META,
    )
    assert set(earlier["period"]) == {"train", "tune"}
    assert earlier["date"].max() < date(2022, 1, 1)  # type: ignore[operator]
    assert counts.columns == ["year", "jumps", "stocks"]


def test_each_jump_knows_its_group_for_trapped_results(result: OpenResult) -> None:
    assert set(result.jumps["result_group"]) == {"main"}
    calendar = result.market.select("date", "day")
    found = result.every_jump.select("stock_id", "date", "day", "excess_return").head(1)
    for close, group in ((9.99, "cheap"), (10.0, "main")):
        table = result.table.with_columns(last_raw_close=pl.lit(close))
        row = describe(found, table, events_on("rights", 1), period_table(calendar, RULES), RULES)
        assert row["result_group"].item() == group


@pytest.mark.parametrize(
    ("day", "group"), [(date(2014, 6, 30), "earlier"), (date(2014, 7, 1), "main")]
)
def test_the_jump_day_decides_the_group_and_not_the_first_day_of_the_rise(
    result: OpenResult, day: date, group: str
) -> None:
    found = result.every_jump.select("stock_id", "date", "day", "excess_return").head(1)
    table = result.table.with_columns(date=pl.lit(day), start_date=pl.lit(date(2014, 5, 20)))
    periods = period_table(result.market.select("date", "day"), RULES)
    row = describe(found, table, events_on("rights", 1), periods, RULES)
    assert row["result_group"].item() == group


def test_jumps_near_a_period_end_are_dropped_and_counted(data: Path, result: OpenResult) -> None:
    last = {"train": date(2019, 12, 31), "tune": date(2021, 12, 31)}
    days = dict(pl.read_parquet(data / "calendar.parquet").iter_rows())
    assert result.dropped.height > 0
    for rows, late in ((result.jumps, False), (result.dropped, True)):
        for period, day in rows.select("period", "day").iter_rows():
            assert (days[last[period]] - day < 95) is late
    assert result.jumps.height + result.dropped.height == result.every_jump.height
    assert set(result.matches["day"]) <= set(result.jumps["day"])


def test_each_value_of_a_jump_is_right(result: OpenResult) -> None:
    for row in result.jumps.head(12).iter_rows(named=True):
        stock = result.table.filter(pl.col("stock_id") == row["stock_id"])
        price = dict(stock.select("day", "adj_close").iter_rows())
        dates = dict(stock.select("day", "date").iter_rows())
        assert row["start_date"] == dates[row["day"] - 30]
        assert row["date"] == dates[row["day"]]
        assert row["stock_return"] == pytest.approx(price[row["day"]] / price[row["day"] - 30] - 1)
        gap = row["stock_return"] - row["market_period_return"]
        assert row["excess_return"] == pytest.approx(gap)
        assert min(row["excess_return"], row["stock_return"]) >= 0.5 - 1e-9
        assert row["symbol"] == f"S{row['stock_id']}"
        if row["turnover_multiple"] is not None:
            for multiple in (2, 3, 5):
                heavy = row["turnover_multiple"] >= multiple or row["upper_locked_days"] >= 5
                assert row[f"heavy_{multiple}x"] is heavy
        assert row["heavy_by_locked_days"] is (row["upper_locked_days"] >= 5)


def test_later_prices_cannot_change_an_earlier_jump(data: Path, result: OpenResult) -> None:
    panel = load_companies(data / "panel", date(2021, 12, 31), RULES)
    events = pl.read_parquet(data / "events.parquet")
    calendar = pl.read_parquet(data / "calendar.parquet")
    middle = result.every_jump["day"].median()
    changed = panel.with_columns(
        adj_close=pl.when(pl.col("day") > middle)
        .then(pl.col("adj_close") * 3)
        .otherwise("adj_close"),
        turnover=pl.when(pl.col("day") > middle).then(1e9).otherwise("turnover"),
    )
    again = open_part(changed, events, calendar, RULES).every_jump
    before = pl.col("day") <= middle
    assert again.filter(before).equals(result.every_jump.filter(before))
    assert not again.equals(result.every_jump)


def test_the_open_part_refuses_a_panel_with_test_days(data: Path) -> None:
    calendar = pl.read_parquet(data / "calendar.parquet")
    events = pl.read_parquet(data / "events.parquet")
    with pytest.raises(ValueError, match="test period"):
        panel = _company_rows(data / "panel", date(2022, 1, 5), RULES, sealing=True)
        open_part(panel.collect(), events, calendar, RULES)


def test_funds_never_get_into_the_jump_table(tmp_path: Path) -> None:
    panel = made_up_panel(wild=3).with_columns(is_company=pl.col("stock_id") != "RISER00")
    write_dataset(tmp_path, panel)
    assert "RISER00" not in set(
        load_companies(tmp_path / "panel", date(2021, 12, 31), RULES)["stock_id"]
    )


def test_a_jump_keeps_the_period_of_its_day() -> None:
    calendar = made_up_panel(wild=0).select("date", "day").unique().sort("day")
    periods = period_table(calendar, RULES)
    assert periods["period"].to_list() == ["train", "tune", "test"]


def test_building_twice_gives_the_same_bytes(data: Path, result: OpenResult) -> None:
    build_jumps(data, data / "again", RULES, META)
    for file in (data / "jumps").iterdir():
        assert file.read_bytes() == (data / "again" / file.name).read_bytes(), file.name


def test_jump_files_have_no_column_about_later_days(data: Path, result: OpenResult) -> None:
    words = ("entry", "crash", "trap", "exit", "stop", "outcome", "ending", "pattern", "later")
    for file in (data / "jumps").glob("*.parquet"):
        columns = pl.read_parquet_schema(file)
        assert not [name for name in columns for word in words if word in name], file.name


def test_the_jump_command_never_loads_code_for_outcomes() -> None:
    code = (
        "import sys, exitrisk.cli, exitrisk.reporting.jumps;"
        "print([m for m in sys.modules if m.startswith(('exitrisk.outcomes','exitrisk.evaluate'))])"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"
    for folder in ("jumps", "checks", "features"):
        for path in Path("src/exitrisk", folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom | ast.Import):
                    names = [getattr(node, "module", None) or "", *(a.name for a in node.names)]
                    assert not [n for n in names if "outcomes" in n or "evaluate" in n], path


def test_describe_gives_unknown_activity_as_unknown(result: OpenResult) -> None:
    found = result.every_jump.select("stock_id", "date", "day", "excess_return").head(1)
    table = result.table.with_columns(
        turnover_multiple=pl.lit(None, dtype=pl.Float64), upper_locked_days=pl.lit(0)
    )
    calendar = result.market.select("date", "day")
    events = events_on("rights", 1)
    row = describe(found, table, events, period_table(calendar, RULES), RULES).row(0, named=True)
    assert row["heavy_3x"] is None
    assert row["heavy_by_locked_days"] is False


def test_the_made_up_market_moves(result: OpenResult) -> None:
    # With a market of 0, no test could see a mistake in the market line.
    moves = result.market["market_period_return"].drop_nulls()
    assert (moves != 0).mean() > 0.5  # type: ignore[operator]
    assert result.jumps["market_period_return"].abs().max() > 0.01  # type: ignore[operator]


def test_the_last_wanted_day_is_read_and_no_later_one(data: Path) -> None:
    last = date(2021, 12, 31)
    assert load_companies(data / "panel", last, RULES)["date"].max() == last


def test_the_open_part_refuses_the_first_test_day_itself(data: Path) -> None:
    calendar = pl.read_parquet(data / "calendar.parquet")
    panel = load_companies(data / "panel", date(2021, 12, 31), RULES)
    last = pl.col("date") == panel["date"].max()
    panel = panel.with_columns(date=pl.when(last).then(date(2022, 1, 1)).otherwise("date"))
    with pytest.raises(ValueError, match="test period"):
        open_part(panel, pl.read_parquet(data / "events.parquet"), calendar, RULES)


def test_dropped_jumps_still_rule_a_stock_out_as_a_match(
    data: Path, result: OpenResult, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[pl.DataFrame] = []

    def watch(
        table: pl.DataFrame, found: pl.DataFrame, rules: Definitions, level: float
    ) -> pl.DataFrame:
        seen.append(found)
        return find_matches(table, found, rules, level)

    monkeypatch.setattr(build, "find_matches", watch)
    open_part(
        load_companies(data / "panel", date(2021, 12, 31), RULES),
        pl.read_parquet(data / "events.parquet"),
        pl.read_parquet(data / "calendar.parquet"),
        RULES,
    )
    keys = ["stock_id", "day"]
    assert seen[0].select(keys).sort(keys).equals(result.every_jump.select(keys).sort(keys))


def test_the_build_stops_if_the_test_period_changes_an_earlier_jump(
    data: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def changed(*parts: object) -> tuple[pl.DataFrame, pl.DataFrame]:
        earlier, counts = seal_test_jumps(*parts)  # type: ignore[arg-type]
        return earlier.with_columns(excess_return=pl.col("excess_return") + 0.01), counts

    monkeypatch.setattr(build, "seal_test_jumps", changed)
    with pytest.raises(RuntimeError, match="cut off"):
        build_jumps(data, tmp_path / "jumps", RULES, META)
    assert not (tmp_path / "jumps" / f"{JUMPS}.parquet").exists()


@pytest.mark.parametrize(("locked", "heavy"), [(4, False), (5, True)])
def test_five_upper_locked_days_are_enough(
    data: Path, result: OpenResult, locked: int, heavy: bool
) -> None:
    calendar = pl.read_parquet(data / "calendar.parquet").filter(pl.col("date") < date(2022, 1, 1))
    found = result.every_jump.select("stock_id", "date", "day", "excess_return").head(1)
    table = result.table.with_columns(
        upper_locked_days=pl.lit(locked), turnover_multiple=pl.lit(1.0)
    )
    events = pl.read_parquet(data / "events.parquet")
    row = describe(found, table, events, period_table(calendar, RULES), RULES).row(0, named=True)
    assert row["heavy_by_locked_days"] is heavy
    assert row["heavy_3x"] is heavy
