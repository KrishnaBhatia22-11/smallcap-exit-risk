"""Run the whole command on made-up data, and read what it writes."""

import csv
import re
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from typer.testing import CliRunner

from exitrisk.checks.affected import affected_jumps
from exitrisk.checks.old_rules import VersionComparison
from exitrisk.checks.second_method import Recount, recount
from exitrisk.clean.build_mark import check_built_with
from exitrisk.cli import app
from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings, load_data_config
from exitrisk.jumps.build import SEALED, OpenResult
from exitrisk.jumps.seal import read_sealed
from exitrisk.reporting import jumps as command
from tests.helpers import RULES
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
    count_again = recount

    def watch_files(files: list[Path], rules_file: Path, until: date) -> Recount:
        SEEN["files"] = sorted(file.name for file in files)
        return count_again(files, rules_file, until)

    patch.setattr(command, "recount", watch_files)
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
        "The three versions side by side",
        "Doubtful days and demergers",
        "By price",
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


def test_the_second_method_gets_no_file_of_the_test_period(ran: Path) -> None:
    assert (ran / "data" / "panel" / "panel_2022.parquet").exists()
    assert SEEN["files"] == [f"panel_{year}.parquet" for year in (2019, 2020, 2021)]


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


SIGN_NAMES = {
    "problem": "price break",
    "one_day": "one single day",
    "quiet": "days without a trade",
    "busiest_months": "busiest",
    "frequent_stocks": "busiest",
    "fake_limits": "Fake limits",
    "own_rise": "rose less than 50% themselves",
    "doubtful_or_demerger": "doubtful day",
}


def signs(found: command.Findings, **limits: float) -> list[command.Sign]:
    settings = SEEN["settings"]
    changed = settings.model_copy(update={"distrust": {**settings.distrust, **limits}})
    return command.warning_signs(found, SEEN["rules"], changed)


def test_a_warning_goes_off_only_above_its_limit(ran: Path) -> None:
    found, doubted = SEEN["found"], SEEN["found"].doubted
    shares = {
        "problem": command.share_of(doubted, "has_problem"),
        "one_day": command.share_of(doubted, "one_day"),
        "quiet": command.share_of(doubted, "quiet"),
        "busiest_months": found.spread.busiest_share,
        "frequent_stocks": found.spread.frequent_share,
        "fake_limits": found.limits.luck,
        "own_rise": command.own_rise_share(found, SEEN["rules"]),
        "doubtful_or_demerger": found.affected.either / doubted.height,
    }
    assert set(shares) == set(SEEN["settings"].distrust)
    for name, share in shares.items():
        calm = [sign.went_off for sign in signs(found, **{name: share + 1e-9})]
        loud = [sign.went_off for sign in signs(found, **{name: share - 1e-9})]
        changed = [
            at for at, pair in enumerate(zip(calm, loud, strict=True)) if pair == (False, True)
        ]
        assert len(changed) == 1, name
        assert SIGN_NAMES[name] in signs(found)[changed[0]].line
        exact = signs(found, **{name: share})[changed[0]].went_off
        assert exact is (name == "fake_limits"), name  # "At least a third" includes a third.


def same_lists(found: command.Findings, name: str) -> VersionComparison:
    """As if this old version had given the list of its first run."""
    same = {**found.versions.same_as_first_run, name: True}
    return replace(found.versions, same_as_first_run=same)


def test_checks_that_fail_are_warning_signs_too(ran: Path) -> None:
    found = SEEN["found"]
    # One jump in many that rose too little: only the strict sign goes off, not the one with 20%.
    low = pl.when(pl.int_range(pl.len()) == 0).then(0.4).otherwise("stock_return")
    base = [sign.went_off for sign in signs(found)]
    changes = {
        "second method": {"second": replace(found.second, only_ours=[("A", 1)])},
        "cut off": {"future": replace(found.future, changed=[("A", 1)])},
        "The old rule": {"versions": same_lists(found, "1.0.0")},
        "1.1.0-rc1": {"versions": same_lists(found, "1.1.0-rc1")},
        "itself": {"doubted": found.doubted.with_columns(stock_return=low)},
    }
    for text, change in changes.items():
        now = signs(replace(found, **change))
        different = [
            sign for sign, before in zip(now, base, strict=True) if sign.went_off != before
        ]
        assert len(different) == 1
        assert text in different[0].line
    enough = replace(found, spread=replace(found.spread, jumps=300, stocks=150))
    few = replace(found, spread=replace(found.spread, jumps=299, stocks=149))
    lines = "fewer than 300"
    assert [s.went_off for s in signs(enough) if lines in s.line] == [False, False]
    assert [s.went_off for s in signs(few) if lines in s.line] == [True, True]


def written_in_advance() -> set[str]:
    """Every line under the three headings about distrust in docs/expected_results.md."""
    text = Path("docs/expected_results.md").read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.MULTILINE)
    lists = [part for part in parts if part.startswith("What would make us distrust")]
    assert len(lists) == 3
    lines = "".join(part.split("\n", 1)[1] for part in lists)
    items = re.findall(r"^- (.+(?:\n  .+)*)", lines, flags=re.MULTILINE)
    return {" ".join(item.split()) for item in items}


def test_no_warning_sign_that_was_written_in_advance_is_missing(ran: Path) -> None:
    # The first report left one out: the fake price limits. That sign had gone off.
    wanted = written_in_advance()
    assert len(wanted) == 13
    assert {sign.line for sign in signs(SEEN["found"])} == wanted
    report = (ran / "phase3_jumps.md").read_text(encoding="utf-8")
    for line in wanted:
        assert f"| {line} |" in report
    off = len({sign.line for sign in signs(SEEN["found"]) if sign.went_off})
    # Two lines name two limits each, so there are more rows than lines. The lines are counted.
    assert len(signs(SEEN["found"])) == 15
    assert f"{off} of 13 went off" in report


def test_only_jumps_that_count_are_looked_at_for_doubtful_days(ran: Path) -> None:
    until = date(2021, 12, 31)
    names = ("events", "doubtful_days")
    events, listed = (pl.read_parquet(ran / "data" / f"{n}.parquet") for n in names)
    events, listed = (some.filter(pl.col("date") <= until) for some in (events, listed))
    result, shown = SEEN["result"], SEEN["found"].affected
    for jumps, same in ((result.jumps, True), (result.every_jump, False)):
        again = affected_jumps(jumps, events, listed, SEEN["rules"])
        assert again.groups.equals(shown.groups) is same


def test_the_command_starts_nothing_with_events_of_other_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_dataset(tmp_path, made_up_panel(wild=1))
    pl.read_parquet(tmp_path / "events.parquet").write_parquet(tmp_path / "events.parquet")
    monkeypatch.setattr(command, "committed_version", lambda: "c" * 40)
    monkeypatch.setattr(command, "FIRST_RUN", tmp_path / "first.json")
    done = CliRunner().invoke(app, ["jumps", "--data-dir", str(tmp_path)])
    assert done.exit_code == 1
    assert isinstance(done.exception, ValueError)
    assert not (tmp_path / "first.json").exists()
    assert not (tmp_path / "jumps").exists()


@pytest.mark.parametrize("name", ["events", "doubtful_days"])
def test_data_built_with_other_rules_is_refused(tmp_path: Path, name: str) -> None:
    write_dataset(tmp_path, made_up_panel(wild=1))
    check_built_with(tmp_path, RULES)
    check_built_with(tmp_path, RULES.model_copy(update={"version": "9.9.9"}))
    pl.read_parquet(tmp_path / f"{name}.parquet").write_parquet(tmp_path / f"{name}.parquet")
    with pytest.raises(ValueError, match="exitrisk panel"):
        check_built_with(tmp_path, RULES)


def test_another_list_of_doubtful_days_needs_a_new_build(tmp_path: Path) -> None:
    write_dataset(tmp_path, made_up_panel(wild=1))
    listed = RULES.price_break.doubtful_days.model_copy(update={"sha256": "0" * 64})
    breaks = RULES.price_break.model_copy(update={"doubtful_days": listed})
    with pytest.raises(ValueError, match="exitrisk panel"):
        check_built_with(tmp_path, RULES.model_copy(update={"price_break": breaks}))


def test_the_guess_about_late_jumps_shows_the_late_ones(ran: Path) -> None:
    some = SEEN["found"].doubted.with_columns(late=pl.int_range(pl.len()) == 0, early=True)
    text = command.guess_table(
        replace(SEEN["found"], doubted=some), SEEN["rules"], {"late_share": (0.0, 1.0)}
    )
    assert f"| {1 / some.height:.1%} |" in text


def test_doubtful_days_of_the_test_period_are_never_loaded(ran: Path) -> None:
    listed = SEEN["found"].affected.groups
    days = listed.filter(pl.col("kind of day") == "doubtful day")["days in train and tune"].item()
    every = pl.read_parquet(ran / "data" / "doubtful_days.parquet")
    open_days = every.filter(pl.col("date") < date(2022, 1, 1))
    assert days == open_days.height < every.height


@pytest.mark.parametrize(("name", "words"), [("1.0.0", "The old rule"), ("1.1.0-rc1", "rc1")])
def test_the_signs_about_the_old_lists_say_what_was_found(ran: Path, name: str, words: str) -> None:
    for same, answer in ((True, "the same list"), (False, "another list")):
        others = dict.fromkeys(SEEN["found"].versions.same_as_first_run, not same)
        versions = replace(SEEN["found"].versions, same_as_first_run={**others, name: same})
        shown = signs(replace(SEEN["found"], versions=versions))
        sign = next(sign for sign in shown if words in sign.line)
        assert (sign.found, sign.went_off) == (answer, not same)


def test_a_line_with_two_limits_counts_once_in_the_summary(ran: Path) -> None:
    found = SEEN["found"]
    few = replace(found, spread=replace(found.spread, jumps=299, stocks=149))
    loud = {sign.line for sign in signs(few) if sign.went_off}
    assert sum(sign.went_off for sign in signs(few)) == len(loud) + 1
    text = command.summary(few, SEEN["rules"], SEEN["settings"])
    assert f"{len(loud)} of 13 went off" in text
    assert text.count("fewer than 300 train and tune jumps") == 1


def test_the_report_prints_each_number_in_its_own_place(ran: Path) -> None:
    """Give every number its own strange value, so that a mix-up shows."""
    found, rules, settings = SEEN["found"], SEEN["rules"], SEEN["settings"]
    first, last = found.versions.changes
    v = replace(
        found.versions,
        changes=[
            replace(first, stayed=11112, left=22223, joined=33334),
            replace(last, stayed=11111, left=22222, joined=33333),
        ],
        left_for_own_rise=9191,
        days=44444,
        **{"old_market": -0.1234, "new_market": 0.0567, "old_lower": 0.891},
    )
    kinds = ["doubtful day", "any demerger"]
    affected = replace(
        found.affected,
        either=8181,
        groups=pl.DataFrame({"kind of day": kinds, "jumps with one in their 30 days": [71, 72]}),
    )
    rates = pl.concat(
        [
            found.rates.filter(pl.col("group") == "all days"),
            found.rates.filter(pl.col("group") == "all days").with_columns(
                group=pl.lit("Rs 10 or more"), luck=pl.lit(0.0771)
            ),
        ]
    )
    groups = pl.DataFrame({"group": ["main", "cheap", "earlier"], "jumps": [60, 20, 920]})
    place = pl.int_range(pl.len())
    changed = replace(
        found,
        doubted=found.doubted.with_columns(late=place < 7, early=place < 5),
        versions=v,
        affected=affected,
        rates=rates,
        limits=replace(found.limits, luck=0.4321),
        spread=replace(found.spread, busiest_share=0.1717, frequent_share=0.0303, jumps=55555),
        groups=groups,
        locked=(701, 602, {"main": 503, "cheap": 404}),
        started_cheap=305,
        counts=pl.DataFrame({"period": ["train", "tune"], "dropped": [66666, 77777]}),
    )
    text = command.build_report(changed, SEEN["result"], rules, settings)
    for sentence in (
        "9,191 of them rose less than 50% themselves",
        "11,111 jumps of 1.1.0-rc1 stayed on the same day, 22,222 left and 33,333 joined.",
        "| 1.0.0 | 1.1.0-rc1 | 11,112 | 22,223 | 33,334 |",
        f"| 1.1.0-rc1 | {rules.version} | 11,111 | 22,222 | 33,333 |",
        "gave -12.3% per 30 days on average",
        "itself: 5.7% on the same 44,444 days. The first line was the lower one on 89.1% of them",
        "9,191 jumps of 1.1.0-rc1 rose less than 50% themselves",
        "8,181 of them have a doubtful day or a demerger there",
        "8,181 different jumps have at least one of these days",
        "| jumps with a doubtful day in their 30 days | 1 to 8 | 71 | too low |",
        "| jumps with a demerger in their 30 days | 2 to 5 | 72 | too low |",
        "| jumps that are seen late | 3.0% to 5.0% |",
        "The average over all known days is 5.7%. With the old rule it was -12.3%.",
        "ran too low: -12.3% per 30 days on average, against 5.7% now.",
        "43 match a fake one. From Rs 10 up the rate is 7.7%",
        "17.2% in the 3 months",
        "3.0% from the 10 stocks",
        "Dropped: train 66,666, tune 77,777.",
        "Of the 701 jumps with enough upper-locked days, 602 still have",
        "**907 jumps count as heavy only because of locked days under Rs 10**",
        "main 503, cheap 404",
        "305 main jumps",
        "7 jumps are seen late",
        "| jumps since 2014-07-01 under Rs 10 | 4.0% to 9.0% | 25.0% | too low |",
        "| jumps in train and tune | 3,600 to 3,670 | 55,555 | too low |",
        "| jumps in train and tune | 3,280 to 3,450 | 55,555 | too low |",
    ):
        assert sentence in text, sentence


@pytest.mark.parametrize(("own", "low"), [(0.4999, True), (0.5, False), (0.45, True)])
def test_the_own_rise_is_measured_against_the_jump_threshold(
    ran: Path, own: float, low: bool
) -> None:
    doubted = SEEN["found"].doubted.with_columns(stock_return=pl.lit(own))
    share = command.own_rise_share(replace(SEEN["found"], doubted=doubted), SEEN["rules"])
    assert share == int(low)


def test_the_report_never_tells_what_followed_a_jump(ran: Path) -> None:
    text = (ran / "phase3_jumps.md").read_text(encoding="utf-8")
    assert "waiting after" not in text
    assert "still above it" not in text


@pytest.mark.parametrize(("passes", "code"), [(True, 0), (False, 1)])
def test_the_command_ends_well_only_if_the_gate_is_passed(
    ran: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passes: bool, code: int
) -> None:
    monkeypatch.setattr(command, "committed_version", lambda: "c" * 40)
    monkeypatch.setattr(command, "build_jumps", lambda *_: SEEN["result"])
    monkeypatch.setattr(command, "investigate", lambda *_: SEEN["found"])
    monkeypatch.setattr(command, "gate_lines", lambda *_: [("one", True), ("two", passes)])
    for name in ("REPORT", "MANUAL", "FIRST_RUN"):
        monkeypatch.setattr(command, name, tmp_path / getattr(command, name).name)
    done = CliRunner().invoke(app, ["jumps", "--data-dir", str(ran / "data")])
    assert done.exit_code == code, done.output
    assert ("NOT passed" in done.output) is not passes
    text = (tmp_path / "phase3_jumps.md").read_text(encoding="utf-8")
    assert ("Automatic checks: all passed" in text) is passes


def test_a_guess_without_a_result_is_an_error(ran: Path) -> None:
    with pytest.raises(ValueError, match="nonsense"):
        command.guess_table(SEEN["found"], SEEN["rules"], {"nonsense": (0, 1)})


def test_the_first_guesses_are_the_ones_of_the_first_run() -> None:
    first = load_data_config(command.CONFIG_PATH).jumps.guesses
    assert first == {
        "train_jumps": (1200, 4000),
        "tune_jumps": (500, 2000),
        "test_jumps": (1200, 5000),
        "open_stocks": (800, 1700),
        "busiest_year": (2021, 2021),
        "heavy_share": (0.40, 0.75),
        "matched_share": (0.80, 0.98),
        "real_match_share": (0.50, 0.90),
        "luck": (0.05, 0.25),
    }


def test_the_second_guesses_are_the_ones_of_the_second_version() -> None:
    second = load_data_config(command.CONFIG_PATH).jumps.new_guesses
    assert second["open_jumps"] == (3600, 3670)
    assert second["own_rise_share"] == (0.04, 0.12)
    assert len(second) == 11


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
    text = command.guess_table(found, SEEN["rules"], guesses)
    line = next(line for line in text.splitlines() if "different stocks" in line)
    assert line.rstrip(" |").endswith(f"| {word}")
