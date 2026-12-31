"""Find the day on which a corporate action shows up in the price."""

import polars as pl

from exitrisk.config import Definitions


def effective_days(actions: pl.DataFrame, rows: pl.DataFrame) -> pl.DataFrame:
    """Add the first day, from the ex-date on, on which the stock really traded.

    `rows` may be source rows or a filled panel. Added no-trade rows are ignored.
    """
    real = rows.filter(pl.col("traded")) if "traded" in rows.columns else rows
    traded = real.select("stock_id", "date", effective_date="date").sort("date")
    return (
        actions.with_row_index("order")
        .sort("ex_date")
        .join_asof(
            traded,
            left_on="ex_date",
            right_on="date",
            by="stock_id",
            strategy="forward",
            check_sortedness=False,
        )
        .sort("order")
        .select(*actions.columns, "effective_date")
    )


def limit_unknown_days(actions: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """List the days on which prev_close cannot give the real price limit."""
    return (
        actions.filter(
            pl.col("type").is_in(rules.price_limit.unknown_on_ex_date_of)
            & pl.col("effective_date").is_not_null()
        )
        .select("stock_id", date="effective_date")
        .unique()
        .sort("stock_id", "date")
    )
