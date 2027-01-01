"""Turn the outcomes of Phase 4 into answers for training. They all know the future."""

import polars as pl

from exitrisk.outcomes.build import NOTE, WARNING
from exitrisk.outcomes.windows import FUTURE

__all__ = ["FUTURE", "LABELS", "NOTE", "WARNING", "training_labels"]

IN_RATES, CRASHED, TRAPPED = FUTURE + "in_main_rates", FUTURE + "crashed", FUTURE + "trapped"
LABELS = (IN_RATES, CRASHED, TRAPPED)
MAIN_GROUP = "main"


def training_labels(outcomes: pl.DataFrame) -> pl.DataFrame:
    """One row per jump, with the same jumps as the main results of Phase 4.

    A crash is known for every jump in the main rates. Trapped is known only in the main group and
    without weekly windows. Every other answer is empty, which means "do not use", not "no".
    """
    left_out = pl.any_horizontal(
        FUTURE + "other_action", FUTURE + "demerger", FUTURE + "price_break"
    )
    used = (pl.col(FUTURE + "status") == "complete") & ~left_out
    main = used & (pl.col("result_group") == MAIN_GROUP) & ~pl.col(FUTURE + "weekly")
    return outcomes.select(
        "stock_id",
        "day",
        used.alias(IN_RATES),
        pl.when(used).then(CRASHED).alias(CRASHED),
        pl.when(main).then(TRAPPED).alias(TRAPPED),
    )
