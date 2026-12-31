"""Compare jumps with their matches. Every jump counts once, however many matches it has."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import mean

from exitrisk.evaluate.rates import left_out_reason
from exitrisk.outcomes.jump import JumpOutcome

OUTCOMES = ("crash", "trapped", "trapped_cheap", "trapped_earlier")
GROUP_OF = {"trapped": "main", "trapped_cheap": "cheap", "trapped_earlier": "earlier"}


@dataclass(frozen=True)
class ComparisonTable:
    """One outcome, for jumps and for their matches. A rate is None if nothing can be divided."""

    outcome: str
    version: str
    jumps: int
    jumps_without_match: int
    jumps_in_rates: int
    jumps_without_usable_match: int
    compared_jumps: int
    matches_used: int
    matches_left_out: int
    rate_of_all_jumps: float | None
    rate_of_compared_jumps: float | None
    rate_of_matches: float | None
    difference: float | None


def result_of(item: JumpOutcome, usable: bool, version: str, outcome: str) -> bool | None:
    """Say whether the outcome happened, or None if this window is not in the rate.

    The same rule serves jumps and matches. A trapped rate leaves weekly windows out and covers one
    group: the main jumps, the cheap ones or the earlier ones. A match must be in the same group.
    """
    if left_out_reason(item, usable, version) is not None:
        return None
    if outcome == "crash":
        return bool(item.crashed)
    if item.weekly or item.result_group != GROUP_OF[outcome]:
        return None
    return bool(item.trapped)


def average(values: Sequence[float]) -> float | None:
    """The mean, or None if there is nothing to average."""
    return mean(values) if values else None


def compare(
    jumps: Sequence[JumpOutcome],
    matches: Sequence[Sequence[JumpOutcome]],
    outcome: str,
    usable: Sequence[bool] | None = None,
    version: str = "main",
) -> ComparisonTable:
    """Compare the rate of jumps that have a usable match with the average rate of the matches.

    `matches` holds the matches of each jump, in the same order. A match starts on the jump's day,
    so it is usable in its time period whenever the jump is. A match that is left out is not
    replaced by the next candidate, because the reason lies after the jump day.
    """
    if outcome not in OUTCOMES:
        raise ValueError(f"Unknown outcome {outcome!r}, expected one of {OUTCOMES}")
    allowed = [True] * len(jumps) if usable is None else usable
    all_jumps: list[float] = []
    compared: list[float] = []
    averages: list[float] = []
    used = left_out = no_usable = 0
    for jump, group, can_use in zip(jumps, matches, allowed, strict=True):
        own = result_of(jump, can_use, version, outcome)
        if own is None:
            continue
        all_jumps.append(own)
        results = [result_of(match, can_use, version, outcome) for match in group]
        known = [value for value in results if value is not None]
        used += len(known)
        left_out += len(results) - len(known)
        if known:
            compared.append(own)
            averages.append(mean(known))
        elif group:
            no_usable += 1
    jump_rate, match_rate = average(compared), average(averages)
    return ComparisonTable(
        outcome=outcome,
        version=version,
        jumps=len(jumps),
        jumps_without_match=sum(not group for group in matches),
        jumps_in_rates=len(all_jumps),
        jumps_without_usable_match=no_usable,
        compared_jumps=len(compared),
        matches_used=used,
        matches_left_out=left_out,
        rate_of_all_jumps=average(all_jumps),
        rate_of_compared_jumps=jump_rate,
        rate_of_matches=match_rate,
        difference=None if jump_rate is None or match_rate is None else jump_rate - match_rate,
    )
