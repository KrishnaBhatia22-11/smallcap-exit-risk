"""Put each jump in a time period and drop the days whose outcome would cross its end."""

import polars as pl

from exitrisk.config import Definitions


def first_possible_jump_day(rules: Definitions) -> int:
    """The calendar number of the first day on which any stock can have a jump."""
    first_small_day = rules.small_stock.min_history_days - 1
    by_eligibility = first_small_day + rules.jump.eligibility_lag_days
    by_market = first_small_day + rules.market_return.list_lag_days + rules.jump.return_days - 1
    return max(by_eligibility, by_market)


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
