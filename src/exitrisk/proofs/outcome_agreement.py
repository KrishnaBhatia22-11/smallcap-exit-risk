"""Compare every outcome of the project with the one of the second method."""

from dataclasses import dataclass
from typing import Any

import polars as pl

from exitrisk.outcomes.build import OpenData, Study
from exitrisk.outcomes.windows import FUTURE, Windows, future_columns
from exitrisk.proofs.second_outcomes import Key, Source, follow

SMALLEST = 1e-9
# Our column, without `future_`, and the name in the second method.
ALWAYS = {
    "status": "status",
    "entry_day": "entry_day",
    "other_action": "other_action",
    "demerger": "demerger",
    "price_break": "price_break",
}
COMPLETE = {
    "crashed": "crashed",
    "crash_day": "crash_day",
    "trapped": "trapped",
    "no_trade_only_run": "silent_runs",
    "stop_status": "stop",
    "mass_stop": "mass",
    "exit_status": "exit_status",
    "exit_gap": "exit_gap",
    "weekly": "weekly",
    "weekly_or_silent": "quiet",
    "return_at_end": "return_at_end",
}


@dataclass(frozen=True)
class Agreement:
    """How many windows were compared, and how many differ for each answer."""

    windows: int
    compared: dict[str, int]
    differences: dict[str, int]
    examples: list[str]

    @property
    def total(self) -> int:
        """All differences together."""
        return sum(self.differences.values())


def same(own: object, other: object) -> bool:
    """Equal, or for numbers closer than computer rounding."""
    if isinstance(own, float) and isinstance(other, float):
        return abs(own - other) <= SMALLEST
    return own == other


def compare_windows(
    windows: Windows, data: OpenData, source: Source, found: dict[Key, dict[str, Any]]
) -> Agreement:
    """Ask the second method for each window, and compare each answer. `found` is filled."""
    rows = pl.concat([windows.days, future_columns(windows, data.market)], how="horizontal")
    compared = {name: 0 for name in ("result_group", *ALWAYS, *COMPLETE)}
    wrong = dict.fromkeys(compared, 0)
    examples: list[str] = []
    for row, item in zip(rows.iter_rows(named=True), windows.outcomes, strict=True):
        key = (row["stock_id"], row["day"])
        other = found.setdefault(key, follow(source, *key))
        answers = {"result_group": (item.result_group, other["group"])}
        names = ALWAYS if other["status"] != "complete" else {**ALWAYS, **COMPLETE}
        if other["status"] == "not_enterable":
            names = {**ALWAYS, "stop_status": "stop", "mass_stop": "mass"}
        for name, second in names.items():
            answers[name] = (row[FUTURE + name], other.get(second))
        for name, (own, second_answer) in answers.items():
            compared[name] += 1
            if not same(own, second_answer):
                wrong[name] += 1
                examples.append(f"{key} {name}: {own} against {second_answer}")
    return Agreement(rows.height, compared, wrong, examples[:20])


def match_keys(study: Study) -> dict[Key, list[Key]]:
    """Each jump with its matches, as stock and day."""
    jumps = study.jumps.days.select("stock_id", "day").rows()
    others = study.matches.days.select("stock_id", "day").rows()
    return {
        jump: [others[p] for p in group] for jump, group in zip(jumps, study.groups, strict=True)
    }
