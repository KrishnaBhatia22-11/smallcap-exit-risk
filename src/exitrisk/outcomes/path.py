"""One stock's daily history in the form the outcome rules need."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class StockPath:
    """One stock from its first to its last row, one entry per trading day.

    Days are calendar numbers. After the last row the stock is silent: it did not trade, and its
    price stays at the last adjusted close.

    `came_back_later` and `mass_stop` come from the finished history of the stock. They describe an
    outcome and must never be a feature.
    """

    first_day: int
    adj_close: Sequence[float]
    traded: Sequence[bool]
    upper_locked: Sequence[bool]
    lower_locked: Sequence[bool]
    market_days: int
    low_confidence: Sequence[bool] = ()
    came_back_later: bool = False
    mass_stop: bool = False

    @property
    def last_row_day(self) -> int:
        """The last day on which the stock has a row, which is always a real trade."""
        return self.first_day + len(self.adj_close) - 1

    @property
    def last_market_day(self) -> int:
        """The last trading day in the dataset."""
        return self.market_days - 1

    def _flag(self, values: Sequence[bool], day: int) -> bool:
        position = day - self.first_day
        return 0 <= position < len(values) and values[position]

    def did_trade(self, day: int) -> bool:
        """Say whether the stock really traded on a day."""
        return self._flag(self.traded, day)

    def is_upper_locked(self, day: int) -> bool:
        """Say whether nobody could buy on a day."""
        return self._flag(self.upper_locked, day)

    def is_lower_locked(self, day: int) -> bool:
        """Say whether nobody could sell on a day."""
        return self._flag(self.lower_locked, day)

    def is_low_confidence(self, day: int) -> bool:
        """Say whether a locked day is doubtful because the price is very low."""
        return self._flag(self.low_confidence, day)

    def price(self, day: int) -> float:
        """The adjusted close, carried forward over silent days."""
        return self.adj_close[min(day, self.last_row_day) - self.first_day]
