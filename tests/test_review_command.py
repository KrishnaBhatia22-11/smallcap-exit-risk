"""Run the review checks on made-up data, and check that the gate sees every kind of damage."""

import json
from copy import deepcopy
from pathlib import Path
from statistics import mean
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.cli import app
from exitrisk.ingest.download import load_data_config
from exitrisk.reporting import review_checks as command
from tests import test_feature_command as feature_tests
from tests import test_outcome_command as outcome_tests
from tests.study_files import made_up_panel
from tests.test_outcome_command import open_years, other_future


def run(folder: Path) -> tuple[int, dict[str, Any]]:
    """Run the command in a folder that already has outcomes and features."""
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda _: plan)
    settings = load_data_config(command.CONFIG_PATH)
    small = settings.outcomes.model_copy(update={"resamples": 200})
    patch.setattr(
        command, "load_data_config", lambda _: settings.model_copy(update={"outcomes": small})
    )
    for name in ("REPORT", "NUMBERS", "FIRST_RUN", "OLD", "CASES", "MANUAL"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    done = CliRunner().invoke(app, ["review-checks", "--data-dir", str(folder / "data")])
    patch.undo()
    assert done.exception is None or isinstance(done.exception, SystemExit), done.exception
    found = json.loads((folder / command.NUMBERS.name).read_text(encoding="utf-8"))
    return done.exit_code, found


def made_up(folder: Path, panel: pl.DataFrame) -> Path:
    """Outcomes and features of a made-up dataset. Some stocks are in BE."""
    outcome_tests.run(folder, panel)
    feature_tests.run(folder, leaks=False)
    # The command refuses features that did not pass. Here only the leak tests are missing.
    from exitrisk.models.inputs import write_checksums

    write_checksums(folder / "data" / "features")
    return folder


def with_series(panel: pl.DataFrame) -> pl.DataFrame:
    """A third of the stocks is in BE."""
    number = pl.col("stock_id").str.extract(r"(\d+)$").cast(pl.Int64)
    return panel.with_columns(
        series=pl.when("traded").then(
            pl.when(number % 3 == 0).then(pl.lit("BE")).otherwise(pl.lit("EQ"))
        )
    )


@pytest.fixture(scope="module")
def panel() -> pl.DataFrame:
    return with_series(made_up_panel(seed=7, wild=30))


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory, panel: pl.DataFrame) -> Path:
    return made_up(tmp_path_factory.mktemp("review"), open_years(panel, comes_back=True))


@pytest.fixture(scope="module")
def ran(folder: Path) -> tuple[int, dict[str, Any]]:
    return run(folder)


def test_the_gate_passes_and_the_report_is_complete(
    folder: Path, ran: tuple[int, dict[str, Any]]
) -> None:
    code, found = ran
    assert [text for ok, text in command.gate_lines(found) if not ok] == []
    assert code == 0
    text = (folder / "phase5b_checks.md").read_text(encoding="utf-8")
    assert "Gate: **PASSED**" in text
    assert "**Added later.**" in text
    assert "None" not in text
    assert found["proof"]["second"]["compared"] > 1000


def test_every_gate_line_can_fail(ran: tuple[int, dict[str, Any]]) -> None:
    damage: list[tuple[str, Any]] = [
        ("plan", {"commit": "d" * 40, "committed": "2090-01-01T00:00:00+05:30"}),
        ("old_results_same", False),
        ("swings_same", False),
        ("second", {"compared": 5, "differences": 1}),
        ("second", {"compared": 0, "differences": 0}),
        ("twice_same", False),
        ("changed_labels", ["a.png"]),
        ("last_date", "2022-01-01"),
    ]
    for name, value in damage:
        found = deepcopy(ran[1])
        found["proof"][name] = value
        assert sum(not ok for ok, _ in command.gate_lines(found)) == 1, name


def test_the_rates_come_out_of_the_saved_windows(
    folder: Path, ran: tuple[int, dict[str, Any]], panel: pl.DataFrame
) -> None:
    """The EQ comparison and the Covid one in plain arithmetic, from the saved rows."""
    series = {(s, d): n for s, d, n in panel.select("stock_id", "day", "series").iter_rows()}
    saved = folder / "data" / "outcomes"
    jumps = pl.read_parquet(saved / "jump_outcomes.parquet").rows(named=True)
    matches: dict[Any, list[Any]] = {}
    for row in pl.read_parquet(saved / "match_outcomes.parquet").rows(named=True):
        matches.setdefault((row["jump_stock_id"], row["day"]), []).append(row)

    def counts(row: dict[str, Any], group: bool) -> bool:
        good = row["future_status"] == "complete" and not (
            row["future_other_action"] or row["future_demerger"] or row["future_price_break"]
        )
        early = str(row["date"]) < "2014-07-01"
        main = not early and row["last_raw_close"] >= 10 and not row["future_weekly"]
        return good and (main or not group)

    pairs = []
    for row in jumps:
        own = (row["stock_id"], row["day"])
        others = [
            float(m["future_trapped"])
            for m in matches.get(own, [])
            if counts(m, True) and series[m["stock_id"], m["day"]] == "EQ"
        ]
        if counts(row, True) and series[own] == "EQ" and others:
            pairs.append((float(row["future_trapped"]), mean(others)))
    line = ran[1]["both_plain"]["together"]
    assert line["jumps"] == len(pairs) > 20
    assert line["difference"] == pytest.approx(mean(a - b for a, b in pairs))

    days = {row["day"]: str(row["date"]) for row in panel.select("day", "date").rows(named=True)}
    left = [
        row
        for row in jumps
        if counts(row, False)
        and days[row["future_window_end"]] >= "2020-02-01"
        and days[row["future_entry_day"]] <= "2020-04-30"
    ]
    assert ran[1]["covid"]["left_out"] == len(left) > 0
    every = sum(counts(row, False) for row in jumps)
    assert ran[1]["covid"]["crash"]["together"]["all_jumps"] == every - len(left)


def test_narrow_and_wide_traps_add_up_to_all_traps(ran: tuple[int, dict[str, Any]]) -> None:
    found = ran[1]
    whole = found["main"]["trapped"]["together"]["all_bad"]
    parts = [found[name]["together"]["all_bad"] for name in ("narrow", "wide")]
    assert sum(parts) == whole > 0
    levels = found["levels"][0]
    assert levels["2%"] + levels["5%"] == parts[0]
    assert sum(r["bad"] for r in found["series"] if r["side"] == "jumps") == whole


def test_a_lower_line_is_reached_at_least_as_often(ran: tuple[int, dict[str, Any]]) -> None:
    for key in (False, True):
        rows = {
            s["line"]: s["together"]["all_bad"] for s in ran[1]["stuck"] if s["until_sale"] is key
        }
        assert rows[0.09] >= rows[0.10] >= rows[0.18] >= rows[0.20]
    for line in (2.0, 3.0):
        plain, highest = (s["together"]["all_bad"] for s in ran[1]["scores"] if s["line"] == line)
        assert highest >= plain


def test_a_changed_label_is_seen(folder: Path, tmp_path: Path) -> None:
    path = folder / "phase4_manual_check.csv"
    lines = pl.read_csv(path).rows(named=True)
    assert command.changed_labels(lines, path) == []
    notes = [{**row, "my_result": "ok", "code_commit": "other"} for row in lines]
    assert command.changed_labels(notes, path) == []
    assert command.changed_labels(lines[1:], path) == ["the number of cases"]
    for name in ("crash_date", "exit_gap", "kind", "can_sell"):
        other = [{**row} for row in lines]
        other[0][name] = "2001-01-01"
        assert command.changed_labels(other, path) == [lines[0]["chart"]], name


def test_nothing_after_2021_changes_a_check(
    folder: Path, panel: pl.DataFrame, ran: tuple[int, dict[str, Any]], tmp_path: Path
) -> None:
    other = made_up(tmp_path, other_future(open_years(panel, comes_back=False)))
    found = run(other)[1]
    for name in found:
        if name != "proof":
            assert found[name] == ran[1][name], name


def test_what_the_new_measures_add(ran: tuple[int, dict[str, Any]]) -> None:
    """Lost and trapped plus lost and not trapped is all. The same for the score and crashes."""
    found = ran[1]
    stuck = {(s["line"], s["until_sale"]): s["together"]["all_bad"] for s in found["stuck"]}
    for line in found["stuck_apart"]:
        both = line["jumps_trapped_too"] + line["only"]["together"]["all_bad"]
        assert both == line["jumps"] == stuck[line["line"], False]
        assert 0 <= line["matches_trapped_too"] <= line["matches"]
    scores = {(s["line"], s["highest"]): s["together"]["all_bad"] for s in found["scores"]}
    for line in found["scores_apart"]:
        assert line["jumps_crashed_too"] + line["only"]["together"]["all_bad"] == line["jumps"]
        assert line["jumps"] == scores[line["line"], False]


def test_every_guess_of_the_plan_is_in_the_report(folder: Path) -> None:
    guesses = load_data_config(command.CONFIG_PATH).review_checks.guesses
    text = (folder / "phase5b_checks.md").read_text(encoding="utf-8")
    table = text.split("## 8. Our guesses")[1].strip().splitlines()
    assert len(table) - 2 == len(guesses) == 8
