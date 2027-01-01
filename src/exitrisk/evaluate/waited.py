"""Find jumps that had to wait out the 61 days. Open decision 44 counts them as an extra check."""

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.detect import in_a_jump


def waited_jumps(table: pl.DataFrame, jumps: pl.DataFrame, rules: Definitions) -> list[bool]:
    """True for a jump whose stock was in a jump on its last traded day before, and not too new.

    Such a stock could have had its jump earlier. Only the wait after its last jump held it back. If
    it could not have one because it was not small 30 days before, the jump is `late` instead.
    """
    inside = in_a_jump(rules, rules.jump.excess_threshold).fill_null(False)
    seen = (
        table.sort("stock_id", "day")
        .with_columns(ready=pl.when(pl.col("traded")).then(inside & pl.col("eligible")))
        .with_columns(waited=pl.col("ready").forward_fill().shift(1).over("stock_id"))
        .select("stock_id", "day", pl.col("waited").fill_null(False))
    )
    keys = ["stock_id", "day"]
    rows = jumps.select(keys).join(seen, on=keys, how="left", maintain_order="left")
    return rows["waited"].to_list()
