"""The two marks of rule 26. Everything is known on the jump day, and no jump leaves the list."""

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.detect import in_a_jump


def add_marks(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add `late` and `sure_locked_days` to each row.

    `late` means: on its last traded day before, the stock was already in a jump, but it could not
    have one, because it was not small 30 days before that day.

    `sure_locked_days` counts the upper-locked days of the rise without the low-confidence ones.
    """
    waiting = in_a_jump(rules, rules.jump.excess_threshold) & ~pl.col("eligible")
    on_trades = pl.when(pl.col("traded")).then(waiting.fill_null(False))
    sure = (pl.col("upper_locked") & ~pl.col("locked_low_confidence")).cast(pl.Int64)
    return table.sort("stock_id", "date").with_columns(
        late=on_trades.forward_fill().shift(1).over("stock_id").fill_null(False),
        sure_locked_days=sure.rolling_sum(rules.activity.rise_days, min_samples=1).over("stock_id"),
    )


def heavy_only_cheap_locks(rules: Definitions) -> pl.Expr:
    """True if a stock is heavy only because of upper-locked days at a very low price."""
    needed = rules.activity.upper_locked_days
    enough = rules.activity.turnover_multiple - rules.numeric.comparison_tolerance
    busy = (pl.col("turnover_multiple") >= enough).fill_null(False)
    return (
        (pl.col("upper_locked_days") >= needed) & (pl.col("sure_locked_days") < needed) & ~busy
    ).fill_null(False)
