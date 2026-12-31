"""Find jumps. Nothing here may look at a day after the jump day."""

from collections.abc import Sequence

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.market import market_returns
from exitrisk.jumps.small import small_stock_flags


def excess_returns(panel: pl.DataFrame, market: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add each stock's own return over the jump period, and the same minus the market return.

    Both are null until the stock has enough days. The excess is null too if the market return is
    unknown.
    """
    days = rules.jump.return_days
    before = pl.col("adj_close").shift(days).over("stock_id")
    return (
        panel.join(market.select("day", "market_period_return"), on="day", how="left")
        .sort("stock_id", "date")
        .with_columns(stock_return=pl.col("adj_close") / before - 1)
        .with_columns(excess_return=pl.col("stock_return") - pl.col("market_period_return"))
    )


def in_a_jump(rules: Definitions, threshold: float) -> pl.Expr:
    """True if both the own return and the excess return are high enough on that day.

    Null means unknown, because the market return is unknown. `threshold` is the line for the excess
    return. The own return has the same line in every run.
    """
    noise = rules.numeric.comparison_tolerance
    own = pl.col("stock_return") >= rules.jump.own_threshold - noise
    excess = pl.col("excess_return") >= threshold - noise
    return pl.when(pl.col("excess_return").is_not_null()).then(own & excess)


def find_jumps(
    in_jump: Sequence[bool | None],
    traded: Sequence[bool],
    eligible: Sequence[bool],
    rules: Definitions,
) -> list[int]:
    """Return the positions of one stock's jumps. Positions are consecutive trading days."""
    found: list[int] = []
    fell_back = True
    for day, (inside, has_trade, allowed) in enumerate(zip(in_jump, traded, eligible, strict=True)):
        if inside is None or not has_trade:
            continue
        if not inside:
            fell_back = True
            continue
        waited = not found or day - found[-1] >= rules.jump.wait_days
        if allowed and waited and fell_back:
            found.append(day)
            fell_back = False
    return found


def daily_measures(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add small, both returns and eligible to every row. Each uses that day and earlier only."""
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
    marked = table.with_columns(inside=in_a_jump(rules, threshold))
    # Every day stays in, also days with an unknown excess, so positions count trading days.
    for stock in marked.partition_by("stock_id", maintain_order=True):
        positions = find_jumps(
            stock["inside"].to_list(),
            stock["traded"].to_list(),
            stock["eligible"].to_list(),
            rules,
        )
        found.append(stock[positions].select("stock_id", "date", "day", "excess_return"))
    empty = table.clear().select("stock_id", "date", "day", "excess_return")
    return pl.concat([empty, *found])


def jump_days(panel: pl.DataFrame, rules: Definitions, threshold: float) -> pl.DataFrame:
    """Run every step from the filled panel to the list of jumps, for all stocks."""
    return jumps_in(daily_measures(panel, rules), rules, threshold)
