"""Find price breaks that no adjustment explains."""

import polars as pl

from exitrisk.config import Definitions


def price_steps(rows: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Compare each open with the last close, after adjustment, and flag unexplained breaks.

    An adjusted action explains a break only if the step is small once the adjustment is applied.
    Rows must be real trades. A stock's first row has nothing to compare with, so it is not a break.
    """
    ratio, tolerance = rules.price_break.ratio, rules.numeric.comparison_tolerance
    last_adjusted = pl.col("adj_close").shift(1).over("stock_id")
    step = pl.col("open") * pl.col("adj_factor_cumulative") / last_adjusted
    return (
        rows.sort("stock_id", "date")
        .with_columns(
            last_traded_date=pl.col("date").shift(1).over("stock_id"),
            last_adj_close=last_adjusted,
            open_step=step,
        )
        .with_columns(
            price_break=(
                (pl.col("open_step") >= ratio - tolerance)
                | (pl.col("open_step") <= 1 / ratio + tolerance)
            ).fill_null(False)
        )
    )


def leftover_breaks(actions: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Mark adjusted actions after which the opening step is still too large.

    `step_left` is the open on the effective day divided by the last adjusted close.
    """
    limit, tolerance = rules.price_break.leftover_ratio, rules.numeric.comparison_tolerance
    step = pl.col("step_left")
    return actions.with_columns(
        leftover_break=(
            (pl.col("status") == "adjusted")
            & ((step > limit + tolerance) | (step < 1 / limit - tolerance))
        ).fill_null(False)
    )
