"""Questions that came up only after the first real run. They change no rule and no jump.

They are kept apart, so that nobody mistakes them for checks that were planned in advance.
"""

from dataclasses import dataclass

import polars as pl

from exitrisk.checks.limits import match_rates
from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import jump_period, period_table


@dataclass(frozen=True)
class MarketLine:
    """The market return of the rule against the middle 30-day return of the same stocks."""

    days: int
    linked: float
    direct: float
    linked_too_low: float
    jumps: int
    jumps_direct: int
    in_both: int
    own_rise_below: int


def direct_returns(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The middle 30-day return per day of stocks that could jump, if enough of them traded."""
    return (
        table.filter(
            pl.col("eligible").fill_null(False)
            & pl.col("traded")
            & pl.col("stock_return").is_not_null()
            & pl.col("market_period_return").is_not_null()
        )
        .group_by("day")
        .agg(
            pl.col("stock_return").median().alias("direct"),
            pl.col("market_period_return").first().alias("linked"),
            pl.len().alias("stocks"),
        )
        .filter(pl.col("stocks") >= rules.market_return.min_stocks)
        .sort("day")
    )


def usable(found: pl.DataFrame, periods: pl.DataFrame) -> pl.DataFrame:
    """Keep jumps that are not in the dropped days at the end of a period."""
    kept = [day for day in found["day"].unique().to_list() if jump_period(day, periods)[1]]
    return found.filter(pl.col("day").is_in(kept)).select("stock_id", "day")


def market_line(table: pl.DataFrame, calendar: pl.DataFrame, rules: Definitions) -> MarketLine:
    """Compare both ways to measure the market, and count the jumps each would give."""
    lines = direct_returns(table, rules)
    level, periods = rules.jump.excess_threshold, period_table(calendar, rules)
    other = (
        table.join(lines.select("day", "direct"), on="day", how="left")
        .with_columns(excess_return=pl.col("stock_return") - pl.col("direct"))
        .sort("stock_id", "date")
    )
    ours = usable(jumps_in(table, rules, level), periods)
    theirs = usable(jumps_in(other, rules, level), periods)
    means = lines.select(
        pl.col("linked").mean(),
        pl.col("direct").mean(),
        low=(pl.col("linked") < pl.col("direct")).mean(),
    ).row(0, named=True)
    limit = level - rules.numeric.comparison_tolerance
    return MarketLine(
        days=lines.height,
        linked=means["linked"],
        direct=means["direct"],
        linked_too_low=means["low"],
        jumps=ours.height,
        jumps_direct=theirs.height,
        in_both=ours.join(theirs, on=["stock_id", "day"], how="semi").height,
        own_rise_below=ours.join(table, on=["stock_id", "day"])
        .filter(pl.col("stock_return") < limit)
        .height,
    )


def price_bands(
    moves: pl.DataFrame, rules: Definitions, settings: JumpCheckSettings
) -> pl.DataFrame:
    """The real and fake limit matches again, split finer by price."""
    edges = [0.0, *settings.price_bands]
    parts = []
    for low, high in zip(edges, [*settings.price_bands, float("inf")], strict=True):
        name = f"Rs {low:g} or more" if high == float("inf") else f"Rs {low:g} to {high:g}"
        inside = moves.filter((pl.col("close") >= low) & (pl.col("close") < high))
        parts.append(
            match_rates(inside.with_columns(band=pl.lit(name)), rules, settings.fake_levels, "band")
        )
    return pl.concat(parts)


def adjusted_inside(
    jumps: pl.DataFrame,
    table: pl.DataFrame,
    actions: pl.DataFrame,
    rules: Definitions,
    least: float,
) -> pl.DataFrame:
    """Jumps with a large price adjustment inside the 30 days, by kind of action.

    `largest one-day move` is measured after the adjustment. A wrong adjustment would show there.
    """
    factor, price = pl.col("adj_factor_cumulative"), pl.col("adj_close")
    steps = (
        table.sort("stock_id", "date")
        .with_columns(
            change=(factor / factor.shift(1).over("stock_id") - 1).abs(),
            move=(price / price.shift(1).over("stock_id") - 1).abs(),
        )
        .filter(pl.col("change") > least)
        .select("stock_id", "date", "change", "move", step_day="day")
    )
    kinds = (
        actions.filter(pl.col("effective_date").is_not_null())
        .group_by("stock_id", date="effective_date")
        .agg(pl.col("type").unique().sort().str.join(" and ").alias("kind"))
    )
    inside = (
        jumps.select("stock_id", "day", "has_problem")
        .join(steps, on="stock_id")
        .filter(
            (pl.col("step_day") > pl.col("day") - rules.jump.return_days)
            & (pl.col("step_day") <= pl.col("day"))
        )
        .join(kinds, on=["stock_id", "date"], how="left")
        .with_columns(pl.col("kind").fill_null("no action in the data"))
    )
    return (
        inside.group_by("kind")
        .agg(
            pl.struct("stock_id", "day").n_unique().cast(pl.Int64).alias("jumps"),
            pl.col("has_problem").sum().cast(pl.Int64).alias("already marked as a problem"),
            pl.col("move").max().alias("largest one-day move"),
        )
        .sort(["jumps", "kind"], descending=[True, False])
    )


def sure_locked_jumps(
    jumps: pl.DataFrame, table: pl.DataFrame, rules: Definitions
) -> tuple[int, int]:
    """Jumps with enough upper-locked days, and how many keep enough without doubtful ones."""
    days, need = rules.jump.return_days, rules.activity.upper_locked_days
    sure = (pl.col("upper_locked") & ~pl.col("locked_low_confidence")).cast(pl.Int64)
    counted = (
        table.sort("stock_id", "date")
        .with_columns(sure=sure.rolling_sum(days, min_samples=1).over("stock_id"))
        .select("stock_id", "day", "sure")
    )
    locked = jumps.filter(pl.col("heavy_by_locked_days")).join(counted, on=["stock_id", "day"])
    return locked.height, locked.filter(pl.col("sure") >= need).height
