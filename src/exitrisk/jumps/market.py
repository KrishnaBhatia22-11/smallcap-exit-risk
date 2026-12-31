"""The return of the typical small stock on each day."""

import polars as pl

from exitrisk.config import Definitions


def market_returns(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Give the median one-day return per trading day, or null if too few qualify.

    A stock counts on day t if it was small on the lagged list day and traded on t and t-1.
    """
    lag = rules.market_return.list_lag_days
    members = (
        panel.sort("stock_id", "date")
        .with_columns(
            one_day_return=pl.col("adj_close") / pl.col("adj_close").shift(1).over("stock_id") - 1,
            counts=pl.col("small").shift(lag).over("stock_id")
            & pl.col("traded")
            & pl.col("traded").shift(1).over("stock_id"),
        )
        .filter(pl.col("counts"))
        .group_by("day")
        .agg(
            pl.col("one_day_return").median().alias("market_return"),
            pl.len().cast(pl.Int64).alias("market_stocks"),
        )
    )
    days = panel.select(pl.col("day").unique().sort())
    enough = pl.col("market_stocks") >= rules.market_return.min_stocks
    return (
        days.join(members, on="day", how="left", maintain_order="left")
        .with_columns(pl.col("market_stocks").fill_null(0))
        .with_columns(market_return=pl.when(enough).then("market_return"))
    )
