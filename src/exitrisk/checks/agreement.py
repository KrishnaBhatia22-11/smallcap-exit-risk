"""Compare the jump list with the second method."""

from dataclasses import dataclass

import polars as pl

from exitrisk.checks.second_method import Recount


@dataclass(frozen=True)
class Agreement:
    """How well two lists of jumps match."""

    ours: int
    theirs: int
    only_ours: list[tuple[str, int]]
    only_theirs: list[tuple[str, int]]
    wrong_dates: int
    largest_excess_gap: float
    market_days: int
    market_days_unknown_in_one: int
    largest_market_gap: float
    different_stock_counts: int

    def agrees(self, tolerance: float) -> bool:
        """True if stock, date, excess return and market return are all the same."""
        return (
            not self.only_ours
            and not self.only_theirs
            and self.wrong_dates == 0
            and self.market_days_unknown_in_one == 0
            and self.different_stock_counts == 0
            and max(self.largest_excess_gap, self.largest_market_gap) <= tolerance
        )


def compare(jumps: pl.DataFrame, market: pl.DataFrame, second: Recount) -> Agreement:
    """Compare every jump and every market day."""
    ours = {
        (stock, day): (when, excess)
        for stock, day, when, excess in jumps.select(
            "stock_id", "day", "date", "excess_return"
        ).iter_rows()
    }
    both = ours.keys() & second.jumps.keys()
    market_gaps, unknown, counts = [0.0], 0, 0
    for day, value, used in market.select(
        "day", "market_period_return", "market_stocks"
    ).iter_rows():
        other = second.market[day]
        counts += used != second.stocks_used[day]
        if value is None or other is None:
            unknown += (value is None) != (other is None)
        else:
            market_gaps.append(abs(value - other))
    return Agreement(
        ours=len(ours),
        theirs=len(second.jumps),
        only_ours=sorted(ours.keys() - second.jumps.keys()),
        only_theirs=sorted(second.jumps.keys() - ours.keys()),
        wrong_dates=sum(ours[key][0] != second.dates[key[1]] for key in both),
        largest_excess_gap=max((abs(ours[k][1] - second.jumps[k]) for k in both), default=0.0),
        market_days=market.height,
        market_days_unknown_in_one=unknown,
        largest_market_gap=max(market_gaps),
        different_stock_counts=counts,
    )
