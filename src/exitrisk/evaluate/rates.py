"""Count jumps and work out rates, with every left-out jump counted."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from exitrisk.outcomes.jump import JumpOutcome

VERSIONS = (
    "main",
    "with_corporate_actions",
    "with_demergers",
    "with_price_breaks",
    "with_all_excluded",
    "without_late_jumps",
    "without_cheap_locks",
)
KEEPS_CORPORATE_ACTIONS = ("with_corporate_actions", "with_all_excluded")
KEEPS_PRICE_BREAKS = ("with_price_breaks", "with_all_excluded")
LEAVES_OUT = {"without_late_jumps": "late", "without_cheap_locks": "cheap_locks"}


@dataclass(frozen=True)
class RateTable:
    """Counts and rates for one group of jumps. A rate is None when nothing can be divided.

    Trapped, silent, weekly and exit gap results cover the main jumps only: from
    `periods.trapped_main_from` on, with a raw close of `periods.trapped_main_min_raw_close` or
    more. Those with `_cheap` cover cheaper jumps of the same years, and those with `_earlier` cover
    the years before. Everything else covers every jump.
    """

    version: str
    jumps: int
    dropped_period_end: int
    not_enterable: int
    not_enterable_and_stopped: int
    not_enterable_and_mass_stopped: int
    incomplete: int
    excluded_corporate_action: int
    excluded_price_break: int
    left_out_by_choice: int
    any_corporate_action: int
    any_demerger: int
    any_price_break: int
    in_rates: int
    buybacks_in_rates: int
    late_jumps: int
    cheap_lock_jumps: int
    overlapping_windows: int
    crashed: int
    stopped: int
    mass_stopped: int
    came_back_later: int
    stop_unconfirmed: int
    trapped_main_jumps: int
    trapped: int
    trapped_from_silent_tail: int
    trapped_from_low_confidence: int
    no_trade_only_runs: int
    weekly_windows: int
    exited: int
    no_exit: int
    median_exit_gap: float | None
    worst_exit_gap: float | None
    trapped_earlier_jumps: int
    trapped_earlier: int
    exited_earlier: int
    no_exit_earlier: int
    trapped_from_silent_tail_earlier: int
    trapped_from_low_confidence_earlier: int
    no_trade_only_runs_earlier: int
    weekly_windows_earlier: int
    median_exit_gap_earlier: float | None
    trapped_cheap_jumps: int
    trapped_cheap: int
    exited_cheap: int
    no_exit_cheap: int
    trapped_from_silent_tail_cheap: int
    trapped_from_low_confidence_cheap: int
    no_trade_only_runs_cheap: int
    weekly_windows_cheap: int
    median_exit_gap_cheap: float | None
    crash_rate: float | None
    crash_rate_if_stopped_crash: float | None
    crash_rate_if_stopped_crash_without_mass_stops: float | None
    stopped_rate: float | None
    stopped_rate_without_mass_stops: float | None
    trapped_rate: float | None
    trapped_rate_with_weekly: float | None
    trapped_rate_leaving_out_silent: float | None
    trapped_rate_earlier: float | None
    trapped_rate_earlier_with_weekly: float | None
    trapped_rate_cheap: float | None
    trapped_rate_cheap_with_weekly: float | None


def share(part: int, whole: int) -> float | None:
    """Divide, or say 'unknown' when there is nothing to divide by."""
    return part / whole if whole else None


def exit_gaps(outcomes: Sequence[JumpOutcome]) -> list[float]:
    """The exit gaps of the jumps in which the holder could sell."""
    return [
        item.exit.gap for item in outcomes if item.exit is not None and item.exit.gap is not None
    ]


def no_exits(outcomes: Sequence[JumpOutcome]) -> int:
    """Count the jumps in which the holder wanted to sell and could not."""
    return sum(item.exit is not None and item.exit.status == "no_exit" for item in outcomes)


def trapped_share(outcomes: Sequence[JumpOutcome]) -> float | None:
    """The share of these jumps that were trapped."""
    return share(sum(bool(item.trapped) for item in outcomes), len(outcomes))


def crash_or_stop_share(outcomes: Sequence[JumpOutcome]) -> float | None:
    """The crash rate if every stopped stock counted as a crash."""
    bad = sum(bool(item.crashed) or item.stopped == "stopped" for item in outcomes)
    return share(bad, len(outcomes))


def stopped_share(outcomes: Sequence[JumpOutcome]) -> float | None:
    """The share of these jumps whose stock stopped trading."""
    return share(sum(item.stopped == "stopped" for item in outcomes), len(outcomes))


def separate_results(outcomes: Sequence[JumpOutcome], name: str) -> dict[str, Any]:
    """The trapped and exit gap fields of a group that is shown apart, `earlier` or `cheap`."""
    daily = [item for item in outcomes if not item.weekly]
    gaps = exit_gaps(outcomes)
    return {
        f"trapped_{name}_jumps": len(outcomes),
        f"trapped_{name}": sum(bool(item.trapped) for item in outcomes),
        f"exited_{name}": len(gaps),
        f"no_exit_{name}": no_exits(outcomes),
        f"trapped_from_silent_tail_{name}": sum(
            bool(item.trapped_depends_on_silent_tail) for item in outcomes
        ),
        f"trapped_from_low_confidence_{name}": sum(
            bool(item.trapped_depends_on_low_confidence) for item in outcomes
        ),
        f"no_trade_only_runs_{name}": sum(bool(item.no_trade_only_run) for item in outcomes),
        f"weekly_windows_{name}": len(outcomes) - len(daily),
        f"median_exit_gap_{name}": median(gaps) if gaps else None,
        f"trapped_rate_{name}": trapped_share(daily),
        f"trapped_rate_{name}_with_weekly": trapped_share(outcomes),
    }


def left_out_reason(outcome: JumpOutcome, usable: bool, version: str) -> str | None:
    """Give the first reason a jump is not in the rates, or None if it is in them."""
    if not usable:
        return "period_end"
    if outcome.status != "complete":
        return outcome.status
    if version not in KEEPS_CORPORATE_ACTIONS and (
        outcome.exclusions.other_action
        or (outcome.exclusions.demerger and version != "with_demergers")
    ):
        return "corporate_action"
    if outcome.exclusions.price_break and version not in KEEPS_PRICE_BREAKS:
        return "price_break"
    if LEAVES_OUT.get(version) in outcome.marks:
        return "choice"
    return None


def summarise(
    outcomes: Sequence[JumpOutcome],
    usable: Sequence[bool] | None = None,
    version: str = "main",
    overlaps: Sequence[bool] | None = None,
) -> RateTable:
    """Count every jump once: either in the rates, or under the first reason it is left out.

    The three `any_` counts are different: they count every complete jump with that problem, even if
    it was left out for another reason first. `left_out_by_choice` counts the jumps that only this
    version leaves out, because of a mark. `late_jumps` and `cheap_lock_jumps` are in the rates.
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
    main = [outcome for outcome in kept if outcome.trapped_in_main]
    earlier = [outcome for outcome in kept if outcome.result_group == "earlier"]
    cheap = [outcome for outcome in kept if outcome.result_group == "cheap"]
    gaps = exit_gaps(main)
    daily = [outcome for outcome in main if not outcome.weekly]
    not_silent = [outcome for outcome in main if not outcome.weekly_or_silent]
    no_mass_stops = [outcome for outcome in kept if not outcome.mass_stop]
    return RateTable(
        version=version,
        jumps=len(outcomes),
        dropped_period_end=reasons.count("period_end"),
        not_enterable=reasons.count("not_enterable"),
        not_enterable_and_stopped=sum(
            reason == "not_enterable" and item.stopped == "stopped"
            for item, reason in zip(outcomes, reasons, strict=True)
        ),
        not_enterable_and_mass_stopped=sum(
            reason == "not_enterable" and item.mass_stop
            for item, reason in zip(outcomes, reasons, strict=True)
        ),
        incomplete=reasons.count("incomplete"),
        excluded_corporate_action=reasons.count("corporate_action"),
        excluded_price_break=reasons.count("price_break"),
        left_out_by_choice=reasons.count("choice"),
        any_corporate_action=sum(item.exclusions.corporate_action for item in complete),
        any_demerger=sum(item.exclusions.demerger for item in complete),
        any_price_break=sum(item.exclusions.price_break for item in complete),
        in_rates=len(kept),
        buybacks_in_rates=sum("buyback" in item.exclusions.kinds for item in kept),
        late_jumps=sum("late" in item.marks for item in kept),
        cheap_lock_jumps=sum("cheap_locks" in item.marks for item in kept),
        overlapping_windows=sum(
            flag and reason is None for flag, reason in zip(overlap_flags, reasons, strict=True)
        ),
        crashed=sum(bool(item.crashed) for item in kept),
        stopped=sum(item.stopped == "stopped" for item in kept),
        mass_stopped=sum(item.mass_stop for item in kept),
        came_back_later=sum(item.stopped == "came_back_later" for item in kept),
        stop_unconfirmed=sum(item.stopped == "stop_unconfirmed" for item in kept),
        trapped_main_jumps=len(main),
        trapped=sum(bool(item.trapped) for item in main),
        trapped_from_silent_tail=sum(bool(item.trapped_depends_on_silent_tail) for item in main),
        trapped_from_low_confidence=sum(
            bool(item.trapped_depends_on_low_confidence) for item in main
        ),
        no_trade_only_runs=sum(bool(item.no_trade_only_run) for item in main),
        weekly_windows=len(main) - len(daily),
        exited=len(gaps),
        median_exit_gap=median(gaps) if gaps else None,
        worst_exit_gap=min(gaps, default=None),
        no_exit=no_exits(main),
        crash_rate=share(sum(bool(item.crashed) for item in kept), len(kept)),
        crash_rate_if_stopped_crash=crash_or_stop_share(kept),
        crash_rate_if_stopped_crash_without_mass_stops=crash_or_stop_share(no_mass_stops),
        stopped_rate=stopped_share(kept),
        stopped_rate_without_mass_stops=stopped_share(no_mass_stops),
        trapped_rate=trapped_share(daily),
        trapped_rate_with_weekly=trapped_share(main),
        trapped_rate_leaving_out_silent=trapped_share(not_silent),
        **separate_results(earlier, "earlier"),
        **separate_results(cheap, "cheap"),
    )
