"""Find jumps. Nothing here may look at a day after the jump day."""

from collections.abc import Sequence

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.market import market_returns
from exitrisk.jumps.small import small_stock_flags


def excess_returns(panel: pl.DataFrame, market: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add each stock's return over the jump period minus the compounded market return.

    The result is null until the stock has enough days, or if any market day in the period is
    unknown.
    """
    days = rules.jump.return_days
    compounded = (
        market.sort("day")
        .with_columns(
            market_period_return=pl.col("market_return")
            .log1p()
            .rolling_sum(days, min_samples=days)
            .exp()
            - 1
        )
        .select("day", "market_period_return")
    )
    return (
        panel.join(compounded, on="day", how="left")
        .sort("stock_id", "date")
        .with_columns(
            excess_return=pl.col("adj_close") / pl.col("adj_close").shift(days).over("stock_id")
            - 1
            - pl.col("market_period_return")
        )
    )


def find_jumps(
    excess: Sequence[float | None],
    traded: Sequence[bool],
    eligible: Sequence[bool],
    threshold: float,
    rules: Definitions,
) -> list[int]:
    """Return the positions of one stock's jumps. Positions are consecutive trading days."""
    level = threshold - rules.numeric.comparison_tolerance
    found: list[int] = []
    fell_back = True
    for day, (value, has_trade, allowed) in enumerate(zip(excess, traded, eligible, strict=True)):
        if value is None or not has_trade:
            continue
        if value < level:
            fell_back = True
            continue
        waited = not found or day - found[-1] >= rules.jump.wait_days
        if allowed and waited and fell_back:
            found.append(day)
            fell_back = False
    return found


def daily_measures(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add small, excess_return and eligible to every row. Each uses that day and earlier only."""
    flagged = small_stock_flags(panel, rules)
    return excess_returns(flagged, market_returns(flagged, rules), rules).with_columns(
        eligible=pl.col("small")
        .shift(rules.jump.eligibility_lag_days)
        .over("stock_id")
        .fill_null(False)
    )


def jumps_in(table: pl.DataFrame, rules: Definitions, threshold: float) -> pl.DataFrame:
    """List the jumps of all stocks in a table made by `daily_measures`."""
    found: list[pl.DataFrame] = []
    # Every day stays in, also days with an unknown excess, so positions count trading days.
    for stock in table.partition_by("stock_id", maintain_order=True):
        positions = find_jumps(
            stock["excess_return"].to_list(),
            stock["traded"].to_list(),
            stock["eligible"].to_list(),
            threshold,
            rules,
        )
        found.append(stock[positions].select("stock_id", "date", "day", "excess_return"))
    empty = table.clear().select("stock_id", "date", "day", "excess_return")
    return pl.concat([empty, *found])


def jump_days(panel: pl.DataFrame, rules: Definitions, threshold: float) -> pl.DataFrame:
    """Run every step from the filled panel to the list of jumps, for all stocks."""
    return jumps_in(daily_measures(panel, rules), rules, threshold)
