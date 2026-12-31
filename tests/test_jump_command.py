"""Run the whole command on made-up data, and read what it writes."""

import csv
from dataclasses import replace
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.cli import app
from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings, load_data_config
from exitrisk.jumps.build import SEALED, OpenResult
from exitrisk.jumps.seal import read_sealed
from exitrisk.reporting import jumps as command
from tests.study_files import made_up_panel, write_dataset

SEEN: dict[str, Any] = {}


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("command")
    write_dataset(folder / "data", made_up_panel(seed=7, wild=30))
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    patch.setattr(command, "outcome_modules", list)
    settings = load_data_config(command.CONFIG_PATH)
    few = settings.model_copy(
        update={"jumps": settings.jumps.model_copy(update={"future_samples": 3})}
    )
    patch.setattr(command, "load_data_config", lambda _: few)
    write_report = command.build_report

    def watch(
        found: command.Findings,
        result: OpenResult,
        rules: Definitions,
        checks: JumpCheckSettings,
    ) -> str:
        SEEN.update(found=found, result=result, rules=rules, settings=checks)
        return write_report(found, result, rules, checks)

    patch.setattr(command, "build_report", watch)
    for name in ("REPORT", "CHARTS", "MANUAL", "FIRST_RUN"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    done = CliRunner().invoke(app, ["jumps", "--data-dir", str(folder / "data")])
    (folder / "output.txt").write_text(done.output, encoding="utf-8")
    patch.undo()
    # The made-up data is too small for the gate, and the command must say so.
    assert done.exit_code == 1, done.output
    assert "the gate is NOT passed" in done.output
    return folder


def test_the_report_has_every_part_and_no_unfilled_name(ran: Path) -> None:
    text = (ran / "phase3_jumps.md").read_text(encoding="utf-8")
    assert "{" not in text
    assert "None" not in text
    assert "nan" not in text
    for part in (
        "Summary",
        "guesses",
        "Gate",
        "second method",
        "future test",
        "Price limits",
        "added after",
    ):
        assert part in text
    assert text.count("c" * 40) == 2
    assert "- yes: the second method agrees" in text
    assert "- yes: the future test passes" in text
    assert "- yes: two builds are identical" in text
    assert "- **NO**: at least 300" in text


def test_nothing_about_the_test_period_is_shown_except_counts(ran: Path) -> None:
    sealed = read_sealed(
        ran / "data" / "jumps" / SEALED, ran / "log.md", unseal=True, reason="made-up data"
    )
    assert sealed.height
    names = ["phase3_jumps.md", "output.txt", "phase3_manual_check.csv"]
    text = "".join((ran / name).read_text(encoding="utf-8") for name in names)
    text += " ".join(file.name for file in (ran / "phase3_charts").iterdir())
    assert "2023-" not in text
    # 2022-01-01 is the start of the test period and may be named. No jump day may.
    assert not [str(day) for day in sealed["date"].unique() if str(day) in text]


def test_the_second_build_is_deleted(ran: Path) -> None:
    assert not (ran / "data" / "jumps_again").exists()


def test_the_owner_gets_ten_train_jumps_and_ten_charts(ran: Path) -> None:
    with (ran / "phase3_manual_check.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len(list((ran / "phase3_charts").glob("*.png"))) == 10
    assert list(rows[0]) == [
        "symbol",
        "start_date",
        "jump_date",
        "stock_return",
        "market_return",
        "excess_return",
        "reason_to_doubt",
        "my_result",
        "my_notes",
    ]
    assert all(row["jump_date"] < "2020" and row["reason_to_doubt"] for row in rows)
    assert {row["my_result"] + row["my_notes"] for row in rows} == {""}


def test_the_owners_list_is_never_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "mine.csv"
    path.write_text("my notes", encoding="utf-8")
    settings = load_data_config(command.CONFIG_PATH).jumps
    assert command.write_manual(pl.DataFrame(), settings, path).startswith("kept")
    assert path.read_text(encoding="utf-8") == "my notes"


def test_the_gate_fails_if_outcome_code_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    # The tests themselves load outcome code, so the check must see it here.
    import exitrisk.outcomes.jump  # noqa: F401

    assert "exitrisk.outcomes.jump" in command.outcome_modules()


def test_loaded_outcome_code_closes_the_gate(ran: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def answer() -> bool:
        lines = dict(command.gate_lines(SEEN["found"], SEEN["settings"]))
        return lines["no code for outcomes was loaded"]

    monkeypatch.setattr(command, "outcome_modules", list)
    assert answer()
    monkeypatch.setattr(command, "outcome_modules", lambda: ["exitrisk.outcomes"])
    assert not answer()


def test_a_missing_or_failed_check_closes_the_gate(ran: Path) -> None:
    found, settings = SEEN["found"], SEEN["settings"]
    failed = replace(found.future, changed=[("A", 1)])
    for change in ({"future": None}, {"future": failed}, {"builds_match": False}):
        lines = command.gate_lines(replace(found, **change), settings)
        good = command.gate_lines(found, settings)
        assert sum(ok for _, ok in good) - sum(ok for _, ok in lines) == 1, change


def test_a_warning_goes_off_only_above_its_limit(ran: Path) -> None:
    found, settings = SEEN["found"], SEEN["settings"]
    share = found.spread.busiest_share
    for limit, word in ((share - 0.01, "WARNING"), (share, "fine"), (share + 0.01, "fine")):
        changed = settings.model_copy(update={"distrust": {"busiest_months": limit}})
        assert command.distrust_table(found, changed)["result"].to_list() == [word]


def test_the_sensitivity_count_at_the_real_threshold_is_the_jump_list(ran: Path) -> None:
    counts = dict(SEEN["found"].sensitivity.iter_rows())
    assert counts["0.50"] == SEEN["result"].jumps.height
    assert SEEN["result"].dropped.height > 0
    assert counts["0.40"] >= counts["0.50"] >= counts["0.75"]


@pytest.mark.parametrize(
    ("low", "high", "word"), [(0, 0, "right"), (1, 5, "too high"), (-5, -1, "too low")]
)
def test_a_guess_is_judged_from_both_sides(ran: Path, low: int, high: int, word: str) -> None:
    found, settings = SEEN["found"], SEEN["settings"]
    count = found.spread.stocks
    guesses = {**settings.guesses, "open_stocks": (count + low, count + high)}
    text = command.guess_table(
        found, SEEN["rules"], settings.model_copy(update={"guesses": guesses})
    )
    line = next(line for line in text.splitlines() if "different stocks" in line)
    assert line.rstrip(" |").endswith(f"| {word}")
