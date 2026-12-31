"""Recognise stocks that may trade only about once a week."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import groupby

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


@dataclass(frozen=True)
class WeeklyResult:
    """`weekly` needs some trades. `weekly_or_silent` also counts complete silence."""

    weekly: bool
    weekly_or_silent: bool


def find_weekly(
    path: StockPath, dates: Sequence[date], start: int, end: int, rules: Definitions
) -> WeeklyResult:
    """Look for weeks in a row with at most one traded day, from start to end.

    A week is Monday to Sunday, and only its market days inside the window count. A week with too
    few market days is skipped: it neither counts nor breaks a run.
    """
    limits = rules.weekly_trading
    longest = longest_with_trades = 0
    run: list[int] = []
    for _, week in groupby(range(start, end + 1), key=lambda day: dates[day].isocalendar()[:-1]):
        days = list(week)
        if len(days) < limits.min_market_days_in_week:
            continue
        traded = sum(path.did_trade(day) for day in days)
        run = [*run, traded] if traded <= limits.max_traded_days_per_week else []
        longest = max(longest, len(run))
        if sum(count > 0 for count in run) >= limits.min_weeks_with_a_trade:
            longest_with_trades = max(longest_with_trades, len(run))
    return WeeklyResult(
        weekly=longest_with_trades >= limits.weeks_in_a_row,
        weekly_or_silent=longest >= limits.weeks_in_a_row,
    )
