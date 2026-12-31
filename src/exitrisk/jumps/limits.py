"""Infer price limits and find days on which a stock was locked at one."""

import polars as pl

from exitrisk.config import Definitions


def limit_flags(rows: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add limit_level (negative for falls), upper_locked, lower_locked and low confidence.

    `limit_known` must be False on days when prev_close cannot give the real limit.
    """
    limit, rounding = rules.price_limit, rules.numeric.comparison_tolerance
    close, prev = pl.col("close"), pl.col("prev_close")
    usable = pl.col("traded") & pl.col("limit_known") & (prev > 0)
    tolerance = (
        pl.max_horizontal(pl.lit(limit.tolerance_rupees), prev * limit.tolerance_fraction)
        + rounding * prev
    )
    signed = [sign * level for level in sorted(limit.levels) for sign in (1, -1)]
    distances = [(close - prev * (1 + level)).abs() for level in signed]
    nearest = pl.min_horizontal(distances)
    level = pl.coalesce(
        pl.when(usable & (distance <= tolerance) & (distance == nearest)).then(pl.lit(value))
        for value, distance in zip(signed, distances, strict=True)
    )
    one_price = (pl.col("high") - pl.col("low")).abs() <= rounding * close
    locked = one_price & pl.col("limit_level").is_not_null()
    return (
        rows.with_columns(limit_level=level)
        .with_columns(
            upper_locked=(locked & (close > prev)).fill_null(False),
            lower_locked=(locked & (close < prev)).fill_null(False),
        )
        .with_columns(
            locked_low_confidence=(
                (pl.col("upper_locked") | pl.col("lower_locked"))
                & (close < limit.low_confidence_below_rupees)
            ).fill_null(False)
        )
    )
