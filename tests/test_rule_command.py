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
from exitrisk.models.walk_forward import held_up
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


def run(folder: Path, frozen: dict[str, str] | None = None, look: bool = True) -> tuple[int, str]:
    """Run the command in this folder. With `frozen` the saved rule counts as being in Git."""
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda _: plan)
    if frozen is not None:
        patch.setattr(command, "frozen_commit", lambda *_: frozen)
        patch.setattr(rule_study, "git", lambda *_: "")
    patch.setattr(command, "rules_unchanged", lambda _: True)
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
    words = ["rule", "--data-dir", str(folder / "data")]
    done = CliRunner().invoke(app, [*words, *(["--open-tune"] if look and frozen else [])])
    patch.undo()
    if done.exception is not None and not isinstance(done.exception, SystemExit):
        raise done.exception
    return done.exit_code, done.output


def run_open(folder: Path) -> None:
    """Ask for the look without pretending anything about Git."""
    patch = pytest.MonkeyPatch()
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "plan_commit", lambda _: plan)
    for name in ("FROZEN", "REPORT", "NUMBERS", "FIRST_RUN", "LOOK", "OUTCOMES"):
        patch.setattr(command, name, folder / getattr(command, name).name)
    try:
        command.run_rule(folder / "data", open_tune=True)
    finally:
        patch.undo()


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
    again = run(folder, FROZEN_COMMIT, look=False)
    assert again[0] == 0
    assert saved(folder)["tune"] is None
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
    assert "Commit and tag it" in stages["first"][1]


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
        {"last_jump": "2022-01-01"},
        {"calendar_end": "2022-01-01"},
        {"rules_same": False},
        {"alone_same": False},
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
    text = (tmp_path / "rule_v1.json").read_text(encoding="utf-8").strip()
    good = {"status": "", "log": "a" * 40 + " 2020-01-02T00:00:00+05:30", "tag": "rule-v1"}
    good["show"] = text

    def say(answers: dict[str, str]) -> Any:  # noqa: ANN401
        return lambda *words: answers[words[0]]

    monkeypatch.setattr(rule_study, "git", say(good))
    assert rule_study.frozen_commit(tmp_path / "rule_v1.json")["commit"] == "a" * 40
    for part, answer, words in (
        ("status", "?? rule_v1.json", "not committed"),
        ("log", "", "not in Git"),
        ("tag", "", "tag"),
        ("show", "{}", "tag"),
    ):
        monkeypatch.setattr(rule_study, "git", say({**good, part: answer}))
        with pytest.raises(rule_study.FrozenRuleError, match=words):
            run_open(tmp_path)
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
    # The report goes on showing the numbers of the one look.
    assert saved(tmp_path)["tune"] == stages["after"]["tune"]
    text = (tmp_path / "phase6_rule.md").read_text(encoding="utf-8")
    assert "Nothing was changed afterwards" not in text
    assert "other numbers" in text


def test_the_look_is_written_down_before_tune_is_loaded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_data(tmp_path)
    run(tmp_path)
    load = rule_study.load_jumps

    def fail(folder: Path, outcome: str, period: str, setup: rule_study.Setup) -> list[Jump]:
        if period == "tune":
            raise OSError("the power went out")
        return load(folder, outcome, period, setup)

    monkeypatch.setattr(command, "load_jumps", fail)
    with pytest.raises(OSError, match="power"):
        run(tmp_path, FROZEN_COMMIT)
    look = json.loads((tmp_path / "phase6_tune_look.json").read_text(encoding="utf-8"))
    assert look["numbers"] is None
    monkeypatch.undo()
    assert run(tmp_path, FROZEN_COMMIT)[0] == 0
    after = json.loads((tmp_path / "phase6_tune_look.json").read_text(encoding="utf-8"))
    assert after["looked_utc"] == look["looked_utc"]
    assert after["numbers"] is not None


def test_a_deleted_record_of_the_look_is_noticed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rule_study, "git", lambda *_: "abc1234")
    with pytest.raises(rule_study.FrozenRuleError, match="missing"):
        rule_study.begin_look(tmp_path / "phase6_tune_look.json", "c" * 40, FROZEN_COMMIT)


def test_a_jump_whose_day_does_not_fit_the_calendar_is_refused(tmp_path: Path) -> None:
    write_data(tmp_path)
    path = tmp_path / "data" / COPY / "calendar.parquet"
    calendar = pl.read_parquet(path)
    calendar.with_columns(day=pl.col("day") + 1).write_parquet(path)
    with pytest.raises(ValueError, match="calendar"):
        run(tmp_path)


def test_other_counts_than_in_phase_4_fail_the_gate(tmp_path: Path) -> None:
    write_data(tmp_path)
    path = tmp_path / "phase4_results.json"
    counts = json.loads(path.read_text(encoding="utf-8"))
    counts["model"]["trapped"]["train_bad"] += 1
    path.write_text(json.dumps(counts), encoding="utf-8")
    assert run(tmp_path)[0] == 1
    assert saved(tmp_path)["proof"]["counts_same"] is False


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
    assert held_up(line, 0.2) is held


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
    assert "less traded" in done.output
    assert "rose by 50% or more" in done.output


@pytest.mark.parametrize(
    "bad",
    [
        ["future_crashed=1"], ["raw_price"], ["raw_price=abc"], ["raw_price=nan"],
        ["raw_price=inf"], ["raw_price=0"], ["raw_price=-5"], ["turnover_vs_market=-3"],
        ["turnover_multiple=-1"], ["swing_before=-0.1"], ["upper_locked_days=-1"],
        ["upper_locked_days=1.5"], ["upper_locked_days=31"], ["own_return=0.4"],
        ["raw_price=5", "raw_price=50"],
    ],
)  # fmt: skip
def test_facts_that_cannot_be_true_are_refused(bad: list[str]) -> None:
    words = [part for fact in bad for part in ("--fact", fact)]
    done = CliRunner().invoke(app, ["rule", *words])
    assert isinstance(done.exception, SystemExit)
    assert done.exit_code == 2


def test_a_third_run_gives_the_same_files(stages: dict[str, Any], tmp_path: Path) -> None:
    """Without the flag, the numbers come from the record of the look, and nothing may change."""
    write_data(tmp_path)
    for name in ("rule_v1.json", "phase6_tune_look.json", "phase6_first_run.json"):
        text = (stages["folder"] / name).read_text(encoding="utf-8")
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert run(tmp_path, FROZEN_COMMIT, look=False)[0] == 0
    for name in ("phase6_rule.md", "phase6_rule.json", "phase6_tune_look.json"):
        again = (tmp_path / name).read_text(encoding="utf-8")
        assert again == (stages["folder"] / name).read_text(encoding="utf-8"), name
