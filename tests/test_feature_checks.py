"""The guard, the labels and every check of the features must themselves work."""

import ast
import random
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from exitrisk.checks import feature_future as future
from exitrisk.checks.feature_facts import (
    Pair,
    curve_distance,
    far_out,
    left_in_set,
    near_copies,
    ranks,
)
from exitrisk.checks.feature_future import compare, leak_tests, nonsense_after, split_test
from exitrisk.checks.second_features import second_features
from exitrisk.evaluate.labels import LABELS, training_labels
from exitrisk.features.build import ImpossibleValueError, check_possible, feature_rows
from exitrisk.features.catalog import CRASH_SET, KEYS, NAMES, TRAPPED_SET
from exitrisk.ingest.download import CONFIG_PATH, load_data_config
from exitrisk.jumps.build import DROPPED, JUMPS, build_jumps
from exitrisk.models.inputs import (
    CHECKSUMS,
    FEATURE_FILE,
    LABEL_FILE,
    InputError,
    check_inputs,
    load_inputs,
    load_training,
    write_checksums,
)
from exitrisk.outcomes.build import copy_open_part
from exitrisk.proofs.feature_alarm import auc, single_feature_aucs
from exitrisk.reporting.features import CopyError, build_rows
from tests.helpers import RULES
from tests.study_files import made_up_panel, write_dataset
from tests.test_outcome_command import open_years

SETTINGS = load_data_config(CONFIG_PATH).features.model_copy(update={"workers": 1})
LAST = date(2021, 12, 31)


def varied(panel: pl.DataFrame) -> pl.DataFrame:
    """Some stocks become cheap, start late, trade more, or are in a trade-to-trade series."""
    source = random.Random(3)
    names = panel["stock_id"].unique().sort()
    series = {name: source.choice(["EQ", "BE", "BZ"]) for name in names}
    cheap = pl.col("stock_id").is_in([f"RISER{n}" for n in range(20, 25)])
    young = pl.col("stock_id").is_in([f"RISER{n}" for n in range(10, 20)])
    prices = ["high", "low", "close", "prev_close", "adj_close", "last_raw_close"]
    return panel.filter(~young | (pl.col("day") >= 200)).with_columns(
        pl.when(cheap).then(pl.col(prices) * 0.16).otherwise(pl.col(prices)),
        series=pl.when("traded").then(pl.col("stock_id").replace_strict(series)),
        # In and out of the top list, so that some jumps are seen late.
        in_top_list=pl.col("stock_id").str.starts_with("RISER0") & (pl.col("day") // 35 % 2 == 1),
    )


@pytest.fixture(scope="module")
def copy(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The open copy of a made-up dataset, with trade-to-trade days and doubtful prices."""
    folder = tmp_path_factory.mktemp("features")
    panel = varied(open_years(made_up_panel(seed=7, wild=30), comes_back=True))
    write_dataset(folder, panel)
    metadata = {"code_commit": "c" * 40, "rules_version": RULES.version}
    build_jumps(folder, folder / "jumps", RULES, metadata)
    copy_open_part(folder, folder / "open", RULES)
    return folder / "open"


@pytest.fixture(scope="module")
def rows(copy: Path) -> pl.DataFrame:
    return build_rows(copy, RULES, SETTINGS)


# --- the guard ---


@pytest.fixture
def saved(tmp_path: Path, rows: pl.DataFrame) -> Path:
    rows.write_parquet(tmp_path / FEATURE_FILE)
    labels = rows.select("stock_id", "day").with_columns(
        future_in_main_rates=pl.lit(True),
        future_crashed=pl.int_range(pl.len()) % 3 == 0,
        future_trapped=pl.when(pl.int_range(pl.len()) % 2 == 0).then(pl.lit(True)),
    )
    labels.write_parquet(tmp_path / LABEL_FILE, metadata={"knows_the_future": "yes"})
    write_checksums(tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    "bad", ["future_crashed", "future_anything", "date", "day", "period", "stock_id", "symbol", "x"]
)
def test_only_features_of_the_plan_may_be_inputs(saved: Path, bad: str) -> None:
    with pytest.raises(InputError):
        check_inputs(["own_return", bad])
    with pytest.raises(InputError):
        load_inputs(saved, ["own_return", bad], "train")
    with pytest.raises(InputError):
        load_training(saved, "future_crashed", ["own_return", bad], "train")


def test_a_future_column_is_named_as_such() -> None:
    with pytest.raises(InputError, match="known only after the jump day"):
        check_inputs(["own_return", "future_crashed"])


def test_no_input_and_a_repeated_input_are_refused() -> None:
    for names in ([], ["own_return", "own_return"]):
        with pytest.raises(InputError):
            check_inputs(names)


def test_a_feature_file_with_an_outcome_inside_is_refused(saved: Path, rows: pl.DataFrame) -> None:
    rows.with_columns(future_crashed=True).write_parquet(saved / FEATURE_FILE)
    write_checksums(saved)
    with pytest.raises(InputError):
        load_inputs(saved, ["own_return"], "train")


def test_a_file_that_says_it_knows_the_future_is_refused(saved: Path, rows: pl.DataFrame) -> None:
    rows.write_parquet(saved / FEATURE_FILE, metadata={"knows_the_future": "yes"})
    write_checksums(saved)
    with pytest.raises(InputError):
        load_inputs(saved, ["own_return"], "train")


def test_a_file_that_changed_after_the_checks_is_refused(saved: Path, rows: pl.DataFrame) -> None:
    # A label under the name of a feature has an allowed name. Only the checksum sees it.
    rows.with_columns(
        lower_locked_days=(pl.int_range(pl.len()) % 3 == 0).cast(pl.Int64)
    ).write_parquet(saved / FEATURE_FILE)
    with pytest.raises(InputError, match="changed"):
        load_inputs(saved, ["own_return"], "train")
    (saved / CHECKSUMS).unlink()
    with pytest.raises(InputError, match="checked"):
        load_training(saved, "future_crashed", ["own_return"], "train")


def test_changed_labels_are_refused(saved: Path) -> None:
    pl.read_parquet(saved / LABEL_FILE).with_columns(future_crashed=True).write_parquet(
        saved / LABEL_FILE
    )
    with pytest.raises(InputError, match="changed"):
        load_training(saved, "future_crashed", ["own_return"], "train")


@pytest.mark.parametrize(
    ("day", "period"),
    [
        (date(2022, 3, 1), "train"),
        (date(2022, 3, 1), "test"),
        (date(2020, 3, 2), "train"),
        (date(2019, 3, 1), "tune"),
    ],
)
def test_a_date_that_does_not_fit_its_period_is_refused(
    saved: Path, rows: pl.DataFrame, day: date, period: str
) -> None:
    first = pl.int_range(pl.len()) == 0
    rows.with_columns(
        date=pl.when(first).then(pl.lit(day)).otherwise("date"),
        period=pl.when(first).then(pl.lit(period)).otherwise("period"),
    ).write_parquet(saved / FEATURE_FILE)
    write_checksums(saved)
    with pytest.raises(InputError, match="period"):
        load_inputs(saved, ["own_return"], "tune")


def test_inputs_come_from_one_period_only(saved: Path, rows: pl.DataFrame) -> None:
    for period in ("train", "tune"):
        wanted = rows.filter(pl.col("period") == period).select("own_return")
        assert load_inputs(saved, ["own_return"], period).equals(wanted)
    for period in ("test", "all"):
        with pytest.raises(InputError):
            load_inputs(saved, ["own_return"], period)


def test_training_data_keep_inputs_and_answers_apart(saved: Path, rows: pl.DataFrame) -> None:
    data = load_training(saved, "future_trapped", TRAPPED_SET, "train")
    assert data.inputs.columns == list(TRAPPED_SET)
    train = rows.with_row_index().filter(pl.col("period") == "train", pl.col("index") % 2 == 0)
    assert data.inputs.equals(train.select(TRAPPED_SET))
    assert data.answers.null_count() == 0
    assert len(data.answers) == data.inputs.height == data.keys.height


@pytest.mark.parametrize(
    ("answer", "period"),
    [("future_crashed", "test"), ("future_crashed", "all"), ("own_return", "train")],
)
def test_only_open_periods_and_real_labels(saved: Path, answer: str, period: str) -> None:
    with pytest.raises(InputError):
        load_training(saved, answer, CRASH_SET, period)


# --- labels ---


def outcome_rows(**changes: object) -> pl.DataFrame:
    row: dict[str, Any] = {
        "stock_id": "A",
        "day": 1,
        "result_group": "main",
        "future_status": "complete",
        "future_other_action": False,
        "future_demerger": False,
        "future_price_break": False,
        "future_weekly": False,
        "future_crashed": True,
        "future_trapped": True,
    }
    return pl.DataFrame([{**row, **changes}])


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, (True, True, True)),
        ({"future_crashed": False, "future_trapped": False}, (True, False, False)),
        ({"future_status": "not_enterable"}, (False, None, None)),
        ({"future_other_action": True}, (False, None, None)),
        ({"future_demerger": True}, (False, None, None)),
        ({"future_price_break": True}, (False, None, None)),
        ({"future_weekly": True}, (True, True, None)),
        ({"result_group": "cheap"}, (True, True, None)),
        ({"result_group": "earlier"}, (True, True, None)),
    ],
)
def test_labels_follow_the_main_results(
    changes: dict[str, object], expected: tuple[bool | None, ...]
) -> None:
    labels = training_labels(outcome_rows(**changes))
    assert labels.columns == ["stock_id", "day", *LABELS]
    assert labels.row(0)[2:] == expected


def test_every_label_says_that_it_knows_the_future() -> None:
    assert all(name.startswith("future_") for name in LABELS)


# --- possible values ---


@pytest.mark.parametrize(
    ("name", "value"),
    [("own_return", 0.4), ("days_since_high", 30), ("fall_from_high", 0.1), ("raw_price", 0.0)],
)
def test_a_value_that_cannot_be_right_stops_the_run(
    rows: pl.DataFrame, name: str, value: float
) -> None:
    check_possible(rows, RULES, SETTINGS)
    broken = rows.with_columns(pl.lit(value).cast(rows.schema[name]).alias(name))
    with pytest.raises(ImpossibleValueError):
        check_possible(broken, RULES, SETTINGS)


def test_a_value_that_is_not_a_number_stops_the_run(rows: pl.DataFrame) -> None:
    for value in (float("nan"), float("inf")):
        with pytest.raises(ImpossibleValueError):
            check_possible(rows.with_columns(swing_before=pl.lit(value)), RULES, SETTINGS)


def test_possible_values_cover_every_feature() -> None:
    assert list(SETTINGS.possible) == list(NAMES)


# --- the leak tests ---


def test_the_made_up_jumps_are_varied(rows: pl.DataFrame) -> None:
    # A feature that never moves would prove nothing in the tests below.
    still = [name for name in NAMES if rows[name].n_unique() < 2]
    assert still == []
    assert rows.height > 60


def test_no_feature_changes_when_the_future_is_cut_or_becomes_nonsense(
    copy: Path, rows: pl.DataFrame
) -> None:
    for done in leak_tests(copy, rows, LAST, RULES, SETTINGS):
        assert done.changed == [], done.name
        assert done.jumps == rows.height
        assert done.days == rows["day"].n_unique()


def test_no_feature_changes_after_a_later_split(copy: Path, rows: pl.DataFrame) -> None:
    done = split_test(copy, rows, LAST, RULES, SETTINGS)
    assert done.changed == []
    assert done.jumps == rows.height


def leaky(expression: pl.Expr, name: str) -> Any:  # noqa: ANN401
    """The real calculation with one feature that looks ahead or uses a price level."""

    def work(table: pl.DataFrame, *rest: Any) -> pl.DataFrame:  # noqa: ANN401
        extra = table.sort("stock_id", "day").select(
            "stock_id", "day", planted=expression.over("stock_id")
        )
        good = feature_rows(table, *rest)
        joined = good.join(extra, on=["stock_id", "day"], how="left", maintain_order="left")
        return joined.with_columns(pl.col("planted").alias(name)).select(good.columns)

    return work


@pytest.mark.parametrize(
    "planted",
    [
        pl.col("adj_close").shift(-1) / pl.col("adj_close"),
        pl.col("adj_close").max() / pl.col("adj_close"),
        pl.len().cast(pl.Float64) / 1e4,
        pl.col("traded").shift(-1).cast(pl.Float64),
    ],
)
def test_a_planted_look_ahead_is_found(
    monkeypatch: pytest.MonkeyPatch, copy: Path, rows: pl.DataFrame, planted: pl.Expr
) -> None:
    cheat = leaky(planted, "swing_before")
    monkeypatch.setattr("exitrisk.features.build.feature_rows", cheat)
    monkeypatch.setattr(future, "feature_rows", cheat)
    monkeypatch.setattr("exitrisk.reporting.features.feature_rows", cheat)
    wrong = build_rows(copy, RULES, SETTINGS)
    some = wrong.head(6)
    cut, nonsense = leak_tests(copy, some, LAST, RULES, SETTINGS)
    assert {name for _, _, name in [*cut.changed, *nonsense.changed]} == {"swing_before"}
    assert cut.changed
    del rows


def test_a_planted_price_level_is_found(
    monkeypatch: pytest.MonkeyPatch, copy: Path, rows: pl.DataFrame
) -> None:
    monkeypatch.setattr(future, "feature_rows", leaky(pl.col("adj_close"), "raw_price"))
    assert {name for _, _, name in split_test(copy, rows, LAST, RULES, SETTINGS).changed} == {
        "raw_price"
    }


def test_nonsense_changes_every_later_value_and_no_earlier_one(copy: Path) -> None:
    panel = pl.concat(pl.read_parquet(f) for f in sorted((copy / "panel").glob("*.parquet")))
    other = nonsense_after(panel, 300, 20, random.Random(1))
    assert other["day"].max() == 320
    past = (table.filter(pl.col("day") <= 300).sort("stock_id", "day") for table in (other, panel))
    assert next(past).equals(next(past))
    before = panel.filter(pl.col("day").is_between(301, 320)).sort("stock_id", "day")
    after = other.filter(pl.col("day") > 300).sort("stock_id", "day")
    keep = {"stock_id", "date", "day", "is_company", "last_traded_date", "price_break"}
    for name in set(panel.columns) - keep:
        same = (before[name].eq_missing(after[name])).mean()
        assert isinstance(same, float)
        assert same < 0.8, name


def test_compare_sees_a_changed_a_missing_and_a_new_value(rows: pl.DataFrame) -> None:
    some = rows.head(3)
    stock, day = some["stock_id"][0], some["day"][0]
    first = pl.int_range(pl.len()) == 0
    assert compare(some, some, 1e-9) == ([], 0.0)
    for value in (0.123, None):
        other = some.with_columns(swing_before=pl.when(first).then(value).otherwise("swing_before"))
        assert compare(other, some, 1e-9)[0] == [(stock, day, "swing_before")]
        assert compare(some, other, 1e-9)[0] == [(stock, day, "swing_before")]
    near = some.with_columns(pl.col("swing_before") * (1 + 1e-12))
    assert compare(near, some, 1e-9)[0] == []
    with pytest.raises(ValueError, match="same jumps"):
        compare(some.head(2), some, 1e-9)


# --- the second method ---


def second(copy: Path, until: date = LAST) -> dict[tuple[str, int], dict[str, float | None]]:
    return second_features(copy, Path("config/definitions.yaml"), CONFIG_PATH, until)


def test_the_second_method_agrees(copy: Path, rows: pl.DataFrame) -> None:
    found = second(copy)
    other = pl.DataFrame(
        [{"stock_id": s, "day": d, **v} for (s, d), v in found.items()], infer_schema_length=None
    )
    ordered = rows.select("stock_id", "day").join(
        other, on=["stock_id", "day"], how="left", maintain_order="left"
    )
    assert len(found) == rows.height
    assert compare(ordered, rows, 1e-9)[0] == []


def test_the_second_method_refuses_the_sealed_years(copy: Path) -> None:
    with pytest.raises(ValueError, match="sealed"):
        second(copy, date(2022, 1, 3))


def test_the_second_method_uses_no_project_code() -> None:
    text = Path("src/exitrisk/checks/second_features.py").read_text(encoding="utf-8")
    names = [
        name
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for name in [getattr(node, "module", None) or "", *(a.name for a in node.names)]
    ]
    assert not [name for name in names if "exitrisk" in name or "polars" in name]


# --- alarm ---


def test_auc_is_the_chance_that_a_crashed_jump_is_higher() -> None:
    crashed = [True, True, False, False]
    assert auc([4, 3, 2, 1], crashed) == 1.0
    assert auc([1, 2, 3, 4], crashed) == 0.0
    assert auc([1, 1, 1, 1], crashed) == 0.5
    assert auc([3, 1, 2, 1], crashed) == pytest.approx((1 + 1 + 0 + 0.5) / 4)
    assert auc([None, 3, 2, None], crashed) == 1.0
    assert auc([1, 2, None, None], crashed) is None


def test_the_alarm_takes_either_direction_and_rings_above_the_line() -> None:
    frame = pl.DataFrame({"own_return": [1.0, 2, 3, 4], "raw_price": [1.0, 4, 2, 3]})
    found = single_feature_aucs(frame, [True, True, False, False], 0.75)
    assert [(line.name, line.strength, line.rings) for line in found] == [
        ("own_return", 1.0, True),
        ("raw_price", 0.5, False),
    ]


# --- descriptions ---


def test_ranks_share_ties() -> None:
    assert ranks([10.0, 30.0, 10.0, 20.0]) == [1.5, 4.0, 1.5, 3.0]


def test_near_copies_are_found_by_value_or_by_rank_in_both_directions() -> None:
    source = random.Random(5)
    base = [source.random() for _ in range(300)]
    table = pl.DataFrame(
        {
            "a": base,
            "b": [-value for value in base],
            "c": [value**25 for value in base],  # Same order, other shape.
            "d": [source.random() for _ in base],
        }
    )
    pairs = near_copies(table, ["a", "b", "c", "d"], 0.9)
    assert {(pair.first, pair.second) for pair in pairs if pair.near} == {
        ("a", "b"),
        ("a", "c"),
        ("b", "c"),
    }
    assert len(pairs) == 6


def test_near_copies_use_only_rows_where_both_are_known() -> None:
    table = pl.DataFrame({"a": [1.0, 2, 3, None, 5], "b": [1.0, 2, 3, 900, None]})
    assert near_copies(table, ["a", "b"], 0.9)[0].pearson == pytest.approx(1.0)


def test_the_first_of_two_near_copies_stays_in_a_set() -> None:
    base = [float(n) for n in range(50)]
    source = random.Random(2)
    table = pl.DataFrame(
        {"a": base, "b": base, "c": [source.random() for _ in base], "e": [-v for v in base]}
    )
    pairs = near_copies(table, ["a", "b", "c", "e"], 0.9)
    assert left_in_set(["a", "b", "c"], pairs) == ["a", "c"]
    assert left_in_set(["b", "c", "e"], pairs) == ["b", "c"]
    assert left_in_set(["c", "e"], pairs) == ["c", "e"]


def test_a_feature_that_has_left_cannot_push_out_another() -> None:
    def pair(first: str, second: str, near: bool) -> Pair:
        return Pair(first, second, None, None, near)

    chain = [pair("a", "b", True), pair("b", "c", True), pair("a", "c", False)]
    assert left_in_set(["a", "b", "c"], chain) == ["a", "c"]


def test_a_saved_jump_list_of_other_rules_is_refused(copy: Path, tmp_path: Path) -> None:
    shutil.copytree(copy, tmp_path / "open")
    file = tmp_path / "open" / "jumps" / f"{JUMPS}.parquet"
    pl.read_parquet(file).head(-1).write_parquet(file)
    with pytest.raises(CopyError):
        build_rows(tmp_path / "open", RULES, SETTINGS)


def test_the_distance_between_two_curves() -> None:
    low, high = pl.Series([1.0, 2, 3, 4]), pl.Series([3.0, 4, 5, 6])
    assert curve_distance(low, high) == pytest.approx(0.5)
    assert curve_distance(low, low) == 0
    assert curve_distance(pl.Series([0.0, 0, 1]), pl.Series([0.0, 1, 1])) == pytest.approx(1 / 3)


def test_far_out_values_are_counted_on_both_sides() -> None:
    values = pl.Series([*range(1, 101), 1000, -1000], dtype=pl.Float64)
    assert far_out(values, 3.0) == 2
    assert far_out(pl.Series([0.0] * 9 + [1.0]), 3.0) == 1


# --- the file ---


def test_the_feature_file_holds_keys_and_features_only(rows: pl.DataFrame, copy: Path) -> None:
    assert rows.columns == [*KEYS, *NAMES]
    jumps = pl.read_parquet(copy / "jumps" / f"{JUMPS}.parquet")
    assert rows.select("stock_id", "day", "period").equals(
        jumps.select("stock_id", "day", "period")
    )


def test_dropped_jumps_still_count_as_earlier_jumps(copy: Path, rows: pl.DataFrame) -> None:
    dropped = pl.read_parquet(copy / "jumps" / f"{DROPPED}.parquet")
    near = rows.join(dropped.select("stock_id", other="day"), on="stock_id").filter(
        (pl.col("day") - pl.col("other")).is_between(1, 250)
    )
    assert near.height > 0
    assert near["earlier_jumps"].min() >= 1  # type: ignore[operator]
