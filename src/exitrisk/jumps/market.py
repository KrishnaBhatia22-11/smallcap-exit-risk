"""The 30-day return of the typical small stock."""

import polars as pl

from exitrisk.config import Definitions


def market_returns(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Give the median return over the days of a jump, per trading day.

    A stock counts on day t if it was small 30 trading days before and traded on day t. The result
    is null if fewer than the needed number of stocks count.
    """
    back = rules.jump.return_days
    members = (
        panel.sort("stock_id", "date")
        .with_columns(
            own_return=pl.col("adj_close") / pl.col("adj_close").shift(back).over("stock_id") - 1,
            was_small=pl.col("small").shift(rules.jump.eligibility_lag_days).over("stock_id"),
        )
        .filter(pl.col("was_small") & pl.col("traded"))
        .group_by("day")
        .agg(
            pl.col("own_return").median().alias("market_period_return"),
            pl.len().cast(pl.Int64).alias("market_stocks"),
        )
    )
    days = panel.select(pl.col("day").unique().sort())
    enough = pl.col("market_stocks") >= rules.market_return.min_stocks
    return (
        days.join(members, on="day", how="left", maintain_order="left")
        .with_columns(pl.col("market_stocks").fill_null(0))
        .with_columns(market_period_return=pl.when(enough).then("market_period_return"))
    )
