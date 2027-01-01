"""Run the model command on made-up jumps: first train only, then the one look at tune."""

import json
import random
import shutil
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import polars as pl
import pytest
import typer
from typer.testing import CliRunner

from exitrisk.cli import app
from exitrisk.config import load_definitions
from exitrisk.features.catalog import CRASH_SET, KEYS, NAMES
from exitrisk.ingest.download import CONFIG_PATH, DataConfig, load_data_config
from exitrisk.models.inputs import FEATURE_FILE, LABEL_FILE, InputError, write_checksums
from exitrisk.models.rule import Jump, RuleNumbers, learn
from exitrisk.reporting import model as command
from exitrisk.reporting import model_study, model_words, rule_study
from exitrisk.reporting.features import COPY
from exitrisk.reporting.model_charts import FILES
from exitrisk.reporting.rule_study import load_jumps, make_setup
from tests.helpers import weekdays
from tests.test_model import full_jumps

FROZEN_COMMIT = {"commit": "e" * 40, "committed": "2020-01-02T00:00:00+05:30"}
PLACES = ("FROZEN", "RULE_FILE", "REPORT", "NUMBERS", "CHARTS", "FIRST_RUN", "LOOK", "OUTCOMES")
JUMP = {
    "own_return": 0.61, "market_return": 0.05, "largest_day_share": 0.3, "fall_from_high": 0.0,
    "swing_before": 0.027, "swing_during": 0.04, "turnover_multiple": 3.2, "raw_price": 33.55,
    "turnover_vs_market": 0.44, "upper_locked_days": 0, "price_vs_past_high": 0.2,
    "market_jump_share": 0.05,
}  # fmt: skip


def small_config() -> DataConfig:
    """Few trees, few draws and few shuffles."""
    full = load_data_config(CONFIG_PATH)
    return full.model_copy(
        update={
            "outcomes": full.outcomes.model_copy(update={"resamples": 60}),
            "model": full.model.model_copy(
                update={"leaves": [2], "trees": [5, 8], "least_in_leaf": [50, 20], "seeds": 2,
                        "shuffles": {"M1": 4, "M2": 2, "trapped": 4}, "workers": 1,
                        "shuffle_range": (0.02, 0.6)}
            ),
        }
    )  # fmt: skip


def write_data(folder: Path) -> None:
    """Features, labels, names, a calendar, a frozen rule and the counts of Phase 4."""
    days = weekdays(2610, date(2012, 1, 2))
    number = {day: place for place, day in enumerate(days)}
    source, rows, labels = random.Random(5), [], []
    for jump in full_jumps(5, range(2012, 2022), 90):
        when = jump.date
        while when not in number:
            when += timedelta(days=1)
        if when > date(2021, 9, 30):
            continue
        facts: dict[str, Any] = {name: 0.5 for name in NAMES} | dict(jump.facts)
        facts |= {"old_rise": False, "trade_to_trade": bool(jump.facts["trade_to_trade"])}
        key = {"stock_id": jump.stock, "date": when, "day": number[when]}
        rows.append({**key, "period": "tune" if when.year >= 2020 else "train", **facts})
        known = when >= date(2014, 7, 1)
        labels.append(
            {**{name: key[name] for name in ("stock_id", "day")}, "future_crashed": jump.bad,
             "future_trapped": source.random() < 0.15 if known else None}
        )  # fmt: skip
    features, copy = folder / "data" / "features", folder / "data" / COPY
    features.mkdir(parents=True)
    (copy / "jumps").mkdir(parents=True)
    table = pl.DataFrame(rows, infer_schema_length=None).select(*KEYS, *NAMES)
    table.write_parquet(features / FEATURE_FILE)
    answers = pl.DataFrame(labels, infer_schema_length=None)
    answers.write_parquet(features / LABEL_FILE, metadata={"knows_the_future": "yes"})
    write_checksums(features)
    pl.DataFrame({"date": days, "day": range(len(days))}).write_parquet(copy / "calendar.parquet")
    table.select("stock_id", "day", symbol=pl.lit("NAME")).write_parquet(
        copy / "jumps" / "jumps.parquet"
    )
    both = answers.join(table.select("stock_id", "day", "period"), on=["stock_id", "day"])
    counts: dict[str, dict[str, int]] = {}
    for outcome, name in rule_study.ANSWERS.items():
        counts[outcome] = {}
        for period in ("train", "tune"):
            values = both.filter(pl.col("period") == period)[name]
            counts[outcome][f"{period}_jumps"] = values.count()
            counts[outcome][f"{period}_bad"] = int(values.sum() or 0)
    (folder / "phase4_results.json").write_text(json.dumps({"model": counts}), encoding="utf-8")
    write_rule(folder)


def write_rule(folder: Path) -> None:
    """A frozen rule that fits the made-up jumps."""
    setup = make_setup(
        small_config(), load_definitions(),
        pl.read_parquet(folder / "data" / COPY / "calendar.parquet"),
    )  # fmt: skip
    numbers: RuleNumbers = setup.numbers
    learned = {
        outcome: learn(name, load_jumps(folder / "data" / "features", outcome, "train", setup),
                       numbers).as_dict()
        for outcome, name in (("crash", "R1"), ("trapped", "trapped"))
    }  # fmt: skip
    (folder / "rule_v1.json").write_text(json.dumps(learned), encoding="utf-8")


def patched(folder: Path, frozen: dict[str, str] | None) -> pytest.MonkeyPatch:
    """Everything that would touch Git or the real reports points to this folder."""
    patch = pytest.MonkeyPatch()
    plan = {"commit": "d" * 40, "committed": "2020-01-01T00:00:00+05:30"}
    patch.setattr(command, "committed_version", lambda: "c" * 40)
    patch.setattr(command, "plan_commit", lambda _: plan)
    patch.setattr(command, "rules_unchanged", lambda _: True)
    patch.setattr(command, "rule_v1_unchanged", lambda: True)
    patch.setattr(command, "same_as_phase6", lambda *_: True)
    patch.setattr(command, "load_data_config", lambda _: small_config())
    if frozen is not None:
        patch.setattr(command, "frozen_commit", lambda *_: frozen)
        patch.setattr(rule_study, "git", lambda *_: "")
    for name in PLACES:
        patch.setattr(command, name, folder / getattr(command, name).name)
    return patch


def run(folder: Path, frozen: dict[str, str] | None = None, look: bool = True) -> tuple[int, str]:
    """Run the command in this folder. With `frozen` the saved model counts as being in Git."""
    patch = patched(folder, frozen)
    words = ["model", "--data-dir", str(folder / "data")]
    done = CliRunner().invoke(app, [*words, *(["--open-tune"] if look and frozen else [])])
    patch.undo()
    if done.exception is not None and not isinstance(done.exception, SystemExit):
        raise done.exception
    return done.exit_code, done.output


def saved(folder: Path) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((folder / "phase7_models.json").read_text(encoding="utf-8"))
    return found


@pytest.fixture(scope="module")
def stages(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Run without a frozen model, again without the flag, and then with the look."""
    folder = tmp_path_factory.mktemp("model")
    write_data(folder)
    first = run(folder)
    before = saved(folder)
    report = (folder / "phase7_models.md").read_text(encoding="utf-8")
    assert run(folder, FROZEN_COMMIT, look=False)[0] == 0
    looked = (folder / "phase7_tune_look.json").exists()
    again = saved(folder)
    second = run(folder, FROZEN_COMMIT)
    return {
        "folder": folder, "first": first, "before": before, "report": report, "looked": looked,
        "again": again, "second": second, "after": saved(folder),
    }  # fmt: skip


def test_a_run_without_the_flag_never_opens_tune(stages: dict[str, Any]) -> None:
    assert stages["first"][0] == 0
    assert stages["before"]["tune"] is None
    assert stages["again"] == stages["before"]
    assert not stages["looked"]
    assert "Tune was not opened yet" in stages["report"]
    assert "Commit and tag it" in stages["first"][1]


def test_the_look_passes_the_gate_and_changes_nothing_on_train(stages: dict[str, Any]) -> None:
    lines = command.gate_lines(stages["after"], small_config())
    assert [text for ok, text in lines if not ok] == []
    assert stages["second"][0] == 0
    assert stages["after"]["train"] == stages["before"]["train"]
    assert stages["after"]["proof"]["second"]["compared"] > 5000
    assert stages["after"]["proof"]["refused_alone"] > 0
    text = (stages["folder"] / "phase7_models.md").read_text(encoding="utf-8")
    assert "Gate: **PASSED**" in text
    assert "None" not in text
    assert "nan" not in text.replace("finance", "")
    for name in FILES:
        assert (stages["folder"] / "phase7_charts" / name).stat().st_size > 9000


def test_every_gate_line_can_fail(stages: dict[str, Any]) -> None:
    good = stages["after"]["proof"]
    look, m1 = good["look"], good["shuffles"]["M1"]
    late = {"commit": "e" * 40, "committed": "2090-01-01T00:00:00+05:30"}

    def shuffled(inside: str, average: float) -> dict[str, Any]:
        line = {**m1, inside: {**m1[inside], "average": average}}
        return {"shuffles": {**good["shuffles"], "M1": line}}

    damage: list[dict[str, Any]] = [
        {"plan": {"commit": "d" * 40, "committed": "2090-01-01T00:00:00+05:30"}},
        shuffled("year", 0.9), shuffled("year", 0.01), shuffled("quarter", 0.01),
        {"planted": {**good["planted"], "added to the file": False}},
        {"planted": {}},
        {"second": {"compared": 9, "differences": 1}},
        {"second": {"compared": 0, "differences": 0}},
        {"twice_same": False}, {"alone_same": False}, {"phase6_same": False},
        {"counts_same": False}, {"rules_same": False}, {"rule_v1_same": False},
        {"last_jump": "2022-01-01"}, {"calendar_end": "2022-01-01"},
        {"look": {**look, "frozen": late}, "frozen": late},
        {"frozen": {**look["frozen"], "commit": "f" * 40}},
        {"look": {**look, "same_numbers": False}},
    ]  # fmt: skip
    for change in damage:
        found = deepcopy(stages["after"])
        found["proof"].update(change)
        wrong = [text for ok, text in command.gate_lines(found, small_config()) if not ok]
        assert len(wrong) == 1, change
    found = deepcopy(stages["after"])
    found["proof"].update(shuffled("quarter", 0.7))
    lines = command.gate_lines(found, small_config())
    assert all(ok for ok, _ in lines)
    assert any("tell the quarters apart" in text for _, text in lines)


def frozen_copy(stages: dict[str, Any], folder: Path) -> Path:
    """Data and frozen files as they were before the look."""
    shutil.copytree(stages["folder"], folder / "copy")
    (folder / "copy" / "phase7_tune_look.json").unlink()
    return folder / "copy"


def never_tune(patch: pytest.MonkeyPatch) -> None:
    """Loading tune fails the test."""
    real = load_jumps

    def guarded(folder: Path, outcome: str, period: str, *more: Any) -> Any:  # noqa: ANN401
        assert period == "train", "tune was opened"
        return real(folder, outcome, period, *more)

    patch.setattr(command, "load_jumps", guarded)


def test_a_changed_frozen_file_stops_before_tune(stages: dict[str, Any], tmp_path: Path) -> None:
    folder = frozen_copy(stages, tmp_path)
    path = folder / "model_v1.json"
    good = json.loads(path.read_text(encoding="utf-8"))
    for honest in (False, True):
        bad = {**good, "crash": {**good["crash"], "low_under": 0.01}}
        if honest:
            bad["checksum"] = model_study.checksum(bad)
        path.write_text(json.dumps(bad), encoding="utf-8")
        patch = patched(folder, FROZEN_COMMIT)
        never_tune(patch)
        message = "not what train gives" if honest else "checksum"
        with pytest.raises(model_study.FrozenModelError, match=message):
            command.run_model(folder / "data", open_tune=True)
        patch.undo()
    assert not (folder / "phase7_tune_look.json").exists()


def test_a_frozen_model_outside_git_stops_before_tune(
    stages: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = frozen_copy(stages, tmp_path)
    quick(monkeypatch)
    for answers, message in (
        ({"status": " M file"}, "not committed"),
        ({"log": ""}, "not in Git"),
        ({"log": "a 2020-01-01", "tag": ""}, "the tag model-v1 is missing"),
        ({"log": "a 2020-01-01", "tag": "model-v1", "show": '{"a": 1}'}, "not the file of the tag"),
    ):
        patch = patched(folder, None)
        never_tune(patch)
        patch.setattr(rule_study, "git", lambda word, *_, a=answers: a.get(word, ""))
        with pytest.raises(rule_study.FrozenRuleError, match=message):
            command.run_model(folder / "data", open_tune=True)
        patch.undo()
    assert not (folder / "phase7_tune_look.json").exists()


def test_other_tune_numbers_after_the_look_fail(stages: dict[str, Any], tmp_path: Path) -> None:
    folder = tmp_path / "copy"
    shutil.copytree(stages["folder"], folder)
    path = folder / "phase7_tune_look.json"
    look = json.loads(path.read_text(encoding="utf-8"))
    look["numbers"]["all"]["lines"]["M1"]["main"] = 0.99
    path.write_text(json.dumps(look), encoding="utf-8")
    code, output = run(folder, FROZEN_COMMIT, look=False)
    assert code == 1
    assert "NOT passed" in output
    assert saved(folder)["tune"]["all"]["lines"]["M1"]["main"] == 0.99
    assert json.loads(path.read_text(encoding="utf-8")) == look


def quick(patch: pytest.MonkeyPatch) -> None:
    """Leave out the slow questions and proofs, and let the gate for train pass."""
    for name in ("question_a", "question_b", "question_c", "question_d", "question_f"):
        patch.setattr(command, name, lambda *_: {})
    for name in ("check_train", "check_tune", "stop_if_failed"):
        patch.setattr(command, name, lambda *_: None)
    patch.setattr(command, "shuffled", lambda *_: {})


def test_a_failed_check_on_train_keeps_tune_closed(stages: dict[str, Any], tmp_path: Path) -> None:
    """The review found that the look was spent even if a check on train had failed."""
    folder = frozen_copy(stages, tmp_path)
    patch = patched(folder, FROZEN_COMMIT)
    stop = command.stop_if_failed
    quick(patch)
    never_tune(patch)
    real = model_study.study_train
    runs: list[int] = []

    def other_at_the_second_time(*inputs: Any) -> Any:  # noqa: ANN401
        found = real(*inputs)
        if runs:
            found.found["lines"]["M2"]["main"] += 1e-12
        runs.append(1)
        return found

    patch.setattr(command, "study_train", other_at_the_second_time)
    patch.setattr(command, "stop_if_failed", stop)
    with pytest.raises(model_study.FrozenModelError, match="comes out the same twice"):
        command.run_model(folder / "data", open_tune=True)
    patch.undo()
    assert not (folder / "phase7_tune_look.json").exists()


def test_a_wrong_answer_alone_keeps_tune_closed(stages: dict[str, Any], tmp_path: Path) -> None:
    folder = frozen_copy(stages, tmp_path)
    patch = patched(folder, FROZEN_COMMIT)
    stop = command.stop_if_failed
    quick(patch)
    never_tune(patch)
    patch.setattr(command, "stop_if_failed", stop)
    patch.setattr(command, "scored_alone", lambda *_: (False, 3))
    with pytest.raises(model_study.FrozenModelError, match="scored alone from the frozen file"):
        command.run_model(folder / "data", open_tune=True)
    patch.undo()


def test_the_numbers_of_the_look_are_kept_before_they_are_checked(
    stages: dict[str, Any], tmp_path: Path
) -> None:
    folder = frozen_copy(stages, tmp_path)
    patch = patched(folder, FROZEN_COMMIT)
    quick(patch)

    def broken(*_: object) -> None:
        raise RuntimeError("the check broke")

    patch.setattr(command, "check_tune", broken)
    with pytest.raises(RuntimeError, match="the check broke"):
        command.run_model(folder / "data", open_tune=True)
    patch.undo()
    record = json.loads((folder / "phase7_tune_look.json").read_text(encoding="utf-8"))
    assert record["numbers"] == stages["after"]["tune"]


def test_other_code_may_not_finish_a_broken_look(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rule_study, "git", lambda *_: "")
    path = tmp_path / "look.json"
    record = rule_study.begin_look(path, "a" * 40, FROZEN_COMMIT)
    assert rule_study.begin_look(path, "a" * 40, FROZEN_COMMIT) == record
    with pytest.raises(rule_study.FrozenRuleError, match="broke off"):
        rule_study.begin_look(path, "b" * 40, FROZEN_COMMIT)
    rule_study.end_look(path, record, {"x": 1})
    assert rule_study.begin_look(path, "b" * 40, FROZEN_COMMIT)["numbers"] == {"x": 1}


def test_the_look_is_written_down_before_tune_is_loaded(
    stages: dict[str, Any], tmp_path: Path
) -> None:
    folder = frozen_copy(stages, tmp_path)
    patch = patched(folder, FROZEN_COMMIT)
    quick(patch)
    real, seen = load_jumps, []

    def watched(where: Path, outcome: str, period: str, *more: Any) -> Any:  # noqa: ANN401
        if period == "tune":
            record = json.loads((folder / "phase7_tune_look.json").read_text(encoding="utf-8"))
            seen.append(record["numbers"])
            raise RuntimeError("stop here")
        return real(where, outcome, period, *more)

    patch.setattr(command, "load_jumps", watched)
    with pytest.raises(RuntimeError, match="stop here"):
        command.run_model(folder / "data", open_tune=True)
    patch.undo()
    assert seen == [None]


# --- The checks behind the gate can fail ---


def opened_jumps(stages: dict[str, Any]) -> dict[str, list[Jump]]:
    setup = make_setup(
        small_config(), load_definitions(),
        pl.read_parquet(stages["folder"] / "data" / COPY / "calendar.parquet"),
    )  # fmt: skip
    folder = stages["folder"] / "data" / "features"
    return {"crash": load_jumps(folder, "crash", "train", setup, command.FACTS)[:150]}


def test_scoring_alone_notices_another_group_and_a_wrong_refusal(
    stages: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in PLACES:
        monkeypatch.setattr(command, name, stages["folder"] / getattr(command, name).name)
    jumps, config = opened_jumps(stages), small_config()
    missing = {(j.stock, j.day) for j in jumps["crash"]
               if any(j.facts[name] is None for name in CRASH_SET)}  # fmt: skip
    assert missing
    assert command.scored_alone(jumps, command.FROZEN, config) == (True, len(missing))
    real = model_words.score_lines

    def swapped(*inputs: Any) -> list[str]:  # noqa: ANN401
        words = {"low": "high", "high": "medium", "medium": "low"}
        first, *rest = real(*inputs)
        kind = first.split()[1]
        return [first.replace(kind, words[kind], 1), *rest]

    monkeypatch.setattr(command, "score_lines", swapped)
    assert not command.scored_alone(jumps, command.FROZEN, config)[0]
    monkeypatch.setattr(command, "score_lines", real)

    def refuses(*_: object) -> None:
        raise typer.BadParameter("cannot have this value")

    monkeypatch.setattr(command, "read_model_facts", refuses)
    assert not command.scored_alone(jumps, command.FROZEN, config)[0]


def test_other_numbers_than_in_phase_6_are_noticed(tmp_path: Path) -> None:
    line = {"jumps": 9, "bad": 3, "main": 0.3, "auc": 0.6, "average_precision": 0.2,
            "range": [0.1, 0.4]}  # fmt: skip
    lines = {name: dict(line) for name in ("R0", "R1", "R3")}
    path = tmp_path / "old.json"
    part = {"candidates": lines}
    old = {"train": part, "tune": {"all": part, "without_covid": part}}
    path.write_text(json.dumps(old), encoding="utf-8")
    ours: dict[str, Any] = {"train": {"lines": deepcopy(lines)}, "tune": None}
    assert command.same_as_phase6(ours, path)
    for key, value in (("jumps", 8), ("main", 0.31), ("auc", None), ("range", [0.1, 0.41])):
        changed = deepcopy(ours)
        changed["train"]["lines"]["R3"][key] = value
        assert not command.same_as_phase6(changed, path), key
    both = {key: {"lines": deepcopy(lines)} for key in ("all", "without_covid")}
    ours["tune"] = both
    assert command.same_as_phase6(ours, path)
    both["without_covid"]["lines"]["R1"]["main"] = 0.5
    assert not command.same_as_phase6(ours, path)


def test_a_changed_rule_v1_is_noticed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(command, "git", lambda *_: "")
    assert command.rule_v1_unchanged()
    monkeypatch.setattr(command, "git", lambda *_: "config/rule_v1.json")
    assert not command.rule_v1_unchanged()


# --- Words that depend on the numbers ---


def test_the_sentences_of_the_report_follow_the_numbers(stages: dict[str, Any]) -> None:
    found = deepcopy(stages["after"])
    chosen = found["train"]["chosen"]
    line = found["train"]["lines"][chosen]
    for one, two, words in (
        ([0.3, 0.5], [0.25, 0.6], "better than luck in these years"),
        ([0.3, 0.5], [0.19, 0.6], "not even shown to beat luck"),
        ([0.19, 0.5], [0.3, 0.6], "not even shown to beat luck"),
    ):
        line["range"], line["range_both"] = one, two
        assert words in "\n".join(command.train_part(found))
    for train, tune, words in (
        (True, {"percentages": True}, "right enough to be shown"),
        (True, {"percentages": False}, "were not right"),
        (False, {"percentages": False}, "were not right"),
        (True, None, "Tune decides"),
    ):
        found["train"]["percentages"], found["tune"] = train, tune
        assert words in command.percent_words(found)
    found = stages["after"]
    assert "**Warning: rough.**" in "\n".join(command.trapped_part(found))
    first = command.answer(found)
    assert first.count("from whole quarters") == 1
    assert first.count("from quarters and stocks") == 1
    for inside, words in (([0.01, 0.2], "**this is shown too**"),
                          ([-0.01, 0.2], "**this is not shown**")):  # fmt: skip
        a = deepcopy(found["train"]["A"])
        a[chosen]["against_plain_price"]["inside_range"] = [0.01, 0.2]
        a[chosen]["against_plain_price"]["inside_both"] = inside
        assert words in "\n".join(command._part_a(a, chosen))


# --- One new jump ---


def words_of(facts: dict[str, float]) -> list[str]:
    return [f"{name}={value}" for name, value in facts.items()]


def score(stages: dict[str, Any], facts: dict[str, float]) -> list[str]:
    folder = stages["folder"]
    return model_words.score_lines(
        model_words.read_model_facts(words_of(facts), small_config()),
        folder / "model_v1.json", folder / "rule_v1.json", folder / "phase7_tune_look.json",
    )  # fmt: skip


def test_one_new_jump_gets_a_group_and_reasons(stages: dict[str, Any]) -> None:
    lines = score(stages, JUMP)
    assert lines[0].startswith("crash: ")
    assert any("goes with a higher estimate" in line for line in lines)
    assert any("goes with a lower estimate" in line for line in lines)
    assert any("one share costs Rs 33.55" in line for line in lines)
    assert any("rule-v1" in line for line in lines)
    assert any("It needs lower_locked_days, trade_to_trade" in line for line in lines)
    lines = score(stages, {**JUMP, "lower_locked_days": 0, "trade_to_trade": 1})
    assert any("rough model: " in line and "risk" in line for line in lines)
    lines = score(stages, {**JUMP, "lower_locked_days": 25, "trade_to_trade": 1})
    assert any("lower_locked_days lies outside" in line for line in lines)
    assert not any("upper_locked_days lies outside" in line for line in lines)
    lines = score(stages, {**JUMP, "raw_price": 250000})
    assert any("raw_price lies outside" in line for line in lines)


@pytest.mark.parametrize("name", list(JUMP))
def test_a_missing_fact_is_refused(stages: dict[str, Any], name: str) -> None:
    with pytest.raises(typer.BadParameter, match=f"Missing: {name}"):
        score(stages, {key: value for key, value in JUMP.items() if key != name})


@pytest.mark.parametrize(
    "bad",
    [
        {"raw_price": 0}, {"raw_price": -5}, {"own_return": 0.4}, {"market_return": 0.2},
        {"upper_locked_days": 31}, {"upper_locked_days": 1.5}, {"fall_from_high": 0.1},
        {"raw_price": 1e308}, {"own_return": 1e300}, {"largest_day_share": 500},
        {"largest_day_share": 0.01}, {"upper_locked_days": 20, "lower_locked_days": 11},
        {"raw_price": float("nan")}, {"swing_before": float("inf")}, {"market_jump_share": 1.5},
    ],
)  # fmt: skip
def test_impossible_facts_are_refused(stages: dict[str, Any], bad: dict[str, float]) -> None:
    with pytest.raises(typer.BadParameter):
        score(stages, {**JUMP, **bad})


def test_a_rise_of_exactly_half_is_a_jump() -> None:
    """Stored numbers can lie a hair under the border. Three real jumps were refused for it."""
    facts = {**JUMP, "own_return": 0.4999999999999998, "market_return": -0.05}
    assert model_words.read_model_facts(words_of(facts), small_config()) == facts
    with pytest.raises(typer.BadParameter, match="own_return"):
        model_words.read_model_facts(["own_return=0.4999"], small_config())


@pytest.mark.parametrize("word", ["future_crashed=1", "year=2018", "raw_price", "raw_price=cheap"])
def test_unknown_words_are_refused(word: str) -> None:
    with pytest.raises(typer.BadParameter):
        model_words.read_model_facts([word], small_config())
    with pytest.raises(typer.BadParameter, match="twice"):
        model_words.read_model_facts(["raw_price=5", "raw_price=6"], small_config())


def test_a_percentage_needs_train_and_tune(tmp_path: Path) -> None:
    look = tmp_path / "look.json"
    yes: dict[str, object] = {"percentages_on_train": True}
    assert not model_words.may_show_percentages(yes, look)
    for numbers, shown in ((None, False), ({"percentages": False}, False),
                           ({"percentages": True}, True)):  # fmt: skip
        look.write_text(json.dumps({"numbers": numbers}), encoding="utf-8")
        assert model_words.may_show_percentages(yes, look) is shown
        assert not model_words.may_show_percentages({"percentages_on_train": False}, look)


def test_the_command_scores_one_jump(
    stages: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in PLACES:
        monkeypatch.setattr(command, name, stages["folder"] / getattr(command, name).name)
    words = [x for word in words_of(JUMP) for x in ("--fact", word)]
    done = CliRunner().invoke(app, ["model", *words])
    assert done.exit_code == 0
    assert done.output.startswith("crash: ")
    assert CliRunner().invoke(app, ["model", *words[2:]]).exit_code == 2


# --- The door ---


def test_planted_columns_are_refused_and_the_files_stay(stages: dict[str, Any]) -> None:
    folder = stages["folder"] / "data" / "features"
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    assert command.planted_columns(folder) == {
        "asked for by name": True, "added to the file": True, "hidden in an honest column": True,
    }  # fmt: skip
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before


def test_an_open_door_would_be_noticed(
    stages: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = stages["folder"] / "data" / "features"
    monkeypatch.setattr(command, "load_training", lambda *_: None)
    assert set(command.planted_columns(folder).values()) == {False}
    monkeypatch.undo()
    setup = make_setup(
        small_config(), load_definitions(),
        pl.read_parquet(stages["folder"] / "data" / COPY / "calendar.parquet"),
    )  # fmt: skip
    for period, names in (("test", ("raw_price",)), ("train", ("raw_price", "date"))):
        with pytest.raises(InputError):
            load_jumps(folder, "crash", period, setup, names)
