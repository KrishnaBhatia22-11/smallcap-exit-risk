"""Decide whether events around a jump keep it out of the main rates."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import get_args

from exitrisk.config import Definitions, EventKind

PRICE_BREAK = "price_break"


@dataclass(frozen=True)
class StockEvent:
    """Something that happened to one stock on one trading day."""

    day: int
    kind: EventKind

    def __post_init__(self) -> None:
        """Refuse unknown names, because a misspelled event would quietly exclude nothing."""
        if self.kind not in get_args(EventKind):
            raise ValueError(f"Unknown event kind {self.kind!r}")


@dataclass(frozen=True)
class Exclusions:
    """Why a jump is excluded, and every kind of event seen."""

    corporate_action: bool
    price_break: bool
    kinds: frozenset[str]


def find_exclusions(
    jump_day: int, last_day: int, events: Iterable[StockEvent], rules: Definitions
) -> Exclusions:
    """Check events from the first day of the jump's return to the end of its outcome window.

    The return compares day t with day t-30, so the first price change inside it is on day t-29.
    """
    first_day = jump_day - rules.jump.return_days + 1
    kinds = frozenset(event.kind for event in events if first_day <= event.day <= last_day)
    return Exclusions(
        corporate_action=not kinds.isdisjoint(rules.corporate_actions.exclude),
        price_break=PRICE_BREAK in kinds,
        kinds=kinds,
    )
