"""Run the outcome command on made-up data, and try to let the sealed years leak into it."""

import ast
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.checks.provenance import UncommittedCodeError
from exitrisk.cli import app
from exitrisk.ingest.download import load_data_config
from exitrisk.jumps.build import SEALED, build_jumps
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import jumps_in
from exitrisk.outcomes import build
from exitrisk.outcomes.windows import FUTURE
from exitrisk.proofs.fake_jumps import ordinary_stocks
from exitrisk.reporting import outcomes as command
from tests.helpers import RULES
from tests.study_files import made_up_panel, write_dataset

CUT = date(2021, 12, 31)
SEEN: dict[str, Any] = {}


def open_years(panel: pl.DataFrame, comes_back: bool) -> pl.DataFrame:
    """One stock is silent over the end of 2021, and trades again in 2022 or never."""
    gone = (pl.col("stock_id") == "RISER05") & (pl.col("date") > date(2021, 9, 30))
    last = panel.filter(~gone & (pl.col("stock_id") == "RISER05") & pl.col("traded"))["day"].max()
    after = (pl.col("stock_id") == "RISER05") & (pl.col("day") > last)
    if not comes_back:
        return panel.filter(~after)
    silent = after & (pl.col("date") < date(2022, 2, 1))
    price = panel.filter((pl.col("stock_id") == "RISER05") & (pl.col("day") == last))
    return panel.with_columns(
        traded=pl.when(silent).then(False).otherwise("traded"),
        **{
            name: pl.when(silent).then(pl.lit(price[name][0])).otherwise(name)
            for name in ("adj_close", "last_raw_close")
        },
        **{
            name: pl.when(silent).then(None).otherwise(name)
            for name in ("high", "low", "close", "prev_close", "turnover", "adj_factor_cumulative")
        },
    )


def other_future(panel: pl.DataFrame) -> pl.DataFrame:
    """The same stocks with completely different prices from 2022 on."""
    later = pl.col("date") > CUT
    names = ["high", "low", "close", "prev_close", "adj_close", "last_raw_close"]
    return panel.with_columns(
        *(pl.when(later).then(pl.col(name) * 0.1).otherwise(name).alias(name) for name in names)
    )


def run(folder: Path, panel: pl.DataFrame, jumps_from: Path | None = None) -> Path:
    """Write the data, find the jumps, and run the command in this folder."""
    write_dataset(folder / "data", panel)
    metadata = {"code_commit": "c" * 40, "rules_version": RULES.version}
    build_jumps(folder / "data", folder / "data" / "jumps", RULES, metadata)
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda: plan)
    settings = load_data_config(command.CONFIG_PATH)
    quick = settings.outcomes.range_check.model_copy(update={"worlds": 20, "resamples": 100})
    small = settings.outcomes.model_copy(
        update={"resamples": 200, "fake_sets": 2, "range_check": quick, "second_range_gap": 1.0}
    )
    patch.setattr(
        command, "load_data_config", lambda _: settings.model_copy(update={"outcomes": small})
    )
    for name in ("REPORT", "NUMBERS", "CHARTS", "CASES", "MANUAL", "FIRST_RUN"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    gate = command.gate_lines

    def watch(results: dict[str, Any], checks: command.Checks, limits: Any) -> Any:  # noqa: ANN401
        SEEN.update(results=results, checks=checks, settings=limits)
        return gate(results, checks, limits)

    patch.setattr(command, "gate_lines", watch)
    done = CliRunner().invoke(app, ["outcomes", "--data-dir", str(folder / "data")])
    patch.undo()
    assert done.exception is None or isinstance(done.exception, SystemExit), done.exception
    (folder / "output.txt").write_text(done.output, encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def panel() -> pl.DataFrame:
    return made_up_panel(seed=7, wild=30)


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory, panel: pl.DataFrame) -> Path:
    return run(tmp_path_factory.mktemp("outcomes"), open_years(panel, comes_back=True))


@pytest.fixture(scope="module")
def numbers(ran: Path) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((ran / "phase4_results.json").read_text(encoding="utf-8"))
    return found


def test_the_gate_is_about_correctness_and_every_line_is_checked(ran: Path) -> None:
    results, settings = SEEN["results"], SEEN["settings"]
    ranges = [replace(line, held=0.90) for line in SEEN["checks"].ranges]
    checks = replace(SEEN["checks"], ranges=ranges)

    def answers(other: command.Checks, **changed: object) -> list[bool]:
        return [ok for _, ok in command.gate_lines({**results, **changed}, other, settings)]

    assert answers(checks) == [True] * 7
    one = replace(checks.jumps, differences={**checks.jumps.differences, "trapped": 1})
    two = replace(checks.matches, differences={**checks.matches.differences, "crashed": 1})
    path = {**results["path"], "together": {**results["path"]["together"], "in_main_rates": 0}}
    main = {**results["main"], "together": {**results["main"]["together"], "difference": 0.5}}
    early = {**checks.first, "started_utc": "2019-01-01T00:00:00+00:00"}
    for place, found in (
        (0, answers(replace(checks, first=early))),
        (1, answers(checks, path=path)),
        (2, answers(replace(checks, jumps=one))),
        (2, answers(replace(checks, matches=two))),
        (3, answers(checks, main=main)),
        (4, answers(replace(checks, builds={**checks.builds, "results.json": False}))),
        (4, answers(replace(checks, builds={}))),
        (5, answers(replace(checks, ranges=[*ranges[1:], replace(ranges[0], held=0.899)]))),
        (6, answers(replace(checks, last_date=date(2022, 1, 1)))),
        (6, answers(replace(checks, sealed_copied=True))),
    ):
        assert found == [number != place for number in range(7)], place


def test_the_report_is_complete(ran: Path) -> None:
    text = (ran / "phase4_outcomes.md").read_text(encoding="utf-8")
    for bad in ("{", "None", "nan", "inf "):
        assert bad not in text, bad
    for number in range(1, 15):
        assert f"\n## {number}. " in text
    for words in (
        "does not show that a jump *causes* a crash",
        "does not show that anybody manipulated a stock",
        "never means that a stock was manipulated",
        "The owner has not checked them yet",
    ):
        assert words in text
    assert text.count("c" * 40) == 2
    charts = sorted(file.name for file in (ran / "phase4_charts").iterdir())
    assert len(charts) == 5
    assert all(name in text for name in charts)


def test_the_earlier_group_has_counts_and_never_a_rate(ran: Path, numbers: dict[str, Any]) -> None:
    earlier = numbers["trapped_counts"]["earlier"]
    assert all(isinstance(value, int) for side in earlier.values() for value in side.values())
    exits = numbers["exit_earlier_counts"]
    assert all(isinstance(value, int) for side in exits.values() for value in side.values())
    assert set(numbers["exit"]) == {"main", "cheap"}
    text = (ran / "phase4_results.json").read_text(encoding="utf-8")
    assert "trapped_rate" not in text
    for name in numbers["breakdowns"]:
        assert name != "trapped_by_group"


def test_every_row_is_saved_and_marked_as_future(ran: Path, numbers: dict[str, Any]) -> None:
    folder = ran / "data" / "outcomes"
    jumps = pl.read_parquet(folder / "jump_outcomes.parquet")
    matches = pl.read_parquet(folder / "match_outcomes.parquet")
    known = set(pl.read_parquet(ran / "data" / "jumps" / "jumps.parquet").columns)
    assert jumps.height == numbers["path"]["together"]["jumps"]
    assert matches.height == numbers["match_path"]["matches"]
    assert all(name in known or name.startswith(FUTURE) for name in jumps.columns)
    for name in ("jump_outcomes", "match_outcomes"):
        metadata = pl.read_parquet_metadata(folder / f"{name}.parquet")
        assert metadata["code_commit"] == "c" * 40
        assert "may never be a feature" in metadata[build.WARNING]
    used = (jumps[FUTURE + "status"] == "complete") & ~(
        jumps[FUTURE + "other_action"] | jumps[FUTURE + "demerger"] | jumps[FUTURE + "price_break"]
    )
    assert used.sum() == numbers["path"]["together"]["in_main_rates"]
    crashed = jumps.filter(used)[FUTURE + "crashed"].sum()
    assert crashed == numbers["main"]["together"]["all_bad"]


def test_the_second_program_imports_nothing_from_the_project() -> None:
    text = Path("src/exitrisk/proofs/second_outcomes.py").read_text(encoding="utf-8")
    names = [
        name
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for name in [getattr(node, "module", None) or "", *(a.name for a in node.names)]
    ]
    assert not [name for name in names if "exitrisk" in name or "polars" in name]


def test_no_feature_file_uses_a_future_column() -> None:
    for file in Path("src/exitrisk/features").rglob("*.py"):
        assert FUTURE not in file.read_text(encoding="utf-8")


@pytest.mark.parametrize("change", ["other prices", "never comes back"])
def test_nothing_after_2021_can_change_a_result(
    ran: Path, panel: pl.DataFrame, tmp_path: Path, change: str
) -> None:
    other = (
        other_future(open_years(panel, comes_back=True))
        if change == "other prices"
        else open_years(panel, comes_back=False)
    )
    again = run(tmp_path, other)
    for name in ("phase4_results.json", "phase4_manual_check.csv"):
        assert (again / name).read_bytes() == (ran / name).read_bytes(), name
    for name in ("jump_outcomes", "match_outcomes"):
        file = Path("data") / "outcomes" / f"{name}.parquet"
        assert pl.read_parquet(again / file).equals(pl.read_parquet(ran / file)), name


def test_the_copy_ends_with_2021_and_holds_no_secret(ran: Path) -> None:
    copy = ran / "data" / "open_until_2021"
    files = {file.name for file in copy.rglob("*") if file.is_file()}
    assert "panel_2021.parquet" in files
    assert not files & {"panel_2022.parquet", "panel_2023.parquet", SEALED, "stocks.parquet"}
    for name in ("calendar", "events", "doubtful_days"):
        assert pl.read_parquet(copy / f"{name}.parquet")["date"].max() <= CUT  # type: ignore[operator]
    assert build.last_date_used(copy) <= CUT
    text = "".join(
        (ran / name).read_text(encoding="utf-8")
        for name in ("phase4_outcomes.md", "phase4_manual_check.csv", "output.txt")
    )
    assert "2022-01-0" in text  # The start of the sealed part may be named ...
    assert "2022-02" not in text and "2023-" not in text  # ... and no later day.


def test_the_second_build_is_deleted_and_the_owners_file_is_kept(ran: Path) -> None:
    assert not (ran / "data" / "outcomes_again").exists()
    assert "my_notes" in (ran / "phase4_manual_check.csv").read_text(encoding="utf-8")
    assert command.write_manual([], ran / "phase4_manual_check.csv").startswith("kept")


def test_jump_files_of_other_rules_are_refused(ran: Path, tmp_path: Path) -> None:
    source = ran / "data" / "jumps"
    for name in ("jumps", "dropped_jumps", "matches"):
        rows = pl.read_parquet(source / f"{name}.parquet")
        rows.write_parquet(tmp_path / f"{name}.parquet", metadata={"rules_version": RULES.version})
    build.check_jump_files(tmp_path, RULES)
    rows.write_parquet(tmp_path / "matches.parquet", metadata={"rules_version": "1.0.0"})
    with pytest.raises(build.OtherRulesError, match=r"made with rules 1\.0\.0"):
        build.check_jump_files(tmp_path, RULES)
    rows.write_parquet(tmp_path / "matches.parquet")
    with pytest.raises(build.OtherRulesError, match="made with rules None"):
        build.check_jump_files(tmp_path, RULES)


def test_the_copy_itself_is_refused_if_other_rules_made_it(ran: Path, tmp_path: Path) -> None:
    source = ran / "data" / "open_until_2021"
    build.load_open(source, RULES)
    for file in ("jumps/matches.parquet", "events.parquet"):
        folder = tmp_path / Path(file).stem
        shutil.copytree(source, folder)
        pl.read_parquet(folder / file).write_parquet(folder / file)  # The mark is lost.
        with pytest.raises(ValueError, match="rules"):
            build.load_open(folder, RULES)


def test_another_line_of_the_jump_gives_other_jumps_and_other_matches(ran: Path) -> None:
    data = build.load_open(ran / "data" / "open_until_2021", RULES)
    low, high = (build.jump_list(data, RULES, line) for line in (0.4, 0.75))
    assert low.jumps["excess_return"].min() < 0.5  # type: ignore[operator]
    assert high.jumps["excess_return"].min() >= 0.75 - 1e-9  # type: ignore[operator]
    for line, found in ((0.4, low), (0.75, high)):
        expected = find_matches(data.table, jumps_in(data.table, RULES, line), RULES, line)
        keys = ["stock_id", "day"]
        kept = expected.join(found.jumps.select(keys), on=keys, how="semi")
        assert found.matches.equals(kept.sort("day", "stock_id", "rank"))


def test_a_changed_jump_list_is_refused(ran: Path, tmp_path: Path) -> None:
    source = ran / "data" / "jumps"
    jumps, matches = (pl.read_parquet(source / f"{n}.parquet") for n in ("jumps", "matches"))
    found = build.JumpList(jumps, jumps, matches)
    build.check_saved_list(source, found)
    for broken in (
        build.JumpList(jumps[1:], jumps, matches),
        build.JumpList(jumps, jumps, matches[1:]),
    ):
        with pytest.raises(build.OtherRulesError, match="not what the rules give"):
            build.check_saved_list(source, broken)


def test_the_command_stops_if_the_saved_list_is_not_today_s(ran: Path, tmp_path: Path) -> None:
    shutil.copytree(ran / "data", tmp_path / "data")
    file = tmp_path / "data" / "jumps" / "jumps.parquet"
    metadata = {"rules_version": RULES.version}
    pl.read_parquet(file)[1:].write_parquet(file, metadata=metadata)
    with pytest.raises(build.OtherRulesError, match="not what the rules give"):
        command.build_once(
            tmp_path / "data", tmp_path / "copy", tmp_path / "out", RULES, SEEN["settings"], {}
        )


def test_builds_are_compared_file_by_file() -> None:
    assert command.same_files({"a": "1", "b": "2"}, {"a": "1", "b": "3", "c": "4"}) == {
        "a": True,
        "b": False,
        "c": False,
    }
    assert command.same_files({"a": "1"}, {}) == {"a": False}


def test_both_ends_of_the_second_range_must_be_near(ran: Path) -> None:
    results, checks = SEEN["results"], SEEN["checks"]
    near = SEEN["settings"].model_copy(update={"second_range_gap": 0.005})
    low, high = results["main"]["together"]["difference_range"]
    for ends, good in (
        ((low, high), True),
        ((low + 0.01, high), False),
        ((low, high - 0.01), False),
    ):
        second = {**checks.second["main"], "low": ends[0], "high": ends[1]}
        changed = replace(checks, second={**checks.second, "main": second})
        assert command.second_agrees(results, changed, "main", near) is good


def test_each_result_uses_its_own_outcome(ran: Path, numbers: dict[str, Any]) -> None:
    folder = ran / "data" / "outcomes"
    bad = pl.any_horizontal(FUTURE + name for name in ("other_action", "demerger", "price_break"))
    inside = (pl.col(FUTURE + "status") == "complete") & ~bad
    jumps = pl.read_parquet(folder / "jump_outcomes.parquet").filter(inside)
    busy = jumps.filter(pl.col("heavy_3x"))
    assert numbers["heavy_crash"]["together"]["with_bad"] == busy[FUTURE + "crashed"].sum()
    daily = busy.filter(~pl.col(FUTURE + "weekly") & (pl.col("result_group") == "main"))
    assert numbers["heavy_trapped"]["together"]["with_bad"] == daily[FUTURE + "trapped"].sum()
    keys = jumps.select("day", jump_stock_id="stock_id")
    matches = (
        pl.read_parquet(folder / "match_outcomes.parquet")
        .join(keys, on=["jump_stock_id", "day"], how="semi")
        .filter(inside)
    )
    counts = numbers["trapped_counts"]
    assert sum(counts[g]["matches"]["windows"] for g in counts) == matches.height
    assert sum(counts[g]["jumps"]["windows"] for g in counts) == jumps.height


def test_fake_jumps_are_ordinary_stocks_and_change_from_set_to_set(
    ran: Path, numbers: dict[str, Any]
) -> None:
    sets = numbers["fakes"]["sets"]
    assert all(line["fakes"] <= numbers["main"]["together"]["jumps"] for line in sets)
    assert sets[0]["crash"] != sets[1]["crash"] or sets[0]["trapped"] != sets[1]["trapped"]
    data = build.load_open(ran / "data" / "open_until_2021", RULES)
    found = build.jump_list(data, RULES, RULES.jump.excess_threshold)
    jumped = found.every_jump.select("stock_id", "day").rows()
    for day, names in ordinary_stocks(data, found, RULES).items():
        recent = {s for s, d in jumped if day - RULES.comparison.no_jump_days <= d <= day}
        assert not recent & set(names)


def test_the_plan_must_be_in_git_and_older_than_the_first_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = {"status": " M docs/analysis_plan_phase4.md", "log": ""}
    monkeypatch.setattr(command, "git", lambda *words: answers[words[0]])
    with pytest.raises(command.PlanError, match="not committed"):
        command.plan_commit()
    answers["status"] = ""
    with pytest.raises(command.PlanError, match="not in Git"):
        command.plan_commit()
    answers["log"] = "abc 2027-01-01T05:30:00+05:30"
    plan = command.plan_commit()
    assert command.plan_came_first(plan, {"started_utc": "2027-01-01T00:00:00+00:00"})
    assert not command.plan_came_first(plan, {"started_utc": "2026-12-31T23:59:59+00:00"})


def test_uncommitted_code_stops_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> str:
        raise UncommittedCodeError("commit the method")

    monkeypatch.setattr(command, "committed_version", refuse)
    done = CliRunner().invoke(app, ["outcomes", "--data-dir", "nowhere"])
    assert isinstance(done.exception, UncommittedCodeError)


def test_the_command_line_does_not_load_outcome_code_by_itself() -> None:
    # The gate of `exitrisk jumps` fails if any outcome code is loaded.
    code = (
        "import sys, exitrisk.cli; "
        "print([m for m in sys.modules if m.startswith(('exitrisk.outcomes','exitrisk.evaluate'))])"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


def test_the_words_for_signs_and_guesses(numbers: dict[str, Any]) -> None:
    settings = SEEN["settings"]
    rows = command.guess_rows(numbers, settings)
    assert len(rows) == len(settings.old_guesses) + len(settings.new_guesses)
    assert {row["our guess was"] for row in rows} <= {"right", "too high", "too low", "[X]"}
    signs = {row["claim"]: row["sign went off"] for row in command.wrong_signs(numbers, settings)}
    assert len(signs) == 10
    fakes = {**numbers["fakes"], "biased": True}
    again = command.wrong_signs({**numbers, "fakes": fakes}, settings)
    assert {row["claim"]: row["sign went off"] for row in again}["the comparison is fair"] == (
        "**YES**"
    )
    warned = command.summary({**numbers, "fakes": fakes})
    assert warned.startswith("**WARNING")
