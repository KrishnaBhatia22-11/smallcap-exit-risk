"""Count the jumps that the doubtful days and the demergers keep out of the main results.

Only the 30 days of the return are looked at, up to the jump day. The days after a jump belong to
Phase 4, so more jumps can leave there.
"""

from dataclasses import dataclass

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.problems import PRICE_BREAK, add_problems

DEMERGERS = ("adjusted_demerger", "unadjusted_demerger", "unclear_demerger")


@dataclass(frozen=True)
class Affected:
    """`groups` has one row per kind of day, and `jumps` one row per jump and day."""

    groups: pl.DataFrame
    jumps: pl.DataFrame
    either: int


def inside_the_rise(jumps: pl.DataFrame, days: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The listed days that lie in the 30 days of a jump's return, one row per jump and day."""
    return (
        jumps.select("stock_id", "symbol", "date", "day")
        .join(
            days.select("stock_id", "type", event_date="date", event_day="day"),
            on="stock_id",
        )
        .filter(
            pl.col("event_day") > pl.col("day") - rules.jump.return_days,
            pl.col("event_day") <= pl.col("day"),
        )
        .sort("day", "stock_id", "event_day", "type")
    )


def affected_jumps(
    jumps: pl.DataFrame, events: pl.DataFrame, doubtful: pl.DataFrame, rules: Definitions
) -> Affected:
    """Count jumps with a doubtful day or a demerger in their 30 days.

    `only reason` counts the jumps that have no other problem there. They would be in the main
    results if this kind of day did not count.
    """
    keys = ["stock_id", "day"]
    only_listed = doubtful.filter(~pl.col("already_a_break")).with_columns(kind=pl.lit(PRICE_BREAK))
    is_demerger = pl.col("kind").is_in(DEMERGERS)
    parts = {
        "doubtful day": (
            doubtful,
            events.join(only_listed, on=["stock_id", "day", "kind"], how="anti"),
        ),
        "demerger, adjusted by the publisher": (
            events.filter(pl.col("kind") == DEMERGERS[0]).with_columns(type="kind"),
            events.filter(pl.col("kind") != DEMERGERS[0]),
        ),
        "demerger, not adjusted or unclear": (
            events.filter(pl.col("kind").is_in(DEMERGERS[1:])).with_columns(type="kind"),
            events.filter(~pl.col("kind").is_in(DEMERGERS[1:])),
        ),
        "any demerger": (
            events.filter(is_demerger).with_columns(type="kind"),
            events.filter(~is_demerger),
        ),
    }
    rows, found = [], []
    for name, (days, others) in parts.items():
        hit = inside_the_rise(jumps, days, rules)
        touched = hit.select(keys).unique()
        free = add_problems(touched, others, rules).filter(~pl.col("has_problem"))
        rows.append(
            {
                "kind of day": name,
                "days in train and tune": days.height,
                "jumps with one in their 30 days": touched.height,
                "only reason to leave them out": free.height,
            }
        )
        if name != "any demerger":
            found.append(hit.with_columns(why=pl.lit(name)))
    together = pl.concat(found)
    return Affected(
        groups=pl.DataFrame(rows),
        jumps=together.sort("day", "stock_id", "event_day").select(
            "symbol", jump="date", why="why", its_date="event_date", detail="type"
        ),
        either=together.select(keys).unique().height,
    )
