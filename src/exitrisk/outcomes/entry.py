"""Find the day on which a buyer could really have bought after a jump."""

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


def find_entry(path: StockPath, jump_day: int, rules: Definitions) -> tuple[str, int | None]:
    """Return ('entered', day), ('not_enterable', None) or ('incomplete', None)."""
    last_try = jump_day + rules.entry.max_wait_days
    for day in range(jump_day + 1, min(last_try, path.last_market_day) + 1):
        if path.did_trade(day) and not path.is_upper_locked(day):
            return "entered", day
    return ("incomplete" if last_try > path.last_market_day else "not_enterable"), None
