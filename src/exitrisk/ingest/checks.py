"""Small data checks. Each one takes a table and returns a count or a small table."""

from collections.abc import Sequence

import polars as pl

KEYS = ["date", "symbol", "series"]
PRICES = ["open", "high", "low", "close", "prev_close"]
SAME_FACTOR = 1e-6  # Factors are stored with 6 decimals; smaller differences are rounding.


def count_duplicates(table: pl.DataFrame, keys: Sequence[str]) -> int:
    """Count the extra rows that repeat an earlier row's keys."""
    return table.height - table.select(keys).unique().height


def impossible_prices(table: pl.DataFrame) -> dict[str, int]:
    """Count rows whose prices cannot be true."""
    low, high = pl.col("low"), pl.col("high")
    checks = {
        "high below low": high < low,
        "close outside low-high": (pl.col("close") > high) | (pl.col("close") < low),
        "open outside low-high": (pl.col("open") > high) | (pl.col("open") < low),
        "zero, negative or missing price": pl.any_horizontal(
            pl.col(name).is_null() | (pl.col(name) <= 0) for name in PRICES
        ),
    }
    return {name: table.filter(rule).height for name, rule in checks.items()}


def zero_volume_rows(table: pl.DataFrame) -> int:
    """Count rows that say nothing was traded."""
    return table.filter(pl.col("volume") == 0).height


def missing_days(table: pl.DataFrame) -> pl.DataFrame:
    """For each symbol, count trading days without a row between its first and last row."""
    calendar = table.select(pl.col("date").unique().sort()).with_row_index("day")
    return (
        table.join(calendar, on="date")
        .group_by("symbol")
        .agg(
            pl.col("date").min().alias("first"),
            pl.col("date").max().alias("last"),
            pl.len().cast(pl.Int64).alias("rows"),
            (pl.col("day").max().cast(pl.Int64) - pl.col("day").min().cast(pl.Int64) + 1).alias(
                "possible"
            ),
        )
        .with_columns(missing=pl.col("possible") - pl.col("rows"))
        .sort(["missing", "symbol"], descending=[True, False])
    )


def weekly_traders(table: pl.DataFrame, min_weeks: int) -> pl.DataFrame:
    """Find symbols with many rows that come about a week (5-9 days) after the last one."""
    gap = pl.col("date").diff().over("symbol").dt.total_days()
    return (
        table.sort("symbol", "date")
        .with_columns(gap=gap)
        .group_by("symbol")
        .agg(
            pl.len().cast(pl.Int64).alias("rows"),
            pl.col("gap").is_between(5, 9).sum().cast(pl.Int64).alias("weekly gaps"),
            pl.col("series").unique().sort().str.join(", ").alias("series"),
        )
        .filter(pl.col("weekly gaps") >= min_weeks)
        .sort(["weekly gaps", "symbol"], descending=[True, False])
    )


def instrument_type() -> pl.Expr:
    """Read the kind of instrument from the ISIN (characters 1-3 and 8-9)."""
    prefix, kind = pl.col("isin").str.slice(0, 3), pl.col("isin").str.slice(7, 2)
    return (
        pl.when(prefix == "INF")
        .then(pl.lit("fund or ETF"))
        .when(prefix == "IN9")
        .then(pl.lit("DVR or partly paid share"))
        .when((prefix == "INE") & (kind == "01"))
        .then(pl.lit("company share"))
        .when((prefix == "INE") & (kind == "20"))
        .then(pl.lit("rights entitlement"))
        .otherwise(pl.lit("other"))
        .alias("kind")
    )


def value_differences(
    raw: pl.DataFrame, adjusted: pl.DataFrame, keys: Sequence[str]
) -> dict[str, int]:
    """Compare every shared column of two tables, row by row."""
    shared = [name for name in raw.columns if name in adjusted.columns and name not in keys]
    both = raw.select(*keys, *shared).join(
        adjusted.select(*keys, *shared), on=keys, how="inner", suffix="_other"
    )
    only_one = raw.height + adjusted.height - 2 * both.height
    result = {"rows in only one file": only_one}
    for name in shared:
        result[name] = both.filter(~pl.col(name).eq_missing(pl.col(f"{name}_other"))).height
    return result


def with_previous_row(table: pl.DataFrame) -> pl.DataFrame:
    """Add each symbol's previous row: its date, close, series and adjustment factor."""
    calendar = table.select(pl.col("date").unique().sort()).with_row_index("day")
    return (
        table.join(calendar, on="date")
        .sort("symbol", "date")
        .with_columns(
            pl.col("date").shift(1).over("symbol").alias("last_date"),
            pl.col("close").shift(1).over("symbol").alias("last_close"),
            pl.col("series").shift(1).over("symbol").alias("last_series"),
            pl.col("adj_factor_cumulative").shift(1).over("symbol").alias("last_factor"),
            pl.col("day").cast(pl.Int64).diff().over("symbol").alias("days_since_last"),
        )
        .filter(pl.col("last_date").is_not_null())
    )


def factor_changed() -> pl.Expr:
    """True when the adjustment factor moved between the previous row and this one."""
    return (pl.col("adj_factor_cumulative") / pl.col("last_factor") - 1).abs() > SAME_FACTOR


def unexplained_price_steps(linked: pl.DataFrame, ratio: float) -> pl.DataFrame:
    """Find company shares whose open is far from the last close even after adjustment.

    This looks for missing adjustments. It is a data check, not a study result.
    """
    step = (pl.col("open") * pl.col("adj_factor_cumulative")) / (
        pl.col("last_close") * pl.col("last_factor")
    )
    return linked.filter(
        (instrument_type() == "company share") & ((step >= ratio) | (step <= 1 / ratio))
    ).sort("symbol", "date")


def resolve_action_symbols(actions: pl.DataFrame, history: pl.DataFrame) -> pl.DataFrame:
    """Give each action the symbol the ISIN traded under on the ex-date.

    The original symbol is kept as well, for stocks whose ISIN changed on that day.
    """
    by_isin = (
        actions.join(history.select("isin", "valid_from", "valid_to", now="symbol"), on="isin")
        .filter(pl.col("ex_date").is_between("valid_from", "valid_to"))
        .select(pl.col("now").alias("symbol"), "ex_date", "type")
    )
    return (
        pl.concat([actions.select("symbol", "ex_date", "type"), by_isin])
        .unique()
        .group_by("symbol", "ex_date")
        .agg(pl.col("type").sort().str.join(" + ").alias("actions"))
    )


def adjustment_changes(linked: pl.DataFrame, resolved: pl.DataFrame) -> pl.DataFrame:
    """For each kind of action, count ex-dates where the factor did and did not change."""
    return (
        linked.join(
            resolved, left_on=["symbol", "date"], right_on=["symbol", "ex_date"], how="left"
        )
        .with_columns(changed=factor_changed(), actions=pl.col("actions").fill_null("(none)"))
        .filter(pl.col("changed") | (pl.col("actions") != "(none)"))
        .group_by("actions")
        .agg(
            pl.col("changed").sum().cast(pl.Int64).alias("adjusted"),
            (~pl.col("changed")).sum().cast(pl.Int64).alias("not adjusted"),
        )
        .sort("actions")
    )
