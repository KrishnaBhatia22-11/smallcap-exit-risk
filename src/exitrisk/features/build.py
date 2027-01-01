"""Work out the features of a jump. Nothing here may look at a day after the jump day.

`day` is the jump day t. In the window of a jump, `back` counts the trading days before t, so t has
0 and the first day of a 30-day rise has 29. Rows after t never get into a window.
"""

import polars as pl

from exitrisk.config import Definitions
from exitrisk.features.catalog import NAMES
from exitrisk.ingest.download import FeatureSettings
from exitrisk.jumps.build import measure, test_start
from exitrisk.jumps.detect import in_a_jump, jumps_in
from exitrisk.jumps.periods import first_possible_jump_day
from exitrisk.jumps.problems import PRICE_BREAK
from exitrisk.jumps.seal import SealedError

PAIR = ["stock_id", "day"]


class LaterRowsError(ValueError):
    """The history of a new jump has rows after the jump day."""


class IncompleteHistoryError(ValueError):
    """Rows or events are missing, so some features would be wrong without any sign of it."""


class NotAJumpError(ValueError):
    """The stock has no jump on that day."""


class ImpossibleValueError(ValueError):
    """A feature has a value that cannot be right."""


def price_break_days(events: pl.DataFrame, doubtful: pl.DataFrame) -> pl.DataFrame:
    """The days across which prices cannot be compared, as they were known on the day itself.

    A day that is a break only because it is on our list of doubtful days is left out. That list was
    made in 2026.
    """
    only_listed = doubtful.filter(~pl.col("already_a_break")).select(PAIR)
    return (
        events.filter(pl.col("kind") == PRICE_BREAK)
        .select(PAIR)
        .unique()
        .join(only_listed, on=PAIR, how="anti")
        .sort(PAIR)
    )


def _daily(table: pl.DataFrame, breaks: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """One row per stock and day with what the windows need."""
    growth = pl.col("adj_close") / pl.col("adj_close").shift(1).over("stock_id")
    cheap = pl.col("locked_low_confidence")
    return (
        table.sort(PAIR)
        .join(breaks.with_columns(broken=pl.lit(True)), on=PAIR, how="left", maintain_order="left")
        .with_columns(pl.col("broken").fill_null(False), growth=growth)
        .select(
            "stock_id",
            "traded",
            "adj_close",
            "growth",
            "broken",
            row_day="day",
            lower_sure=pl.col("lower_locked") & ~cheap,
            cheap=cheap,
        )
    )


def _windows(
    daily: pl.DataFrame, wanted: pl.DataFrame, rules: Definitions, settings: FeatureSettings
) -> pl.DataFrame:
    """The features that need single days of the window before each wanted day."""
    rise = pl.col("back") < rules.activity.rise_days
    before = ~rise & (pl.col("back") < rules.activity.rise_days + rules.activity.baseline_days)
    close, unbroken = pl.col("adj_close"), ~pl.col("broken")
    noise = rules.numeric.comparison_tolerance
    rows = (
        wanted.select(PAIR)
        .join(daily, on="stock_id")
        .with_columns(back=pl.col("day") - pl.col("row_day"))
        .filter(pl.col("back") >= 0, pl.col("back") < settings.past_days)
        .with_columns(last_break=pl.col("row_day").filter("broken").max().over(PAIR))
    )
    in_rise = rise & pl.col("traded")
    high = close.filter(in_rise).max()
    past = ~rise & (pl.col("row_day") >= pl.col("last_break").fill_null(0))
    return rows.group_by(PAIR).agg(
        now=close.filter(pl.col("back") == 0).first(),
        broken_rise=(rise & ~unbroken).any(),
        largest_step=pl.col("growth").filter(rise).log().max(),
        high=high,
        since_high=pl.col("back").filter(in_rise & (close >= high * (1 - noise))).min(),
        swing_before=pl.col("growth").filter(before & unbroken).drop_nulls().std(),
        moves_before=pl.col("growth").filter(before & unbroken).count(),
        swing_during=pl.col("growth").filter(rise & unbroken).drop_nulls().std(),
        moves_during=pl.col("growth").filter(rise & unbroken).count(),
        no_trade_days=(~pl.col("traded") & (rise | before)).sum().cast(pl.Int64),
        lower_locked_days=(pl.col("lower_sure") & rise).sum().cast(pl.Int64),
        cheap_locked_days=(pl.col("cheap") & rise).sum().cast(pl.Int64),
        past_high=close.filter(past).max(),
        past_days=past.sum(),
    )


def past_days_used(
    table: pl.DataFrame,
    wanted: pl.DataFrame,
    breaks: pl.DataFrame,
    rules: Definitions,
    settings: FeatureSettings,
) -> pl.Series:
    """How many days stand behind the past high of each wanted jump, in the same order."""
    used = _windows(_daily(table, breaks, rules), wanted, rules, settings)
    return wanted.select(PAIR).join(used, on=PAIR, how="left", maintain_order="left")["past_days"]


def swings_before(
    table: pl.DataFrame,
    wanted: pl.DataFrame,
    breaks: pl.DataFrame,
    rules: Definitions,
    settings: FeatureSettings,
) -> pl.Series:
    """The feature `swing_before` of any stocks and days, jumps or not, in the same order."""
    days = wanted.select(PAIR)
    found = _windows(_daily(table, breaks, rules), days.unique(), rules, settings).with_columns(
        swing=pl.when(pl.col("moves_before") >= settings.swing_least_moves).then("swing_before")
    )
    return days.join(found, on=PAIR, how="left", maintain_order="left")["swing"]


def _small_stocks(table: pl.DataFrame, wanted: pl.DataFrame) -> pl.DataFrame:
    """Number and middle normal turnover of the stocks behind the market return of each day."""
    return (
        table.join(wanted.select("day").unique(), on="day", how="semi")
        .filter(pl.col("eligible") & pl.col("traded"))
        .group_by("day")
        .agg(small_stocks=pl.len(), middle_turnover=pl.col("normal_turnover").median())
    )


def _jump_counts(
    found: pl.DataFrame, wanted: pl.DataFrame, rules: Definitions, settings: FeatureSettings
) -> pl.DataFrame:
    """Earlier jumps of the same stock, and recent jumps of all other stocks."""
    own = pl.col("other") == pl.col("stock_id")
    back = pl.col("day") - pl.col("other_day")
    recent = (back >= 0) & (back < rules.activity.rise_days)
    return (
        wanted.select(PAIR)
        .join(found.select(other="stock_id", other_day="day"), how="cross")
        .group_by(PAIR)
        .agg(
            earlier_jumps=(own & (back > 0) & (back <= settings.earlier_days)).sum(),
            other_jumps=(~own & recent).sum(),
        )
        .with_columns(pl.col("earlier_jumps").cast(pl.Int64))
    )


def _old_rise(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """True if the stock was already in a jump on its last traded day before."""
    inside = in_a_jump(rules, rules.jump.excess_threshold).fill_null(False)
    return (
        table.sort(PAIR)
        .with_columns(inside=pl.when(pl.col("traded")).then(inside))
        .select(
            *PAIR,
            old_rise=pl.col("inside").forward_fill().shift(1).over("stock_id").fill_null(False),
        )
    )


def _listed_days(rules: Definitions, settings: FeatureSettings) -> pl.Expr:
    """Days since the first trade, up to a limit. A start we cannot see counts as old."""
    seen = pl.col("day") - pl.col("first_day") + 1
    unseen = pl.col("first_day") < settings.start_unknown_before_day
    limit = settings.longest_listing
    return pl.when(unseen).then(limit).otherwise(pl.min_horizontal(seen, pl.lit(limit)))


def feature_rows(
    table: pl.DataFrame,
    found: pl.DataFrame,
    wanted: pl.DataFrame,
    breaks: pl.DataFrame,
    rules: Definitions,
    settings: FeatureSettings,
) -> pl.DataFrame:
    """One row for each wanted stock and day, in the same order.

    `table` comes from `jumps.build.measure`, `found` holds **every** jump of the rules, also the
    dropped ones, and `breaks` comes from `price_break_days`.
    """
    traded = table.filter(pl.col("traded"))
    first = traded.group_by("stock_id").agg(first_day=pl.col("day").min())
    at_day = table.select(
        *PAIR,
        "date",
        "stock_return",
        "market_period_return",
        "turnover_multiple",
        "normal_turnover",
        "sure_locked_days",
        "last_raw_close",
        "series",
    )
    joined = wanted.select(PAIR)
    for part in (
        at_day,
        _windows(_daily(table, breaks, rules), wanted, rules, settings),
        _jump_counts(found, wanted, rules, settings),
        _old_rise(table, rules),
    ):
        joined = joined.join(part, on=PAIR, how="left", maintain_order="left")
    joined = joined.join(first, on="stock_id", how="left", maintain_order="left").join(
        _small_stocks(table, wanted), on="day", how="left", maintain_order="left"
    )
    whole_rise = pl.when(~pl.col("broken_rise"))
    climbed = pl.col("stock_return").log1p()
    covered = first_possible_jump_day(rules) + rules.activity.rise_days - 1
    return joined.with_columns(
        own_return="stock_return",
        market_return="market_period_return",
        largest_day_share=pl.when(~pl.col("broken_rise") & (climbed > 0)).then(
            pl.col("largest_step") / climbed
        ),
        days_since_high=whole_rise.then("since_high"),
        fall_from_high=whole_rise.then(pl.col("now") / pl.col("high") - 1),
        swing_before=pl.when(pl.col("moves_before") >= settings.swing_least_moves).then(
            "swing_before"
        ),
        swing_during=pl.when(pl.col("moves_during") >= settings.rise_least_moves).then(
            "swing_during"
        ),
        turnover_vs_market=pl.col("normal_turnover") / pl.col("middle_turnover"),
        upper_locked_days="sure_locked_days",
        raw_price="last_raw_close",
        listed_days=_listed_days(rules, settings),
        # After a break inside the rise no earlier day can be used, so this is missing too.
        price_vs_past_high=pl.when(pl.col("past_days") >= settings.past_least_days).then(
            pl.col("now") / pl.col("past_high") - 1
        ),
        market_jump_share=pl.when(pl.col("day") >= covered).then(
            pl.col("other_jumps") / pl.col("small_stocks")
        ),
        old_rise=pl.col("old_rise").cast(pl.Int64),
        trade_to_trade=pl.col("series").is_in(settings.trade_to_trade).cast(pl.Int64),
    ).select("stock_id", "date", "day", *NAMES)


def check_possible(rows: pl.DataFrame, rules: Definitions, settings: FeatureSettings) -> None:
    """Stop if a feature has a value that cannot be right, or one that is not a number."""
    noise = rules.numeric.comparison_tolerance
    for name in NAMES:
        low, high = settings.possible[name]
        known = rows[name].drop_nulls().cast(pl.Float64)
        wrong = ~known.is_finite() | (known < low - noise)
        if high is not None:
            wrong = wrong | (known > high + noise)
        if wrong.any():
            raise ImpossibleValueError(f"{name} has {wrong.sum()} values that cannot be right")


def _check_whole(history: pl.DataFrame) -> None:
    """Refuse a history that starts late, or has a hole or a double row.

    A stock that is missing completely cannot be noticed here.
    """
    days = history["day"]
    first, last = days.min(), days.max()
    if first != 0 or days.n_unique() != int(pl.select(pl.lit(last) + 1).item()):
        raise IncompleteHistoryError("the history must hold every trading day of the data")
    span = pl.col("day").max() - pl.col("day").min() + 1
    whole = (pl.len() == span) & (pl.col("day").n_unique() == span)
    broken = history.group_by("stock_id").agg(whole=whole).filter(~pl.col("whole"))
    if broken.height:
        raise IncompleteHistoryError(f"{broken.height} stocks have missing or double days")


def features_for_jump(
    history: pl.DataFrame,
    events: pl.DataFrame,
    doubtful: pl.DataFrame,
    stock_id: str,
    day: int,
    rules: Definitions,
    settings: FeatureSettings,
    *,
    events_until: int,
    after_final_test: bool = False,
) -> dict[str, object]:
    """The features of one new jump, from the panel rows of all companies up to that day.

    `events_until` is the last day for which the events are complete.
    """
    rows = features_on_day(
        history,
        events,
        doubtful,
        [stock_id],
        day,
        rules,
        settings,
        events_until=events_until,
        after_final_test=after_final_test,
    )
    return rows.row(0, named=True)


def features_on_day(
    history: pl.DataFrame,
    events: pl.DataFrame,
    doubtful: pl.DataFrame,
    stocks: list[str],
    day: int,
    rules: Definitions,
    settings: FeatureSettings,
    *,
    events_until: int,
    after_final_test: bool = False,
) -> pl.DataFrame:
    """The features of some stocks that jumped on `day`, worked out as on the evening of that day.

    The history must hold every trading day from the first day of the data, and none after `day`.
    `events_until` is the last day for which the events are complete. Days of the test period need
    the clear word `after_final_test`.
    """
    latest = history.select(pl.col("day").max(), pl.col("date").max()).row(0)
    if latest[0] is not None and latest[0] > day:
        raise LaterRowsError(f"the history goes on to day {latest[0]}, after the jump day {day}")
    if latest[1] is not None and latest[1] >= test_start(rules) and not after_final_test:
        raise SealedError(f"{latest[1]} is in the sealed test period")
    _check_whole(history)
    if events_until < day:
        raise IncompleteHistoryError(f"the events are complete only up to day {events_until}")
    # An added row after a stock's last trade exists only because the stock traded again later.
    last_trade = pl.col("day").filter(pl.col("traded")).max().over("stock_id")
    table = measure(history.filter(pl.col("day") <= last_trade), rules)
    found = jumps_in(table, rules, rules.jump.excess_threshold)
    wanted = pl.DataFrame(
        {"stock_id": stocks, "day": [day] * len(stocks)},
        schema={"stock_id": pl.String, "day": pl.Int64},
    )
    missing = wanted.join(found, on=PAIR, how="anti")
    if missing.height:
        raise NotAJumpError(f"{missing['stock_id'].to_list()} did not jump on day {day}")
    breaks = price_break_days(events, doubtful).filter(pl.col("day") <= day)
    rows = feature_rows(table, found, wanted, breaks, rules, settings)
    check_possible(rows, rules, settings)
    return rows
