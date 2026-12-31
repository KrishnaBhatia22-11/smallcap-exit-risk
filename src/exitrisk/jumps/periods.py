"""Put each jump in a time period and drop the days whose outcome would cross its end."""

from datetime import date

import polars as pl

from exitrisk.config import Definitions


def first_possible_jump_day(rules: Definitions) -> int:
    """The calendar number of the first day on which any stock can have a jump."""
    return rules.small_stock.min_history_days - 1 + rules.jump.eligibility_lag_days


def period_table(calendar: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Give each period its first day, last day and last usable jump day, as day numbers."""
    if not calendar.is_empty() and calendar["date"][0] < rules.periods.list[0].start:
        raise ValueError("the calendar starts before the study does")
    rows = []
    for period in rules.periods.list:
        inside = calendar.filter(pl.col("date") >= period.start)
        if period.end is not None:
            inside = inside.filter(pl.col("date") <= period.end)
        days = inside["day"].to_list()
        if days:
            last = days[-1]
            rows.append((period.name, days[0], last, last - rules.periods.drop_last_days))
    return pl.DataFrame(
        rows,
        schema={
            "period": pl.String,
            "first_day": pl.Int64,
            "last_day": pl.Int64,
            "last_usable_day": pl.Int64,
        },
        orient="row",
    )


def jump_period(day: int, periods: pl.DataFrame) -> tuple[str | None, bool]:
    """Name the period of a jump day, and say whether the jump may be used."""
    for name, first, last, last_usable in periods.iter_rows():
        if first <= day <= last:
            return name, day <= last_usable
    return None, False


def result_group(jump_date: date, raw_close: float, rules: Definitions) -> str:
    """Say where the trapped, exit gap and pattern results of a jump belong. Known on day t.

    `earlier` is before the main start date, at any price. After it, `main` is a raw close at or
    above the lowest price for main results, and `cheap` is below it.
    """
    if jump_date < rules.periods.trapped_main_from:
        return "earlier"
    return "main" if raw_close >= rules.periods.trapped_main_min_raw_close else "cheap"
