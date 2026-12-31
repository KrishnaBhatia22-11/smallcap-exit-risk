"""How much independent evidence the jumps hold, and how good their matches are."""

from dataclasses import dataclass

import polars as pl

from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings
from exitrisk.jumps.comparison import candidates, with_match_values
from exitrisk.jumps.periods import first_possible_jump_day, jump_period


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


def by_result_group(jumps: pl.DataFrame) -> pl.DataFrame:
    """Count the jumps of each group of trapped results: main, cheap and earlier."""
    return (
        jumps.group_by(group="result_group")
        .agg(
            pl.len().cast(pl.Int64).alias("jumps"),
            pl.col("stock_id").n_unique().cast(pl.Int64).alias("stocks"),
            (~pl.col("has_problem")).sum().cast(pl.Int64).alias("jumps without a problem"),
        )
        .sort("jumps", descending=True)
    )


def matches_in_group(
    jumps: pl.DataFrame, matches: pl.DataFrame, table: pl.DataFrame, rules: Definitions
) -> tuple[int, int, int, int]:
    """Look at the matches of main jumps, by the match's own raw close on the jump day.

    Given are the main jumps with a match, those that keep one in the main group, their matches, and
    the matches that are in the main group too.
    """
    keys = ["stock_id", "day"]
    main = jumps.filter(pl.col("result_group") == "main").select(keys)
    close = table.select("day", match_id="stock_id", its_close="last_raw_close")
    pairs = (
        matches.join(main, on=keys, how="semi")
        .join(close, on=["match_id", "day"], how="left")
        .with_columns(same=pl.col("its_close") >= rules.periods.trapped_main_min_raw_close)
    )
    kept = pairs.filter("same")
    return (
        pairs.select(keys).unique().height,
        kept.select(keys).unique().height,
        pairs.height,
        kept.height,
    )


def usable_days(calendar: pl.DataFrame, periods: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Count per year the trading days on which a jump could be found and kept."""
    first = first_possible_jump_day(rules)
    kept = [day >= first and jump_period(day, periods)[1] for day in calendar["day"].to_list()]
    return (
        calendar.with_columns(kept=pl.Series(kept, dtype=pl.Boolean))
        .group_by(year=pl.col("date").dt.year())
        .agg(pl.col("kept").sum().cast(pl.Int64).alias("days on which a jump could count"))
        .sort("year")
    )


def market_by_year(market: pl.DataFrame) -> pl.DataFrame:
    """Stocks used in the market return, and the average 30-day return, per year."""
    used = pl.col("market_stocks")
    return (
        market.group_by(year=pl.col("date").dt.year())
        .agg(
            pl.len().cast(pl.Int64).alias("trading days"),
            pl.col("market_period_return").is_null().sum().cast(pl.Int64).alias("unknown days"),
            used.min().alias("fewest stocks"),
            used.median().alias("usual stocks"),
            used.max().alias("most stocks"),
            pl.col("market_period_return").mean().alias("average 30-day return"),
        )
        .sort("year")
    )


def market_extremes(
    market: pl.DataFrame, wanted: int, apart: int
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The biggest 30-day rises and falls.

    Days beside each other share most of their 30 days. So each listed day is at least `apart`
    trading days away from the others in its list.
    """
    known = market.filter(pl.col("market_period_return").is_not_null()).select(
        "date", "day", "market_period_return", "market_stocks"
    )

    def pick(largest_first: bool) -> pl.DataFrame:
        picked: list[int] = []
        ordered = known.sort(["market_period_return", "day"], descending=[largest_first, False])
        for day in ordered["day"].to_list():
            if len(picked) < wanted and all(abs(day - other) >= apart for other in picked):
                picked.append(day)
        return ordered.filter(pl.col("day").is_in(picked)).drop("day")

    return pick(True), pick(False)
