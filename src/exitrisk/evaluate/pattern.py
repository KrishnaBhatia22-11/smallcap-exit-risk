"""The pump-and-dump-like pattern: a jump with heavy activity that ended badly.

The ending is known only after the jump, so the pattern is an outcome and never a feature. It
describes what happened to a price. It never says that anybody manipulated a stock.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from exitrisk.evaluate.rates import left_out_reason, share
from exitrisk.outcomes.jump import JumpOutcome

GROUPS = ("main", "cheap", "earlier")


@dataclass(frozen=True)
class PatternTable:
    """Counts and shares for one group of jumps.

    The group is `main`, `cheap` or `earlier`. It holds the jumps in the rates that belong there,
    with known activity and without weekly windows. The shares with weekly windows are given apart.
    """

    version: str
    group: str
    jumps: int
    unknown_activity: int
    weekly_windows: int
    jumps_in_group: int
    heavy_jumps: int
    bad_endings: int
    pattern: int
    pattern_share: float | None
    pattern_share_with_weekly: float | None
    bad_ending_rate_after_heavy: float | None
    bad_ending_rate_without_heavy: float | None


def bad_ending(item: JumpOutcome) -> bool | None:
    """True if the stock crashed or trapped its holders. None if the window is not complete."""
    if item.status != "complete":
        return None
    return bool(item.crashed) or bool(item.trapped)


def pattern_table(
    outcomes: Sequence[JumpOutcome],
    heavy: Sequence[bool | None],
    usable: Sequence[bool] | None = None,
    version: str = "main",
    group: str = "main",
) -> PatternTable:
    """Count how often jumps show the pattern. `heavy` holds the activity known on the jump day."""
    if group not in GROUPS:
        raise ValueError(f"Unknown group {group!r}, expected one of {GROUPS}")
    allowed = [True] * len(outcomes) if usable is None else usable
    in_group = [
        (item, active)
        for item, active, can_use in zip(outcomes, heavy, allowed, strict=True)
        if left_out_reason(item, can_use, version) is None and item.result_group == group
    ]
    known = [(item, active) for item, active in in_group if active is not None]
    daily = [(bad_ending(item), active) for item, active in known if not item.weekly]
    after_heavy = [bad for bad, active in daily if active]
    without_heavy = [bad for bad, active in daily if not active]
    with_weekly = [bool(bad_ending(item)) and active for item, active in known]
    pattern = sum(map(bool, after_heavy))
    return PatternTable(
        version=version,
        group=group,
        jumps=len(outcomes),
        unknown_activity=len(in_group) - len(known),
        weekly_windows=len(known) - len(daily),
        jumps_in_group=len(daily),
        heavy_jumps=len(after_heavy),
        bad_endings=pattern + sum(map(bool, without_heavy)),
        pattern=pattern,
        pattern_share=share(pattern, len(daily)),
        pattern_share_with_weekly=share(sum(with_weekly), len(known)),
        bad_ending_rate_after_heavy=share(pattern, len(after_heavy)),
        bad_ending_rate_without_heavy=share(sum(map(bool, without_heavy)), len(without_heavy)),
    )
