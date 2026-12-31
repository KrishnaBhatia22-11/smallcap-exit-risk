"""The trading calendar, and marked rows for days on which a stock did not trade."""

import polars as pl

from exitrisk.clean.security import security_type
from exitrisk.config import Definitions

CARRIED = {
    "adj_close": "adj_close",
    "last_raw_close": "close",
    "symbol": "symbol",
    "isin": "isin",
}


def on_trading_days(rows: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Keep the rows of dates on which at least one company traded. Funds alone are not enough."""
    is_company = security_type(rules.security) == "company"
    days = rows.filter(is_company).select(pl.col("date").unique())
    return rows.join(days, on="date", how="semi", maintain_order="left")


def trading_calendar(rows: pl.DataFrame) -> pl.DataFrame:
    """Number every date in the rows: 0, 1, 2 and so on. Remove non-trading days first."""
    return (
        rows.select(pl.col("date").unique().sort())
        .with_row_index("day")
        .select(pl.col("day").cast(pl.Int64), "date")
    )


def stock_spans(rows: pl.DataFrame) -> pl.DataFrame:
    """Give the first and last date of each stock."""
    return rows.group_by("stock_id").agg(
        pl.col("date").min().alias("first"), pl.col("date").max().alias("last")
    )


def fill_no_trade_days(
    rows: pl.DataFrame,
    calendar: pl.DataFrame,
    spans: pl.DataFrame | None = None,
    earlier: pl.DataFrame | None = None,
) -> pl.DataFrame:
    """Add a marked row for each trading day between a stock's first and last row.

    Added rows have traded = False, volume 0 and no raw prices. They carry the last adjusted
    close, raw close, symbol and ISIN forward. Only past values are used.

    To work on one year at a time, pass that year's rows and calendar, the `spans` of the whole
    history, and `earlier`: each stock's last real row from before the year.
    """
    if rows.select("stock_id", "date").is_duplicated().any():
        raise ValueError("a stock has more than one row on the same day")
    spans = stock_spans(rows) if spans is None else spans
    carried = {target: source for target, source in CARRIED.items() if source in rows.columns}
    grid = (
        spans.join_where(
            calendar, pl.col("date") >= pl.col("first"), pl.col("date") <= pl.col("last")
        )
        .select("stock_id", "date", "day")
        .sort("stock_id", "date")
    )
    before = (rows.clear() if earlier is None else earlier).select(
        "stock_id",
        *(pl.col(source).alias(f"earlier_{target}") for target, source in carried.items()),
    )
    return (
        grid.join(
            rows.with_columns(traded=pl.lit(True)),
            on=["stock_id", "date"],
            how="left",
            maintain_order="left",
        )
        .join(before, on="stock_id", how="left", maintain_order="left")
        .with_columns(
            pl.col("traded").fill_null(False),
            pl.col("volume").fill_null(0),
            *(
                pl.col(source)
                .forward_fill()
                .over("stock_id")
                .fill_null(pl.col(f"earlier_{target}"))
                .alias(target)
                for target, source in carried.items()
            ),
        )
        .drop(f"earlier_{target}" for target in carried)
        .sort("stock_id", "date")
    )
