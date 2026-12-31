"""Find the first day on which a stock had crashed."""

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


def first_fall_day(
    path: StockPath, entry_day: int, window_end: int, fall: float, rules: Definitions
) -> int | None:
    """Return the first real trade after entry that closed at least `fall` below entry."""
    entry = path.price(entry_day)
    level = entry * (1 - fall) + entry * rules.numeric.comparison_tolerance
    for day in range(entry_day + 1, window_end + 1):
        if path.did_trade(day) and path.price(day) <= level:
            return day
    return None


def crash_day(
    path: StockPath, entry_day: int, window_end: int, crash_fall: float, rules: Definitions
) -> int | None:
    """Return the day of the crash, or None."""
    return first_fall_day(path, entry_day, window_end, crash_fall, rules)
