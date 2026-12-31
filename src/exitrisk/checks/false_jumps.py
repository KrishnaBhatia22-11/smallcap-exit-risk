"""Look for jumps that may not be real rises. Every one is flagged and counted, never removed."""

import polars as pl

from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings


def add_doubts(
    jumps: pl.DataFrame, table: pl.DataFrame, rules: Definitions, settings: JumpCheckSettings
) -> pl.DataFrame:
    """Add what makes each jump doubtful. Everything is known on the jump day.

    `one_day_share` is the largest one-day rise divided by the whole rise, both as logarithms, so
    that days add up. It is empty if the stock itself did not rise.

    `late` means: on its last traded day before the jump day the stock was already at the jump
    threshold, but could not have a jump, because it did not count as small 30 days earlier.
    """
    days = rules.jump.return_days
    first_possible = rules.small_stock.min_history_days + rules.jump.eligibility_lag_days
    step = (pl.col("adj_close") / pl.col("adj_close").shift(1).over("stock_id")).log()
    known_move = pl.when(pl.col("traded") & pl.col("limit_known") & (pl.col("prev_close") > 0))
    noise = rules.numeric.comparison_tolerance
    largest = max(rules.price_limit.levels) + settings.beyond_margin + noise
    before = pl.col("last_raw_close").shift(1).over("stock_id")
    high = pl.col("excess_return") >= rules.jump.excess_threshold - noise
    missed = pl.when(pl.col("traded")).then((high & ~pl.col("eligible")).fill_null(False))
    measured = (
        table.sort("stock_id", "date")
        .with_columns(
            step=step,
            history=pl.int_range(1, pl.len() + 1).over("stock_id"),
            beyond=known_move.then(
                (pl.col("close") / pl.col("prev_close") - 1).abs() > largest
            ).fill_null(False),
            other_close=(
                pl.col("traded")
                & (pl.col("prev_close") > 0)
                & ((pl.col("prev_close") / before - 1).abs() > settings.previous_close_gap)
            ).fill_null(False),
            late=missed.forward_fill().shift(1).over("stock_id").fill_null(False),
        )
        .with_columns(
            largest_step=pl.col("step").rolling_max(days, min_samples=days).over("stock_id"),
            no_trade_days=(~pl.col("traded"))
            .cast(pl.Int64)
            .rolling_sum(days, min_samples=days)
            .over("stock_id"),
            moves_beyond_limit=pl.col("beyond")
            .cast(pl.Int64)
            .rolling_sum(days, min_samples=days)
            .over("stock_id"),
            other_closes=pl.col("other_close")
            .cast(pl.Int64)
            .rolling_sum(days, min_samples=days)
            .over("stock_id"),
            days_after_first_possible=pl.col("history") - first_possible,
        )
        .select(
            "stock_id",
            "day",
            "largest_step",
            "no_trade_days",
            "moves_beyond_limit",
            "other_closes",
            "days_after_first_possible",
            "late",
        )
    )
    whole = pl.col("stock_return").log1p()
    return (
        jumps.join(measured, on=["stock_id", "day"], how="left", maintain_order="left")
        .with_columns(
            one_day_share=pl.when(whole > 0).then(pl.col("largest_step") / whole),
            low_price=pl.col("last_raw_close") < settings.low_price,
        )
        .with_columns(
            one_day=(pl.col("one_day_share") >= settings.one_day_share).fill_null(False),
            quiet=pl.col("no_trade_days") >= settings.quiet_days,
            early=pl.col("days_after_first_possible") <= settings.early_days,
            beyond_limit=pl.col("moves_beyond_limit") > 0,
            other_close=pl.col("other_closes") > 0,
        )
        .drop("largest_step")
    )


def groups(settings: JumpCheckSettings) -> dict[str, str]:
    """The groups to report: the column and its name in simple words."""
    return {
        "has_problem": "a price break, rights issue, unadjusted demerger or merger in the 30 days",
        "is_flagged": "an adjusted demerger or a buyback in the 30 days",
        "other_close": "the source's previous close is not the last close we have",
        "one_day": f"one day gave {settings.one_day_share:.0%} or more of the rise",
        "quiet": f"{settings.quiet_days} or more days without a trade in the 30 days",
        "beyond_limit": "a day moved more than 20% although its limit counts as known",
        "low_price": f"raw close under Rs {settings.low_price:g}",
        "early": f"within {settings.early_days} trading days of the first possible day",
        "late": "seen late: already high the day before, but not yet allowed to be a jump",
    }


def group_counts(doubted: pl.DataFrame, settings: JumpCheckSettings) -> pl.DataFrame:
    """Count jumps and stocks in each group, and the jumps that no group flags."""
    names = groups(settings)
    rows = []
    for column, text in names.items():
        inside = doubted.filter(pl.col(column))
        rows.append((text, inside.height, inside["stock_id"].n_unique()))
    clean = doubted.filter(~pl.any_horizontal(list(names)))
    rows.append(("in none of these groups", clean.height, clean["stock_id"].n_unique()))
    return pl.DataFrame(
        rows,
        schema={"group": pl.String, "jumps": pl.Int64, "stocks": pl.Int64},
        orient="row",
    ).with_columns(share=pl.col("jumps") / max(doubted.height, 1))


def reasons(row: dict[str, object], settings: JumpCheckSettings) -> str:
    """Say in words why one jump may be doubtful."""
    found = [text for column, text in groups(settings).items() if row[column]]
    return "; ".join(found) or "none found by the checks"
