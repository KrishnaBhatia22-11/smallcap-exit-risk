"""Where the price went after entry, also upwards. It knows the future and is never a feature."""

from dataclasses import dataclass

from exitrisk.outcomes.path import StockPath


@dataclass(frozen=True)
class LaterMove:
    """Both are returns from the entry price, in adjusted closes.

    `at_end` uses the last price before the end of the window. If the stock has stopped trading,
    that price is old and can look better than it was. `highest` is the highest close of a real
    trade in the window, or None if there was no trade.
    """

    at_end: float
    highest: float | None


def later_move(path: StockPath, entry_day: int, window_end: int) -> LaterMove:
    """Measure the window from the day after entry to its last day."""
    entry = path.price(entry_day)
    closes = [
        path.price(day) for day in range(entry_day + 1, window_end + 1) if path.did_trade(day)
    ]
    return LaterMove(
        at_end=path.price(window_end) / entry - 1,
        highest=max(closes) / entry - 1 if closes else None,
    )
