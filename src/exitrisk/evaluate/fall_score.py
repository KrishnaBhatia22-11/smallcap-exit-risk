"""How large a fall was for this stock, and not only in percent."""

import math
from collections.abc import Iterator

from exitrisk.outcomes.path import StockPath


def _falls(path: StockPath, entry: int, end: int) -> Iterator[tuple[float, int]]:
    """For each traded day after entry: ln(entry price / close), and the days since entry."""
    paid = path.price(entry)
    for day in range(entry + 1, end + 1):
        if path.did_trade(day):
            yield math.log(paid / path.price(day)), day - entry


def fall_score(path: StockPath, entry: int, end: int, swing: float | None) -> float | None:
    """The largest fall, divided by what is usual for this stock in that many days.

    The first day with the lowest close counts. It is 0 if the price never closed below entry, and
    None if the swing is unknown or 0.
    """
    if not swing:
        return None
    fall, days = max(_falls(path, entry, end), key=lambda one: (one[0], -one[1]), default=(0.0, 1))
    return max(fall, 0.0) / (swing * math.sqrt(days))


def highest_score(path: StockPath, entry: int, end: int, swing: float | None) -> float | None:
    """The largest such score on any traded day, which need not be the day of the lowest close."""
    if not swing:
        return None
    scores = (fall / (swing * math.sqrt(days)) for fall, days in _falls(path, entry, end))
    return max(0.0, max(scores, default=0.0))
