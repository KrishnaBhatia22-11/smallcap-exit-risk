"""Measure what a holder lost between deciding to sell and being able to."""

from dataclasses import dataclass

from exitrisk.config import Definitions
from exitrisk.outcomes.crash import first_fall_day
from exitrisk.outcomes.path import StockPath


@dataclass(frozen=True)
class ExitGap:
    """Status is 'no_decision', 'exited' or 'no_exit'. The gap exists only for 'exited'."""

    status: str
    decision_day: int | None = None
    exit_day: int | None = None
    gap: float | None = None
    days_remaining: int | None = None


def exit_gap(path: StockPath, entry_day: int, window_end: int, rules: Definitions) -> ExitGap:
    """Find the decision day and the first later day in the window with a possible sale."""
    fall = rules.outcome.decision_fall
    decision = first_fall_day(path, entry_day, window_end, fall, rules)
    if decision is None:
        return ExitGap("no_decision")
    left = window_end - decision
    for day in range(decision + 1, window_end + 1):
        if path.did_trade(day) and not path.is_lower_locked(day):
            gap = path.price(day) / path.price(decision) - 1
            return ExitGap("exited", decision, day, gap, left)
    return ExitGap("no_exit", decision, days_remaining=left)
