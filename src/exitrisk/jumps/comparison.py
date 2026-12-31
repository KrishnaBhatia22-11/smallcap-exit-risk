"""Find similar small stocks that did not jump, for each jump. No later day is ever used."""

import polars as pl

from exitrisk.config import Definitions
from exitrisk.features.activity import normal_turnover


def with_match_values(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add the two values that a match is made on, both known 30 trading days before the day."""
    return table.sort("stock_id", "date").with_columns(
        match_turnover=normal_turnover(rules),
        match_close=pl.col("last_raw_close")
        .shift(rules.jump.eligibility_lag_days)
        .over("stock_id"),
    )


def candidates(
    table: pl.DataFrame, jumps: pl.DataFrame, rules: Definitions, threshold: float
) -> pl.DataFrame:
    """List each stock and day that may be matched with a jump on that day.

    The stock was small 30 days before, traded that day, had a known excess return below the
    threshold, and had no jump from 60 days before up to that day. A later jump changes nothing.
    """
    level = threshold - rules.numeric.comparison_tolerance
    own_jumps = jumps.select("stock_id", "day", last_jump="day").sort("day")
    return (
        table.filter(
            pl.col("eligible")
            & pl.col("traded")
            & (pl.col("excess_return") < level).fill_null(False)
        )
        .sort("day")
        .join_asof(own_jumps, on="day", by="stock_id", strategy="backward", check_sortedness=False)
        .filter(
            (pl.col("day") - pl.col("last_jump") > rules.comparison.no_jump_days).fill_null(True)
        )
        .select("day", "match_turnover", "match_close", match_id="stock_id")
    )


def find_matches(
    table: pl.DataFrame, jumps: pl.DataFrame, rules: Definitions, threshold: float
) -> pl.DataFrame:
    """Give each jump its nearest candidates, at most five. A jump without any has no row.

    `table` comes from `daily_measures`, and `jumps` from `jumps_in` with the same threshold.
    """
    valued = with_match_values(table, rules)
    tolerance = rules.numeric.comparison_tolerance
    furthest = pl.lit(rules.comparison.max_factor).log() + tolerance
    own = valued.select("stock_id", "day", own_turnover="match_turnover", own_close="match_close")
    return (
        jumps.select("stock_id", "date", "day")
        .join(own, on=["stock_id", "day"])
        .join(candidates(valued, jumps, rules, threshold), on="day")
        .filter(
            # A comparison with an empty value is not true, so unknown values never match.
            *(
                pl.col(name) > 0
                for name in ("own_turnover", "own_close", "match_turnover", "match_close")
            ),
        )
        .with_columns(
            turnover_distance=(pl.col("match_turnover") / pl.col("own_turnover")).log().abs(),
            close_distance=(pl.col("match_close") / pl.col("own_close")).log().abs(),
        )
        .filter((pl.col("turnover_distance") <= furthest) & (pl.col("close_distance") <= furthest))
        .with_columns(distance=pl.col("turnover_distance") + pl.col("close_distance"))
        # Rounding keeps computer noise from deciding a tie.
        .with_columns(rounded=(pl.col("distance") / tolerance).round())
        .sort("stock_id", "day", "rounded", "match_id")
        .with_columns(rank=pl.int_range(1, pl.len() + 1).over("stock_id", "day"))
        .filter(pl.col("rank") <= rules.comparison.max_matches)
        .select(
            "stock_id",
            "date",
            "day",
            "match_id",
            "rank",
            "turnover_distance",
            "close_distance",
            "distance",
        )
    )
