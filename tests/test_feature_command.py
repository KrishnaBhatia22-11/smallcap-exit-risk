"""Run the feature command on made-up data, and try to let an outcome or later years leak in."""

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.checks.feature_future import LeakTest
from exitrisk.cli import app
from exitrisk.features.catalog import KEYS, NAMES
from exitrisk.ingest.download import CONFIG_PATH, load_data_config
from exitrisk.jumps.build import SEALED
from exitrisk.models.inputs import CHECKSUMS, FEATURE_FILE, LABEL_FILE, load_training
from exitrisk.reporting import features as command
from tests import test_outcome_command as outcome_tests
from tests.helpers import RULES
from tests.study_files import made_up_panel
from tests.test_outcome_command import open_years, other_future

SEEN: dict[str, Any] = {}


def run(folder: Path, leaks: bool = True) -> int:
    """Run the command in a folder that already has outcomes. Return the exit code.

    The leak tests are slow. Without them the gate cannot pass.
    """
    patch = pytest.MonkeyPatch()
    if not leaks:
        patch.setattr(command, "leak_tests", lambda *_: [])
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda _: plan)
    settings = load_data_config(CONFIG_PATH)
    # With so few made-up crashes the alarm rings by luck. So every ring is explained here.
    explained = dict.fromkeys(NAMES, "made-up data")
    small = settings.features.model_copy(update={"workers": 1, "alarm_explained": explained})
    patch.setattr(
        command, "load_data_config", lambda _: settings.model_copy(update={"features": small})
    )
    for name in ("REPORT", "NUMBERS", "FIRST_RUN"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    days = settings.features.raw_cut_days
    raw = LeakTest("raw files", 30, days, [], 0.0)  # It has its own tests.
    patch.setattr(command, "raw_test", lambda *_: raw)
    gate = command.gate_lines

    def watch(found: command.Found) -> list[tuple[bool, str]]:
        SEEN["found"] = found
        return gate(found)

    patch.setattr(command, "gate_lines", watch)
    done = CliRunner().invoke(app, ["features", "--data-dir", str(folder / "data")])
    patch.undo()
    assert done.exception is None or isinstance(done.exception, SystemExit), done.exception
    return done.exit_code


@pytest.fixture(scope="module")
def panel() -> pl.DataFrame:
    return made_up_panel(seed=7, wild=30)


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory, panel: pl.DataFrame) -> Path:
    folder = outcome_tests.run(
        tmp_path_factory.mktemp("features"), open_years(panel, comes_back=True)
    )
    for file in folder.glob("phase4*"):  # The command must not need the reports.
        shutil.rmtree(file) if file.is_dir() else file.unlink()
    SEEN["exit_code"] = run(folder)
    SEEN["good"] = SEEN["found"]
    return folder


def test_the_gate_passes_and_the_report_says_so(ran: Path) -> None:
    text = (ran / "phase5_features.md").read_text(encoding="utf-8")
    failed = [line for ok, line in command.gate_lines(SEEN["good"]) if not ok]
    assert failed == []
    assert SEEN["exit_code"] == 0
    assert "Gate: **PASSED**" in text
    for name in NAMES:
        assert f"`{name}`" in text
    assert "None" not in text
    assert "nan" not in text.replace("finance", "")


def test_the_feature_file_has_no_outcome(ran: Path) -> None:
    folder = ran / "data" / "features"
    assert {file.name for file in folder.iterdir()} == {FEATURE_FILE, LABEL_FILE, CHECKSUMS}
    assert list(pl.read_parquet_schema(folder / FEATURE_FILE)) == [*KEYS, *NAMES]
    labels = list(pl.read_parquet_schema(folder / LABEL_FILE))
    assert all(name.startswith("future_") for name in labels if name not in ("stock_id", "day"))
    assert "knows_the_future" in pl.read_parquet_metadata(folder / LABEL_FILE)
    assert "knows_the_future" not in pl.read_parquet_metadata(folder / FEATURE_FILE)


def test_the_labels_are_those_of_phase_4(ran: Path) -> None:
    folder = ran / "data"
    saved = json.loads((folder / "outcomes" / "results.json").read_text(encoding="utf-8"))
    for outcome in ("crash", "trapped"):
        answer = {"crash": "future_crashed", "trapped": "future_trapped"}[outcome]
        for period in ("train", "tune"):
            data = load_training(folder / "features", answer, ["own_return"], period)
            line = saved["model"][outcome]
            assert int(data.answers.sum()) == line[f"{period}_bad"]
            assert len(data.answers) == line[f"{period}_jumps"]


@pytest.mark.parametrize("change", ["other prices", "never comes back", "unreadable"])
def test_nothing_after_2021_can_change_a_feature(
    ran: Path, panel: pl.DataFrame, tmp_path: Path, change: str
) -> None:
    if change == "unreadable":
        shutil.copytree(ran / "data", tmp_path / "data")
        for file in (tmp_path / "data").rglob("*"):
            if file.stem in ("panel_2022", "panel_2023", "stocks") or file.name == SEALED:
                file.write_bytes(b"not a table")
    else:
        other = (
            other_future(open_years(panel, comes_back=True))
            if change == "other prices"
            else open_years(panel, comes_back=False)
        )
        outcome_tests.run(tmp_path, other)
    assert run(tmp_path, leaks=False) == 1
    # Nobody may load features that did not pass.
    assert not (tmp_path / "data" / "features" / CHECKSUMS).exists()
    file = Path("data") / "features" / FEATURE_FILE
    assert pl.read_parquet(tmp_path / file).equals(pl.read_parquet(ran / file))


def test_an_old_or_missing_copy_is_refused(ran: Path, tmp_path: Path) -> None:
    with pytest.raises(command.CopyError):
        command.check_copy(tmp_path, tmp_path / "open", RULES)
    shutil.copytree(ran / "data", tmp_path / "data")
    data, copy = tmp_path / "data", tmp_path / "data" / "open_until_2021"
    command.check_copy(data, copy, RULES)
    file = copy / "panel" / "panel_2020.parquet"
    pl.read_parquet(file).head(100).write_parquet(file)
    with pytest.raises(command.CopyError):
        command.check_copy(data, copy, RULES)


def test_a_copy_with_a_sealed_file_or_a_later_year_is_refused(ran: Path, tmp_path: Path) -> None:
    for name in (f"jumps/{SEALED}", "panel/panel_2022.parquet"):
        data = tmp_path / name.replace("/", "_")
        shutil.copytree(ran / "data", data)
        source = data / name
        shutil.copyfile(source, data / "open_until_2021" / name)
        with pytest.raises(command.CopyError):
            command.check_copy(data, data / "open_until_2021", RULES)


def test_every_failed_check_fails_the_gate(ran: Path) -> None:
    good: command.Found = SEEN["good"]
    assert all(ok for ok, _ in command.gate_lines(good))
    change = ("A", 1, "raw_price")
    bad_test = replace(good.leaks[0], changed=[change])
    ring = replace(good.alarm[0], rings=True)
    explained = replace(good, alarm=[ring], alarm_explained={ring.name: "a reason"})
    assert all(ok for ok, _ in command.gate_lines(explained))
    for broken in (
        replace(good, leaks=[bad_test, *good.leaks[1:]]),
        replace(good, leaks=[*good.leaks[:-1], replace(good.leaks[-1], jumps=1)]),
        replace(good, leaks=good.leaks[:-1]),
        replace(good, raw=replace(good.raw, changed=[change])),
        replace(good, raw=replace(good.raw, days=1)),
        replace(good, raw=replace(good.raw, jumps=0)),
        replace(good, alarm=[ring], alarm_explained={ring.name: " "}),
        replace(good, second_changed=[change]),
        replace(good, second_jumps=1),
        replace(good, builds={"a": True, "b": False}),
        replace(good, builds={}),
        replace(good, feature_columns=[*good.feature_columns, "future_crashed"]),
        replace(good, last_date=good.sealed_from),
        replace(good, plan={**good.plan, "committed": "2099-01-01T00:00:00+05:30"}),
        replace(good, labels_match=False),
        replace(good, alarm=[ring, *good.alarm[1:]], alarm_explained={}),
        replace(good, control=replace(good.control, rings=False)),
    ):
        assert not all(ok for ok, _ in command.gate_lines(broken))


def test_a_year_is_printed_without_a_comma() -> None:
    text = command.year_rows([{"year": 2012, "jumps": 1640, "raw_price": 45.0}])
    assert "| 2012 | 1,640 | 45 |" in text


def test_the_report_never_says_no_leak_when_there_is_one(ran: Path) -> None:
    rows = pl.read_parquet(ran / "data" / "features" / FEATURE_FILE)
    settings = load_data_config(CONFIG_PATH).features
    facts, pairs = command.describe(rows, RULES, settings)
    facts |= {"short_past": 1, "years": [], "errors_before": {"rights": 0}}
    good: command.Found = SEEN["good"]
    bad = replace(good.leaks[0], changed=[("A", 1, "raw_price")] * 1500)
    for found, clean in (
        (good, True),
        (replace(good, leaks=[bad, *good.leaks[1:]]), False),
        (replace(good, raw=bad), False),
        (replace(good, leaks=[]), False),
    ):
        text = command.build_report(found, facts, pairs, RULES, settings)
        assert ("No leak found" in text) == clean


def test_the_alarm_uses_train_only(ran: Path) -> None:
    data = load_training(ran / "data" / "features", "future_crashed", NAMES, "train")
    for line in SEEN["good"].alarm:
        assert line.jumps == data.inputs.height - data.inputs[line.name].null_count()
