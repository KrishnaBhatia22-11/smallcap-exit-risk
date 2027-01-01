"""Run the rule command on made-up jumps: first train only, then the one look at tune."""

import json
import random
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.cli import app
from exitrisk.features.catalog import KEYS, NAMES
from exitrisk.ingest.download import CONFIG_PATH, load_data_config
from exitrisk.models.inputs import FEATURE_FILE, LABEL_FILE, write_checksums
from exitrisk.models.rule import NEEDS, Jump
from exitrisk.reporting import rule as command
from exitrisk.reporting import rule_study
from exitrisk.reporting.features import COPY
from tests.helpers import weekdays
from tests.test_rule import made_up_jumps

FROZEN_COMMIT = {"commit": "e" * 40, "committed": "2020-01-02T00:00:00+05:30"}


def write_data(folder: Path, seed: int = 1, other_tune: bool = False) -> None:
    """Features, labels and a calendar for 2012 to September 2021."""
    days = weekdays(2610, date(2012, 1, 2))
    number = {day: place for place, day in enumerate(days)}
    source, rows, labels = random.Random(seed), [], []
    for jump in made_up_jumps(seed, range(2012, 2022), 60):
        when = jump.date
        while when not in number:
            when += timedelta(days=1)
        if when > date(2021, 9, 30):
            continue
        tune = when.year >= 2020
        facts: dict[str, Any] = {name: source.random() for name in NAMES} | dict(jump.facts)
        facts |= {"old_rise": False, "trade_to_trade": False}
        bad = source.random() < 0.5 if tune and other_tune else jump.bad
        key = {"stock_id": jump.stock, "date": when, "day": number[when]}
        rows.append({**key, "period": "tune" if tune else "train", **facts})
        known = when >= date(2014, 7, 1)
        labels.append(
            {
                "stock_id": jump.stock,
                "day": number[when],
                "future_crashed": bad,
                "future_trapped": source.random() < 0.1 if known else None,
            }
        )
    features = folder / "data" / "features"
    features.mkdir(parents=True)
    pl.DataFrame(rows, infer_schema_length=None).select(*KEYS, *NAMES).write_parquet(
        features / FEATURE_FILE
    )
    table = pl.DataFrame(labels, infer_schema_length=None)
    table.write_parquet(features / LABEL_FILE, metadata={"knows_the_future": "yes"})
    write_checksums(features)
    copy = folder / "data" / COPY
    copy.mkdir()
    pl.DataFrame({"date": days, "day": range(len(days))}).write_parquet(copy / "calendar.parquet")
    periods = pl.DataFrame(rows, infer_schema_length=None).select("stock_id", "day", "period")
    both = table.join(periods, on=["stock_id", "day"])
    counts = {
        outcome: {
            f"{period}_{what}": int(value or 0)
            for period in ("train", "tune")
            for what, value in (
                ("jumps", both.filter(pl.col("period") == period)[name].count()),
                ("bad", both.filter(pl.col("period") == period)[name].sum()),
            )
        }
        for outcome, name in rule_study.ANSWERS.items()
    }
    (folder / "phase4_results.json").write_text(json.dumps({"model": counts}), encoding="utf-8")


def run(folder: Path, frozen: dict[str, str] | None = None) -> tuple[int, str]:
    """Run the command in this folder."""
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda _: plan)
    if frozen is not None:
        patch.setattr(command, "frozen_commit", lambda _: frozen)
    settings = load_data_config(CONFIG_PATH)
    small = settings.outcomes.model_copy(update={"resamples": 200})
    quick = settings.rule.model_copy(
        update={"shuffles": 20, "second_draws": 200, "second_range_gap": 1.0,
                "shuffle_range": (0.1, 0.3)}
    )  # fmt: skip
    changed = settings.model_copy(update={"outcomes": small, "rule": quick})
    patch.setattr(command, "load_data_config", lambda _: changed)
    for name in ("FROZEN", "REPORT", "NUMBERS", "FIRST_RUN", "LOOK", "OUTCOMES"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    done = CliRunner().invoke(app, ["rule", "--data-dir", str(folder / "data")])
    patch.undo()
    if done.exception is not None and not isinstance(done.exception, SystemExit):
        raise done.exception
    return done.exit_code, done.output


def saved(folder: Path) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((folder / "phase6_rule.json").read_text(encoding="utf-8"))
    return found


@pytest.fixture(scope="module")
def stages(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Run twice: first without a frozen rule, then with one that is in Git."""
    folder = tmp_path_factory.mktemp("rule")
    write_data(folder)
    first = run(folder)
    before = saved(folder)
    report = (folder / "phase6_rule.md").read_text(encoding="utf-8")
    looked = (folder / "phase6_tune_look.json").exists()
    second = run(folder, FROZEN_COMMIT)
    return {
        "folder": folder, "first": first, "before": before, "report": report, "looked": looked,
        "second": second, "after": saved(folder),
    }  # fmt: skip


def test_the_first_run_never_opens_tune(stages: dict[str, Any]) -> None:
    assert stages["first"][0] == 0
    assert stages["before"]["tune"] is None
    assert stages["before"]["proof"]["look"] is None
    assert not stages["looked"]
    assert "Tune was not opened yet" in stages["report"]
    assert "Commit it" in stages["first"][1]


def test_the_second_run_opens_it_and_passes(stages: dict[str, Any]) -> None:
    settings = load_data_config(CONFIG_PATH).rule.model_copy(
        update={"shuffle_range": (0.1, 0.3), "second_range_gap": 1.0}
    )
    lines = command.gate_lines(stages["after"], settings)
    assert [text for ok, text in lines if not ok] == []
    assert stages["second"][0] == 0
    assert stages["after"]["train"] == stages["before"]["train"]
    text = (stages["folder"] / "phase6_rule.md").read_text(encoding="utf-8")
    assert "Gate: **PASSED**" in text
    assert "None" not in text
    assert stages["after"]["proof"]["second"]["compared"] > 3000


def test_every_gate_line_can_fail(stages: dict[str, Any]) -> None:
    settings = load_data_config(CONFIG_PATH).rule.model_copy(
        update={"shuffle_range": (0.1, 0.3), "second_range_gap": 1.0}
    )
    good = stages["after"]["proof"]
    look = good["look"]
    late = {"commit": "e" * 40, "committed": "2090-01-01T00:00:00+05:30"}
    damage: list[dict[str, Any]] = [
        {"plan": {"commit": "d" * 40, "committed": "2090-01-01T00:00:00+05:30"}},
        {"shuffles": {**good["shuffles"], "R1": {"average": 0.4, "tries": 20, "as_good": 0}}},
        {"second": {"compared": 9, "differences": 1}},
        {"second_ranges": [{"name": "R1", "ours": None, "again": [0, 1], "gap": None}]},
        {"twice_same": False},
        {"counts_same": False},
        {"last_date": "2022-01-01"},
        {"look": {**look, "frozen": late}, "frozen": late},
        {"frozen": {**look["frozen"], "commit": "f" * 40}},
        {"look": {**look, "same_numbers": False}},
    ]
    for change in damage:
        found = deepcopy(stages["after"])
        found["proof"].update(change)
        wrong = [text for ok, text in command.gate_lines(found, settings) if not ok]
        assert len(wrong) == 1, change


def test_a_frozen_rule_that_train_does_not_give_stops_before_tune(
    stages: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_data(tmp_path)
    run(tmp_path)
    path = tmp_path / "rule_v1.json"
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["crash"]["high_from"] = -1.0
    path.write_text(json.dumps(rule), encoding="utf-8")
    asked: list[str] = []
    load = rule_study.load_jumps

    def watch(folder: Path, outcome: str, period: str, setup: rule_study.Setup) -> list[Jump]:
        asked.append(period)
        return load(folder, outcome, period, setup)

    monkeypatch.setattr(command, "load_jumps", watch)
    with pytest.raises(rule_study.FrozenRuleError, match="Nothing was opened"):
        run(tmp_path, FROZEN_COMMIT)
    assert asked
    assert set(asked) == {"train"}


def test_a_frozen_rule_outside_git_stops_before_tune(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_data(tmp_path)
    run(tmp_path)
    for answers in (["?? rule_v1.json"], ["", ""]):
        said = iter(answers)
        monkeypatch.setattr(rule_study, "git", lambda *_, said=said: next(said))
        with pytest.raises(rule_study.FrozenRuleError):
            run(tmp_path)
    assert not (tmp_path / "phase6_tune_look.json").exists()


def test_other_tune_numbers_after_the_look_fail(stages: dict[str, Any], tmp_path: Path) -> None:
    write_data(tmp_path, other_tune=True)
    for name in ("rule_v1.json", "phase6_tune_look.json"):
        text = (stages["folder"] / name).read_text(encoding="utf-8")
        (tmp_path / name).write_text(text, encoding="utf-8")
    code, _ = run(tmp_path, FROZEN_COMMIT)
    assert code == 1
    assert saved(tmp_path)["proof"]["look"]["same_numbers"] is False
    # And tune can change nothing that was learned.
    assert saved(tmp_path)["train"] == stages["after"]["train"]
    look = json.loads((tmp_path / "phase6_tune_look.json").read_text(encoding="utf-8"))
    assert look["numbers"] == stages["after"]["tune"]


def test_covid_uses_the_longest_possible_window() -> None:
    days = weekdays(400, date(2019, 6, 3))
    dates = dict(enumerate(days))
    span = (date(2020, 2, 1), date(2020, 4, 30))
    first = next(n for n, day in dates.items() if day >= span[0])
    last = max(n for n, day in dates.items() if day <= span[1])

    def touched(day: int) -> bool:
        return rule_study.may_touch(Jump("A", day, days[day], {}, False), dates, 65, span)

    marks = [touched(day) for day in range(300)]
    assert [day for day, mark in enumerate(marks) if mark] == list(range(first - 65, last))


@pytest.mark.parametrize(
    ("main", "low", "high", "held"),
    [
        (0.3, 0.1, 0.2, True),
        (0.2, 0.1, 0.2, False),
        (0.3, 0.2, 0.2, False),
        (0.3, None, 0.2, False),
    ],
)
def test_when_a_rule_held_up(main: float, low: float | None, high: float, held: bool) -> None:
    line = {"main": main, "groups": {"low": {"rate": low}, "high": {"rate": high}}}
    assert rule_study.held_up(line, 0.2) is held


def test_one_new_jump_gets_the_same_answer_as_in_the_list(stages: dict[str, Any]) -> None:
    path = stages["folder"] / "rule_v1.json"
    rule = rule_study.load_frozen(path)["crash"]
    for jump in made_up_jumps(1)[:50]:
        facts = {name: value for name, value in jump.facts.items() if value is not None}
        lines = rule_study.score_one(facts, path)
        group = rule.group(rule.level(jump.facts))
        assert lines[0].startswith(f"crash: {group} risk")
        assert "not a forecast" in lines[-1]
    assert "not scored" in rule_study.score_one({}, path)[0] or rule.name == "R0"


def test_the_command_scores_one_jump_and_refuses_unknown_facts(
    stages: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(command, "FROZEN", stages["folder"] / "rule_v1.json")
    monkeypatch.setattr(command, "load_jumps", None)  # No data may be opened.
    names = [*NEEDS["R3"], *NEEDS["R2"], *NEEDS["trapped"]]
    words = [word for name in dict.fromkeys(names) for word in ("--fact", f"{name}=1")]
    done = CliRunner().invoke(app, ["rule", *words])
    assert done.exit_code == 0, done.output
    assert "crash:" in done.output
    assert "trapped:" in done.output
    for bad in ("future_crashed=1", "raw_price", "raw_price=abc"):
        assert CliRunner().invoke(app, ["rule", "--fact", bad]).exit_code != 0
