"""Test the worked-out price limits. The data has no real limits, so we look for their traces."""

from dataclasses import dataclass

import polars as pl

from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings
from exitrisk.jumps.limits import limit_flags

ALL = "all days"


@dataclass(frozen=True)
class Verdict:
    """How far the worked-out limits can be trusted."""

    word: str
    luck: float
    worst_group: str
    worst_luck: float


def daily_moves(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Trades with a known limit day and a previous close, with the move of the day."""
    low = rules.price_limit.low_confidence_below_rupees
    return (
        table.filter(pl.col("traded") & pl.col("limit_known") & (pl.col("prev_close") > 0))
        .with_columns(
            move=pl.col("close") / pl.col("prev_close") - 1,
            year=pl.col("date").dt.year().cast(pl.String),
            price=pl.when(pl.col("close") < low)
            .then(pl.lit(f"under Rs {low:g}"))
            .otherwise(pl.lit(f"Rs {low:g} or more")),
        )
        .with_columns(every=pl.lit(ALL))
    )


def bunching(moves: pl.DataFrame, levels: list[float], settings: JumpCheckSettings) -> pl.DataFrame:
    """Compare how many moves sit at a level with how many sit a little beside it.

    1 means nothing special. 5 means five times as many moves as beside it.
    """
    near, far = settings.bunch_ring
    rows = []
    for level in levels:
        for sign, direction in ((1, "up"), (-1, "down")):
            away = (pl.col("move") - sign * level).abs()
            at, beside = moves.select(
                (away <= settings.bunch_width).sum().alias("at"),
                away.is_between(near, far).sum().alias("beside"),
            ).row(0)
            expected = beside * settings.bunch_width / (far - near)
            rows.append(
                {
                    "level": f"{level:.0%}",
                    "direction": direction,
                    "moves at the level": at,
                    "expected without a limit": round(expected),
                    "times as many": at / expected if expected else None,
                }
            )
    return pl.DataFrame(rows)


def with_levels(rules: Definitions, levels: list[float]) -> Definitions:
    """Copy the rules with other price limits. Used only to try fake limits."""
    limit = rules.price_limit.model_copy(update={"levels": levels})
    return rules.model_copy(update={"price_limit": limit})


def match_rates(
    moves: pl.DataFrame, rules: Definitions, fake_levels: list[float], group: str
) -> pl.DataFrame:
    """Count one-price days that match a real limit, and that match a fake one.

    A one-price day has the same high and low, and closed above or below the previous close. The
    luck rate is the number of fake matches divided by the number of real ones. It is not the share
    of wrong matches: a day that matches both may still have been at a real limit.
    """
    rounding = rules.numeric.comparison_tolerance
    one_price = moves.filter(
        ((pl.col("high") - pl.col("low")).abs() <= rounding * pl.col("close"))
        & (pl.col("close") != pl.col("prev_close"))
    )
    locked = pl.col("upper_locked") | pl.col("lower_locked")
    fake = limit_flags(one_price, with_levels(rules, fake_levels)).select(fake=locked)
    return (
        limit_flags(one_price, rules)
        .with_columns(real=locked)
        .hstack(fake)
        .group_by(pl.col(group).alias("group"))
        .agg(
            pl.len().cast(pl.Int64).alias("one-price days"),
            pl.col("real").sum().cast(pl.Int64).alias("match a real limit"),
            pl.col("fake").sum().cast(pl.Int64).alias("match a fake limit"),
            (pl.col("real") & pl.col("fake")).sum().cast(pl.Int64).alias("match both"),
        )
        .with_columns(
            (pl.col("match a real limit") / pl.col("one-price days")).alias("real share"),
            (pl.col("match a fake limit") / pl.col("one-price days")).alias("fake share"),
            pl.when(pl.col("match a real limit") > 0)
            .then(pl.col("match a fake limit") / pl.col("match a real limit"))
            .alias("luck"),
        )
        .sort("group")
    )


def all_groups(
    moves: pl.DataFrame, rules: Definitions, settings: JumpCheckSettings
) -> pl.DataFrame:
    """The match rates for all days, and by price, series and year."""
    return pl.concat(
        [
            match_rates(moves, rules, settings.fake_levels, group)
            for group in ("every", "price", "series", "year")
        ]
    )


def verdict(rates: pl.DataFrame, settings: JumpCheckSettings) -> Verdict:
    """Turn the match rates into one word. The limits were written down before the first run."""
    luck = dict(rates.select("group", "luck").iter_rows())[ALL]
    large = rates.filter(pl.col("match a real limit") >= settings.min_group_matches)
    worst = large.sort("luck", descending=True).row(0, named=True)
    if luck > settings.weak_luck:
        word = "weak"
    elif worst["luck"] <= settings.strong_luck:
        word = "strong"
    else:
        word = "usable with care"
    return Verdict(word=word, luck=luck, worst_group=worst["group"], worst_luck=worst["luck"])


def beyond_the_limit(
    moves: pl.DataFrame,
    actions: pl.DataFrame,
    calendar: pl.DataFrame,
    rules: Definitions,
    settings: JumpCheckSettings,
) -> pl.DataFrame:
    """List closes more than 20% away on days whose limit counts as known, with a likely cause.

    The first cause that fits is used.
    """
    noise = rules.numeric.comparison_tolerance
    largest = max(rules.price_limit.levels) + settings.beyond_margin + noise
    before = calendar.select(last_traded_date="date", last_day="day")
    acted = (
        actions.filter(pl.col("effective_date").is_not_null())
        .select("stock_id", date="effective_date", acted=pl.lit(True))
        .unique()
    )
    return (
        moves.filter(pl.col("move").abs() > largest)
        .join(before, on="last_traded_date", how="left")
        .join(acted, on=["stock_id", "date"], how="left")
        .with_columns(
            cause=pl.when(pl.col("last_traded_date").is_null())
            .then(pl.lit("first trade in the data, often a listing"))
            .when(pl.col("day") - pl.col("last_day") > settings.quiet_days)
            .then(pl.lit(f"first trade after more than {settings.quiet_days} days of silence"))
            .when(pl.col("acted").fill_null(False))
            .then(pl.lit("a corporate action took effect that day"))
            .when(pl.col("price_break"))
            .then(pl.lit("price break without an action in the data"))
            .when(pl.col("in_top_list").fill_null(False))
            .then(pl.lit("one of the 500 most traded, which can have no fixed limit"))
            .otherwise(pl.lit("not explained"))
        )
        .select("stock_id", "symbol", "date", "day", "prev_close", "close", "move", "cause")
        .sort("date", "stock_id")
    )
