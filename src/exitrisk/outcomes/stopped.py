"""Find stocks that stopped trading for good, as far as the data shows."""

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


def stop_status(path: StockPath, start: int, end: int, rules: Definitions) -> tuple[str, int]:
    """Say how the window ends for this stock, and give the silent days to the data's end.

    The answer is 'trading', 'came_back_later' (the same company trades again later as another
    stock), 'stopped' or 'stop_unconfirmed'.
    """
    silent_days = path.last_market_day - path.last_row_day
    first_silent = path.last_row_day + 1
    if silent_days == 0 or not start <= first_silent <= end:
        return "trading", 0
    if path.came_back_later:
        return "came_back_later", silent_days
    confirmed = silent_days >= rules.outcome.stop_confirm_days
    return ("stopped" if confirmed else "stop_unconfirmed"), silent_days
