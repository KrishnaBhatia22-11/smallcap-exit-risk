"""Mark events inside the return window of a jump. The days after the jump are never looked at."""

import polars as pl

from exitrisk.config import Definitions

PRICE_BREAK = "price_break"


def problem_kinds(rules: Definitions) -> list[str]:
    """The events that keep a jump out of the main rates."""
    return [PRICE_BREAK, *rules.corporate_actions.exclude]


def add_problems(jumps: pl.DataFrame, events: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add one true/false column per kind of event, and `has_problem`.

    The return compares day t with day t-30, so the window is day t-29 to day t.
    """
    kinds = problem_kinds(rules)
    keys = ["stock_id", "day"]
    seen = (
        jumps.select(keys)
        .join(events.select("stock_id", "kind", event_day="day"), on="stock_id")
        .filter(
            pl.col("event_day") > pl.col("day") - rules.jump.return_days,
            pl.col("event_day") <= pl.col("day"),
        )
        .group_by(keys)
        .agg((pl.col("kind") == kind).any().alias(f"has_{kind}") for kind in kinds)
    )
    names = [f"has_{kind}" for kind in kinds]
    return (
        jumps.join(seen, on=keys, how="left", maintain_order="left")
        .with_columns(pl.col(names).fill_null(False))
        .with_columns(has_problem=pl.any_horizontal(names))
    )
