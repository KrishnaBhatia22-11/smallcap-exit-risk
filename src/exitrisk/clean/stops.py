"""Say how each stock's history ends. This looks into the future: for results, never a feature."""

import polars as pl

from exitrisk.config import Definitions


def stop_labels(stocks: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add stop_label and mass_stop.

    A stock that is followed by a new stock of the same company came back later, so it is not
    stopped. A stop is a mass stop if many companies share the last trade date. All companies with
    that date are counted, but only confirmed stops get the label.
    """
    silent = pl.col("silent_days_at_end")
    is_company = pl.col("security_type") == "company"
    sharing = is_company.sum().over("last_traded_date")
    return stocks.with_columns(
        stop_label=pl.when(silent == 0)
        .then(pl.lit("trading"))
        .when(pl.col("later_stock_id").is_not_null())
        .then(pl.lit("came_back_later"))
        .when(silent >= rules.outcome.stop_confirm_days)
        .then(pl.lit("stopped"))
        .otherwise(pl.lit("stop_unconfirmed"))
    ).with_columns(
        mass_stop=is_company
        & (pl.col("stop_label") == "stopped")
        & (sharing >= rules.outcome.mass_stop_companies)
    )
