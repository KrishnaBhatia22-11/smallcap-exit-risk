"""Turn the panel into one history per stock, as if the data ended with the panel's last day.

The saved stop labels know what happened until 2026. So the labels are worked out again here, from
the rows that are given. Everything in this file describes an outcome and must never be a feature.
"""

import polars as pl

from exitrisk.clean.identity import later_stocks
from exitrisk.clean.stops import stop_labels
from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath

CAME_BACK = "came_back_later"


def without_silent_tail(table: pl.DataFrame) -> pl.DataFrame:
    """Drop the added rows after each stock's last real trade.

    An added row exists only because the stock traded again later. If that trade lies after the last
    day of the table, the row would give it away.
    """
    last_trade = pl.col("day").filter(pl.col("traded")).max().over("stock_id")
    return table.filter(pl.col("day") <= last_trade)


def history_labels(table: pl.DataFrame, last_day: int, rules: Definitions) -> pl.DataFrame:
    """Give each company its first and last trade, its stop label and the mass-stop mark.

    `last_day` is the last trading day of the data. Only rows up to that day may be given.
    """
    latest = table["day"].max()
    if latest is not None and latest > last_day:  # type: ignore[operator]
        raise ValueError("the table has rows after the last day")
    trades = (
        table.filter(pl.col("traded"))
        .group_by("stock_id")
        .agg(
            first_traded_date=pl.col("date").min(),
            last_traded_date=pl.col("date").max(),
            silent_days_at_end=last_day - pl.col("day").max(),
        )
        .with_columns(security_type=pl.lit("company"))
        .sort("stock_id")
    )
    later = later_stocks(trades, rules)
    return stop_labels(trades.join(later, on="stock_id", how="left"), rules).sort("stock_id")


def stock_paths(table: pl.DataFrame, last_day: int, rules: Definitions) -> dict[str, StockPath]:
    """Build the history of every company. `table` comes from `jumps.build.measure`."""
    labels = {
        stock: (label, mass)
        for stock, label, mass in history_labels(table, last_day, rules)
        .select("stock_id", "stop_label", "mass_stop")
        .iter_rows()
    }
    paths = {}
    rows = without_silent_tail(table).sort("stock_id", "day")
    for stock in rows.partition_by("stock_id", maintain_order=True):
        name, first = stock["stock_id"][0], stock["day"][0]
        if stock["day"][-1] != first + stock.height - 1:
            raise ValueError(f"{name} does not have one row for each trading day")
        label, mass = labels[name]
        paths[name] = StockPath(
            first_day=first,
            adj_close=stock["adj_close"].to_list(),
            traded=stock["traded"].to_list(),
            upper_locked=stock["upper_locked"].to_list(),
            lower_locked=stock["lower_locked"].to_list(),
            low_confidence=stock["locked_low_confidence"].to_list(),
            market_days=last_day + 1,
            came_back_later=label == CAME_BACK,
            mass_stop=mass,
        )
    return paths
