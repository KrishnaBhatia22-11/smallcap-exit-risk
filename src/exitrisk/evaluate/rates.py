"""Count jumps and work out rates, with every left-out jump counted."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from exitrisk.outcomes.jump import JumpOutcome

DEMERGERS = frozenset({"adjusted_demerger", "unadjusted_demerger", "unclear_demerger"})
VERSIONS = (
    "main",
    "with_corporate_actions",
    "with_price_breaks",
    "with_all_excluded",
    "without_any_demerger",
)
KEEPS_CORPORATE_ACTIONS = ("with_corporate_actions", "with_all_excluded")
KEEPS_PRICE_BREAKS = ("with_price_breaks", "with_all_excluded")


@dataclass(frozen=True)
class RateTable:
    """Counts and rates for one group of jumps. A rate is None when nothing can be divided."""

    version: str
    jumps: int
    dropped_period_end: int
    not_enterable: int
    not_enterable_and_stopped: int
    incomplete: int
    excluded_corporate_action: int
    excluded_price_break: int
    excluded_adjusted_demerger: int
    any_corporate_action: int
    any_price_break: int
    in_rates: int
    buybacks_in_rates: int
    overlapping_windows: int
    crashed: int
    stopped: int
    stop_unconfirmed: int
    trapped: int
    trapped_from_silent_tail: int
    trapped_from_low_confidence: int
    no_trade_only_runs: int
    weekly_windows: int
    exited: int
    no_exit: int
    median_exit_gap: float | None
    worst_exit_gap: float | None
    crash_rate: float | None
    crash_rate_if_stopped_crash: float | None
    trapped_rate: float | None
    trapped_rate_with_weekly: float | None
    trapped_rate_leaving_out_silent: float | None


def share(part: int, whole: int) -> float | None:
    """Divide, or say 'unknown' when there is nothing to divide by."""
    return part / whole if whole else None


def left_out_reason(outcome: JumpOutcome, usable: bool, version: str) -> str | None:
    """Give the first reason a jump is not in the rates, or None if it is in them."""
    if not usable:
        return "period_end"
    if outcome.status != "complete":
        return outcome.status
    if outcome.exclusions.corporate_action and version not in KEEPS_CORPORATE_ACTIONS:
        return "corporate_action"
    if outcome.exclusions.price_break and version not in KEEPS_PRICE_BREAKS:
        return "price_break"
    if version == "without_any_demerger" and not DEMERGERS.isdisjoint(outcome.exclusions.kinds):
        return "adjusted_demerger"
    return None


def summarise(
    outcomes: Sequence[JumpOutcome],
    usable: Sequence[bool] | None = None,
    version: str = "main",
    overlaps: Sequence[bool] | None = None,
) -> RateTable:
    """Count every jump once: either in the rates, or under the first reason it is left out.

    The two `any_` counts are different: they count every complete jump with that problem, even if
    it was left out for another reason first.
    """
    if version not in VERSIONS:
        raise ValueError(f"Unknown version {version!r}, expected one of {VERSIONS}")
    allowed = [True] * len(outcomes) if usable is None else usable
    reasons = [
        left_out_reason(outcome, can_use, version)
        for outcome, can_use in zip(outcomes, allowed, strict=True)
    ]
    kept = [outcome for outcome, reason in zip(outcomes, reasons, strict=True) if reason is None]
    complete = [
        item
        for item, can_use in zip(outcomes, allowed, strict=True)
        if can_use and item.status == "complete"
    ]
    overlap_flags = [False] * len(outcomes) if overlaps is None else overlaps
    gaps = [item.exit.gap for item in kept if item.exit is not None and item.exit.gap is not None]
    daily = [outcome for outcome in kept if not outcome.weekly]
    not_silent = [outcome for outcome in kept if not outcome.weekly_or_silent]
    return RateTable(
        version=version,
        jumps=len(outcomes),
        dropped_period_end=reasons.count("period_end"),
        not_enterable=reasons.count("not_enterable"),
        not_enterable_and_stopped=sum(
            reason == "not_enterable" and item.stopped == "stopped"
            for item, reason in zip(outcomes, reasons, strict=True)
        ),
        incomplete=reasons.count("incomplete"),
        excluded_corporate_action=reasons.count("corporate_action"),
        excluded_price_break=reasons.count("price_break"),
        excluded_adjusted_demerger=reasons.count("adjusted_demerger"),
        any_corporate_action=sum(item.exclusions.corporate_action for item in complete),
        any_price_break=sum(item.exclusions.price_break for item in complete),
        in_rates=len(kept),
        buybacks_in_rates=sum("buyback" in item.exclusions.kinds for item in kept),
        overlapping_windows=sum(
            flag and reason is None for flag, reason in zip(overlap_flags, reasons, strict=True)
        ),
        crashed=sum(bool(item.crashed) for item in kept),
        stopped=sum(item.stopped == "stopped" for item in kept),
        stop_unconfirmed=sum(item.stopped == "stop_unconfirmed" for item in kept),
        trapped=sum(bool(item.trapped) for item in kept),
        trapped_from_silent_tail=sum(bool(item.trapped_depends_on_silent_tail) for item in kept),
        trapped_from_low_confidence=sum(
            bool(item.trapped_depends_on_low_confidence) for item in kept
        ),
        no_trade_only_runs=sum(bool(item.no_trade_only_run) for item in kept),
        weekly_windows=len(kept) - len(daily),
        exited=len(gaps),
        median_exit_gap=median(gaps) if gaps else None,
        worst_exit_gap=min(gaps, default=None),
        no_exit=sum(item.exit is not None and item.exit.status == "no_exit" for item in kept),
        crash_rate=share(sum(bool(item.crashed) for item in kept), len(kept)),
        crash_rate_if_stopped_crash=share(
            sum(bool(item.crashed) or item.stopped == "stopped" for item in kept), len(kept)
        ),
        trapped_rate=share(sum(bool(item.trapped) for item in daily), len(daily)),
        trapped_rate_with_weekly=share(sum(bool(item.trapped) for item in kept), len(kept)),
        trapped_rate_leaving_out_silent=share(
            sum(bool(item.trapped) for item in not_silent), len(not_silent)
        ),
    )
