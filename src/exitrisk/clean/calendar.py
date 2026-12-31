"""The trading calendar, and marked rows for days on which a stock did not trade."""

import polars as pl

CARRIED = {"adj_close": "adj_close", "close": "last_raw_close"}


def trading_calendar(rows: pl.DataFrame) -> pl.DataFrame:
    """Number every date on which anything traded: 0, 1, 2 and so on."""
    return (
        rows.select(pl.col("date").unique().sort())
        .with_row_index("day")
        .select(pl.col("day").cast(pl.Int64), "date")
    )


def fill_no_trade_days(rows: pl.DataFrame, calendar: pl.DataFrame) -> pl.DataFrame:
    """Add a marked row for each trading day between a stock's first and last row.

    Added rows have traded = False, volume 0 and no raw prices. They carry the last adjusted
    close and the last raw close forward. Only past values are used.
    """
    if rows.select("stock_id", "date").is_duplicated().any():
        raise ValueError("a stock has more than one row on the same day")
    spans = rows.group_by("stock_id").agg(
        pl.col("date").min().alias("first"), pl.col("date").max().alias("last")
    )
    grid = (
        spans.join_where(
            calendar, pl.col("date") >= pl.col("first"), pl.col("date") <= pl.col("last")
        )
        .select("stock_id", "date", "day")
        .sort("stock_id", "date")
    )
    return (
        grid.join(
            rows.with_columns(traded=pl.lit(True)),
            on=["stock_id", "date"],
            how="left",
            maintain_order="left",
        )
        .with_columns(
            pl.col("traded").fill_null(False),
            pl.col("volume").fill_null(0),
            *(
                pl.col(source).forward_fill().over("stock_id").alias(target)
                for source, target in CARRIED.items()
            ),
        )
        .sort("stock_id", "date")
    )
