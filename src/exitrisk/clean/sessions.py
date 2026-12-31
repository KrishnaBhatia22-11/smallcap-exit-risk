"""Describe unusual trading sessions. Nothing is removed."""

import calendar

import polars as pl

from exitrisk.ingest.download import PanelSettings


def describe_sessions(days: pl.DataFrame, settings: PanelSettings) -> pl.DataFrame:
    """Mark weekend sessions, short sessions, and sessions in which no company traded.

    A session is short if its turnover is far below the middle value of the days around it. This
    uses later days too, so it is a data note and must never be an input to a rule.
    """
    usual = pl.col("turnover").rolling_median(
        settings.session_compare_days, center=True, min_samples=1
    )
    return days.sort("date").with_columns(
        company_session=pl.col("companies") > 0,
        weekend=pl.col("date").dt.weekday() > calendar.FRIDAY + 1,
        turnover_share=pl.col("turnover") / usual,
        short_session=pl.col("turnover") < settings.short_session_share * usual,
    )
