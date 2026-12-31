"""The config holds the approved numbers, refuses mistakes, and is the only place with numbers."""

import ast
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from exitrisk.config import DEFINITIONS_PATH, Definitions, load_definitions

RULE_FOLDERS = ("clean", "jumps", "outcomes", "evaluate", "features")


@pytest.fixture
def raw() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(DEFINITIONS_PATH.read_text(encoding="utf-8"))
    return loaded


def test_numbers_are_the_approved_ones() -> None:
    rules = load_definitions()
    assert (rules.jump.return_days, rules.jump.excess_threshold, rules.jump.wait_days) == (
        30,
        0.50,
        61,
    )
    small = rules.small_stock
    assert (small.min_history_days, small.min_traded_days, small.lookback_days) == (60, 45, 60)
    assert small.min_raw_close == 5
    assert rules.price_limit.levels == [0.02, 0.05, 0.10, 0.20]
    assert rules.entry.max_wait_days == 5
    assert (rules.outcome.window_days, rules.outcome.crash_fall) == (60, 0.40)
    assert (rules.outcome.trapped_run_days, rules.outcome.stop_confirm_days) == (3, 60)
    assert rules.price_break.ratio == 1.5
    assert rules.price_break.leftover_ratio == 1.25
    assert rules.price_limit.unknown_dividend_fraction == 0.02
    assert rules.market_return.min_stocks == 30
    assert rules.outcome.mass_stop_companies == 10
    assert str(rules.periods.trapped_main_from) == "2014-07-01"
    assert rules.periods.trapped_main_min_raw_close == 10
    assert rules.version == "1.1.0-rc2"
    assert rules.jump.own_threshold == 0.50
    assert rules.corporate_actions.exclude == [
        *("adjusted_demerger", "unadjusted_demerger", "unclear_demerger"),
        *("rights", "merger"),
    ]
    assert rules.corporate_actions.flag_only == ["buyback"]
    activity, comparison = rules.activity, rules.comparison
    assert (activity.baseline_days, activity.rise_days) == (60, 30)
    assert (activity.turnover_multiple, activity.upper_locked_days) == (3.0, 5)
    assert activity.report_multiples == [2.0, 3.0, 5.0]
    assert (comparison.no_jump_days, comparison.max_factor, comparison.max_matches) == (60, 2.0, 5)
    assert rules.periods.drop_last_days == 95
    assert rules.sensitivity.window_days == [30, 60, 90]
    assert rules.sensitivity.excess_threshold == [0.40, 0.50, 0.75]
    assert rules.sensitivity.crash_fall == [0.30, 0.40, 0.50]
    assert [(p.name, str(p.start), str(p.end)) for p in rules.periods.list] == [
        ("train", "2012-01-01", "2019-12-31"),
        ("tune", "2020-01-01", "2021-12-31"),
        ("test", "2022-01-01", "None"),
    ]


def test_misspelled_event_name_is_refused(raw: dict[str, Any]) -> None:
    raw["corporate_actions"]["exclude"] = ["right"]
    with pytest.raises(ValidationError, match="exclude"):
        Definitions.model_validate(raw)


def test_unknown_key_is_refused(raw: dict[str, Any]) -> None:
    raw["jump"]["extra"] = 1
    with pytest.raises(ValidationError, match="extra"):
        Definitions.model_validate(raw)


def test_missing_key_is_refused(raw: dict[str, Any]) -> None:
    del raw["outcome"]["crash_fall"]
    with pytest.raises(ValidationError, match="crash_fall"):
        Definitions.model_validate(raw)


def test_text_instead_of_a_number_is_refused(raw: dict[str, Any]) -> None:
    raw["jump"]["wait_days"] = "61"
    with pytest.raises(ValidationError, match="wait_days"):
        Definitions.model_validate(raw)


@pytest.mark.parametrize(
    ("section", "key", "value", "message"),
    [
        ("outcome", "crash_fall", 1.4, "crash_fall"),
        ("sensitivity", "window_days", [30, 90], "base value"),
        ("periods", "drop_last_days", 94, "drop_last_days"),
        ("small_stock", "min_traded_days", 61, "min_traded_days"),
        ("activity", "turnover_multiple", 4.0, "report_multiples"),
        ("activity", "rise_days", 29, "rise_days"),
        ("jump", "eligibility_lag_days", 29, "eligibility_lag_days"),
        ("activity", "baseline_days", 61, "baseline_days"),
    ],
)
def test_values_that_break_a_rule_are_refused(
    raw: dict[str, Any], section: str, key: str, value: object, message: str
) -> None:
    raw[section][key] = value
    with pytest.raises(ValidationError, match=message):
        Definitions.model_validate(raw)


def test_periods_must_not_overlap(raw: dict[str, Any]) -> None:
    raw["periods"]["list"][1]["start"] = raw["periods"]["list"][0]["end"]
    with pytest.raises(ValidationError, match="overlap"):
        Definitions.model_validate(raw)


def numbers_in(path: Path) -> list[tuple[str, int, object]]:
    """Find every number typed in a Python file, apart from 0 and 1."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        (path.name, node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, int | float)
        and not isinstance(node.value, bool)
        and node.value not in (0, 1)
    ]


def test_no_rule_number_is_typed_in_python() -> None:
    files = [path for folder in RULE_FOLDERS for path in Path("src/exitrisk", folder).rglob("*.py")]
    assert len(files) > len(RULE_FOLDERS)
    assert [found for path in files for found in numbers_in(path)] == []


def test_features_never_import_an_outcome() -> None:
    # The cleaning code makes the stop labels, which are known only later.
    forbidden = ("exitrisk.outcomes", "exitrisk.evaluate", "exitrisk.clean")
    labels = ("stop_label", "mass_stop", "later_stock_id", "silent_days_at_end")
    for path in Path("src/exitrisk/features").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not [label for label in labels if label in text], path
        for node in ast.walk(ast.parse(text)):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            assert not [name for name in names if name.startswith(forbidden)], path
