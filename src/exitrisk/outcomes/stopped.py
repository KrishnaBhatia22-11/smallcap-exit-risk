"""Find stocks that stopped trading for good, as far as the data shows."""

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


def stop_status(path: StockPath, start: int, end: int, rules: Definitions) -> tuple[str, int]:
    """Return 'trading', 'stopped' or 'stop_unconfirmed', and the silent days to the data's end."""
    silent_days = path.last_market_day - path.last_row_day
    first_silent = path.last_row_day + 1
    if silent_days == 0 or not start <= first_silent <= end:
        return "trading", 0
    confirmed = silent_days >= rules.outcome.stop_confirm_days
    return ("stopped" if confirmed else "stop_unconfirmed"), silent_days
