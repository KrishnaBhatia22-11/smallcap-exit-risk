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
    """List the days on which prev_close cannot give the real price limit.

    These are ex-dates of splits, bonuses, demergers and rights issues, and of large dividends. All
    dividends of a stock on one day are added together. If an amount is missing, the dividend may
    have been large, so the limit is unknown.
    """
    is_dividend = pl.col("type") == "dividend"
    keys = ["stock_id", "effective_date"]
    amount = pl.col("cash_amount").filter(is_dividend).sum().over(keys)
    missing = (is_dividend & pl.col("cash_amount").is_null()).any().over(keys)
    smallest = rules.price_limit.unknown_dividend_fraction - rules.numeric.comparison_tolerance
    large = missing | (amount / pl.col("last_raw_close") >= smallest).fill_null(True)
    return (
        actions.filter(pl.col("effective_date").is_not_null())
        .filter(
            pl.col("type").is_in(rules.price_limit.unknown_on_ex_date_of) | (is_dividend & large)
        )
        .select("stock_id", date="effective_date")
        .unique()
        .sort("stock_id", "date")
    )
