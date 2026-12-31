"""Count jumps and work out rates, with every left-out jump counted."""

from collections.abc import Sequence
from dataclasses import dataclass

from exitrisk.outcomes.jump import JumpOutcome

DEMERGERS = frozenset({"adjusted_demerger", "unadjusted_demerger", "unclear_demerger"})
VERSIONS = ("main", "with_corporate_actions", "with_price_breaks", "without_any_demerger")


@dataclass(frozen=True)
class RateTable:
    """Counts and rates for one group of jumps. A rate is None when nothing can be divided."""

    version: str
    jumps: int
    dropped_period_end: int
    not_enterable: int
    incomplete: int
    excluded_corporate_action: int
    excluded_price_break: int
    excluded_adjusted_demerger: int
    in_rates: int
    crashed: int
    stopped: int
    stop_unconfirmed: int
    trapped: int
    trapped_from_silent_tail: int
    no_trade_only_runs: int
    weekly_windows: int
    no_exit: int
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
    if outcome.exclusions.corporate_action and version != "with_corporate_actions":
        return "corporate_action"
    if outcome.exclusions.price_break and version != "with_price_breaks":
        return "price_break"
    if version == "without_any_demerger" and not DEMERGERS.isdisjoint(outcome.exclusions.kinds):
        return "adjusted_demerger"
    return None


def summarise(
    outcomes: Sequence[JumpOutcome], usable: Sequence[bool] | None = None, version: str = "main"
) -> RateTable:
    """Count every jump once: either in the rates, or under the first reason it is left out."""
    if version not in VERSIONS:
        raise ValueError(f"Unknown version {version!r}, expected one of {VERSIONS}")
    allowed = [True] * len(outcomes) if usable is None else usable
    reasons = [
        left_out_reason(outcome, can_use, version)
        for outcome, can_use in zip(outcomes, allowed, strict=True)
    ]
    kept = [outcome for outcome, reason in zip(outcomes, reasons, strict=True) if reason is None]
    daily = [outcome for outcome in kept if not outcome.weekly]
    not_silent = [outcome for outcome in kept if not outcome.weekly_or_silent]
    return RateTable(
        version=version,
        jumps=len(outcomes),
        dropped_period_end=reasons.count("period_end"),
        not_enterable=reasons.count("not_enterable"),
        incomplete=reasons.count("incomplete"),
        excluded_corporate_action=reasons.count("corporate_action"),
        excluded_price_break=reasons.count("price_break"),
        excluded_adjusted_demerger=reasons.count("adjusted_demerger"),
        in_rates=len(kept),
        crashed=sum(bool(item.crashed) for item in kept),
        stopped=sum(item.stopped == "stopped" for item in kept),
        stop_unconfirmed=sum(item.stopped == "stop_unconfirmed" for item in kept),
        trapped=sum(bool(item.trapped) for item in kept),
        trapped_from_silent_tail=sum(bool(item.trapped_depends_on_silent_tail) for item in kept),
        no_trade_only_runs=sum(bool(item.no_trade_only_run) for item in kept),
        weekly_windows=len(kept) - len(daily),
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
