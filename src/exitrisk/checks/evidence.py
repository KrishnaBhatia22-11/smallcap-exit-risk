"""How much independent evidence the jumps hold, and how good their matches are."""

from dataclasses import dataclass

import polars as pl

from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings
from exitrisk.jumps.comparison import candidates, with_match_values


@dataclass(frozen=True)
class Spread:
    """How the jumps are spread over time and over stocks."""

    jumps: int
    stocks: int
    months_with_jumps: int
    busiest: list[tuple[str, int]]
    busiest_share: float
    frequent: list[tuple[str, int]]
    frequent_share: float
    after_problems: int
    after_problems_stocks: int
    since_trapped_start: int
    since_trapped_start_clean: int


def by_year(jumps: pl.DataFrame) -> pl.DataFrame:
    """Count jumps and stocks per period and year."""
    return (
        jumps.group_by("period", year=pl.col("date").dt.year())
        .agg(
            pl.len().cast(pl.Int64).alias("jumps"),
            pl.col("stock_id").n_unique().cast(pl.Int64).alias("stocks"),
        )
        .sort("year")
    )


def by_month(jumps: pl.DataFrame) -> pl.DataFrame:
    """Count jumps per calendar month, busiest first."""
    return (
        jumps.group_by(month=pl.col("date").dt.strftime("%Y-%m"))
        .agg(pl.len().cast(pl.Int64).alias("jumps"))
        .sort(["jumps", "month"], descending=[True, False])
    )


def spread(jumps: pl.DataFrame, rules: Definitions, settings: JumpCheckSettings) -> Spread:
    """Measure how much the jumps lean on a few months or a few stocks."""
    months = by_month(jumps)
    often = (
        jumps.group_by("stock_id")
        .agg(pl.col("symbol").last(), pl.len().cast(pl.Int64).alias("jumps"))
        .sort(["jumps", "stock_id"], descending=[True, False])
        .head(settings.frequent_stocks)
    )
    busiest = months.head(settings.busiest_months)
    total = max(jumps.height, 1)
    clean = jumps.filter(~pl.col("has_problem"))
    since = pl.col("date") >= rules.periods.trapped_main_from
    return Spread(
        jumps=jumps.height,
        stocks=jumps["stock_id"].n_unique(),
        months_with_jumps=months.height,
        busiest=[(month, count) for month, count in busiest.iter_rows()],
        busiest_share=int(busiest["jumps"].sum()) / total,
        frequent=[(name, count) for name, count in often.select("symbol", "jumps").iter_rows()],
        frequent_share=int(often["jumps"].sum()) / total,
        after_problems=clean.height,
        after_problems_stocks=clean["stock_id"].n_unique(),
        since_trapped_start=jumps.filter(since).height,
        since_trapped_start_clean=clean.filter(since).height,
    )


@dataclass(frozen=True)
class MatchQuality:
    """How many matches the jumps have, and how alike they are."""

    counts: pl.DataFrame
    ratios: pl.DataFrame
    without: pl.DataFrame
    candidates_per_jump: float


def match_quality(
    jumps: pl.DataFrame,
    every_jump: pl.DataFrame,
    matches: pl.DataFrame,
    table: pl.DataFrame,
    rules: Definitions,
) -> MatchQuality:
    """Compare jumps with their matches on the values known 30 days before."""
    keys = ["stock_id", "day"]
    most = rules.comparison.max_matches
    valued = with_match_values(table, rules).select(*keys, "match_turnover", "match_close")
    number = (
        jumps.select(keys)
        .join(matches.group_by(keys).agg(pl.len().alias("found")), on=keys, how="left")
        .with_columns(pl.col("found").fill_null(0))
        .join(valued, on=keys, how="left")
        .with_columns(
            matches=pl.when(pl.col("found") == 0)
            .then(pl.lit("0"))
            .when(pl.col("found") == most)
            .then(pl.lit(str(most)))
            .otherwise(pl.lit(f"1 to {most - 1}"))
        )
    )
    middle = [
        pl.col("match_turnover").median().alias("typical turnover, rupees a day"),
        pl.col("match_close").median().alias("typical raw close"),
    ]
    size = pl.len().cast(pl.Int64).alias("jumps")
    counts = number.group_by("matches").agg(size, *middle).sort("matches")
    pairs = matches.join(valued, on=keys).join(
        valued.rename(
            {"stock_id": "match_id", "match_turnover": "its_turnover", "match_close": "its_close"}
        ),
        on=["match_id", "day"],
    )
    ratios = pl.concat(
        [
            pairs.select(
                pl.lit(name).alias("match divided by jump"),
                *(
                    ratio.quantile(share, "linear").alias(text)
                    for share, text in ((0.1, "10%"), (0.5, "middle"), (0.9, "90%"))
                ),
            )
            for name, ratio in (
                ("turnover", pl.col("its_turnover") / pl.col("match_turnover")),
                ("raw close", pl.col("its_close") / pl.col("match_close")),
            )
        ]
    )
    nothing = number.filter(pl.col("found") == 0)
    reason = (
        pl.when((pl.col("match_turnover") > 0).fill_null(False))
        .then(pl.lit("no similar stock that day"))
        .when(pl.col("match_turnover") == 0)
        .then(pl.lit("its normal turnover is 0"))
        .otherwise(pl.lit("its normal turnover is unknown: too little history"))
    )
    offered = (
        candidates(
            with_match_values(table, rules),
            every_jump,
            rules,
            rules.jump.excess_threshold,
        )
        .group_by("day")
        .agg(pl.len().alias("offered"))
    )
    middle_offer = jumps.join(offered, on="day", how="left")["offered"].fill_null(0).median()
    assert isinstance(middle_offer, float | int)
    return MatchQuality(
        counts=counts,
        ratios=ratios,
        without=nothing.group_by(reason.alias("reason")).agg(size, *middle).sort("reason"),
        candidates_per_jump=float(middle_offer),
    )


def market_by_year(market: pl.DataFrame) -> pl.DataFrame:
    """Stocks used in the market return, per year."""
    used = pl.col("market_stocks")
    return (
        market.group_by(year=pl.col("date").dt.year())
        .agg(
            pl.len().cast(pl.Int64).alias("trading days"),
            pl.col("market_return").is_null().sum().cast(pl.Int64).alias("unknown days"),
            used.min().alias("fewest stocks"),
            used.median().alias("usual stocks"),
            used.max().alias("most stocks"),
            (pl.col("market_return").log1p().sum().exp() - 1).alias("return of the year"),
        )
        .sort("year")
    )


def market_extremes(market: pl.DataFrame, days: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The biggest rises and the biggest falls."""
    known = market.filter(pl.col("market_return").is_not_null()).select(
        "date", "market_return", "market_stocks"
    )
    return (
        known.sort("market_return", descending=True).head(days),
        known.sort("market_return").head(days),
    )
