"""Check the finished panel against the source files, by a second route."""

import random
from pathlib import Path

import polars as pl

from exitrisk.clean.build import read_yearly, years_of
from exitrisk.clean.calendar import on_trading_days
from exitrisk.config import Definitions
from exitrisk.ingest.download import DataConfig

SOURCE_VALUES = [
    "date",
    "symbol",
    "isin",
    "series",
    "open",
    "high",
    "low",
    "close",
    "last",
    "prev_close",
    "volume",
    "turnover",
    "trades",
    "adj_factor_cumulative",
    "adj_close",
]
RAW_ONLY = ["open", "high", "low", "close", "last", "prev_close", "turnover", "trades", "series"]
COMPARED = ["open", "high", "low", "close", "volume"]
MANUAL_COLUMNS = ["date", "symbol", *COMPARED]


def read_panel(out_dir: Path, year: int) -> pl.DataFrame:
    """Read one year of the panel."""
    return pl.read_parquet(out_dir / "panel" / f"panel_{year}.parquet")


def check_year(
    every_row: pl.DataFrame, panel: pl.DataFrame, spans: pl.DataFrame, rules: Definitions
) -> dict[str, int]:
    """Count the problems in one year. Every number should be 0.

    Source rows of sessions without any company trade must not be in the panel.

    A carried price can only be compared here once the stock has traded in the same year.
    """
    source = on_trading_days(every_row, rules)
    traded, added = panel.filter(pl.col("traded")), panel.filter(~pl.col("traded"))
    source_rows = source.select(SOURCE_VALUES)
    kept_rows = traded.select(SOURCE_VALUES)
    outside = (
        panel.select("stock_id", "date")
        .join(spans, on="stock_id", how="left")
        .filter(
            ~pl.col("date").is_between("first_traded_date", "last_traded_date")
            | pl.col("first_traded_date").is_null()
        )
    )
    calendar = pl.DataFrame({"date": source["date"].unique()})
    expected = (
        spans.join_where(
            calendar,
            pl.col("date") >= pl.col("first_traded_date"),
            pl.col("date") <= pl.col("last_traded_date"),
        )
    ).height
    known = pl.col("traded")
    carried = panel.sort("stock_id", "date").with_columns(
        pl.when(known).then(value).forward_fill().over("stock_id").alias(f"right_{name}")
        for name, value in (("adj_close", "adj_close"), ("last_raw_close", "close"))
    )
    looks_real = pl.any_horizontal(pl.col(name).is_not_null() for name in RAW_ONLY)
    return {
        "difference in row count": abs(source.height - traded.height),
        "source rows missing from the panel": source_rows.join(
            kept_rows, on=SOURCE_VALUES, how="anti"
        ).height,
        "panel trades not in the source": kept_rows.join(
            source_rows, on=SOURCE_VALUES, how="anti"
        ).height,
        "repeated stock and day": panel.height - panel.select("stock_id", "date").unique().height,
        "rows outside first and last trade": outside.height,
        "stock-days missing or too many": abs(expected - panel.height),
        "added rows that look like trades": added.filter(
            looks_real | (pl.col("volume") != 0) | pl.col("price_break")
        ).height,
        "added rows without a carried price": added.filter(
            pl.col("adj_close").is_null() | pl.col("last_raw_close").is_null()
        ).height,
        "added rows with a wrong carried price": carried.filter(
            ~known
            & (
                (pl.col("adj_close") != pl.col("right_adj_close"))
                | (pl.col("last_raw_close") != pl.col("right_last_raw_close"))
            )
        ).height,
    }


def check_panel(
    config: DataConfig, rules: Definitions, raw_dir: Path, out_dir: Path
) -> pl.DataFrame:
    """Run every check for every year."""
    spans = pl.read_parquet(out_dir / "stocks.parquet").select(
        "stock_id", "first_traded_date", "last_traded_date"
    )
    found = [
        {"year": year, "check": name, "problems": count}
        for year in years_of(config)
        for name, count in check_year(
            read_yearly(config, raw_dir, "prices_adjusted", year),
            read_panel(out_dir, year),
            spans,
            rules,
        ).items()
    ]
    return pl.DataFrame(found)


def manual_check_rows(config: DataConfig, out_dir: Path) -> pl.DataFrame:
    """Pick random company trades, spread over the years, for the owner to check by hand."""
    source = random.Random(config.panel.manual_check_seed)
    years = list(years_of(config))
    wanted = config.panel.manual_check_rows
    each, extra = divmod(wanted, len(years))
    lucky = set(source.sample(years, extra))
    picked = []
    for year in years:
        rows = (
            read_panel(out_dir, year)
            .filter(pl.col("traded") & pl.col("is_company"))
            .select(MANUAL_COLUMNS)
            .sort("date", "symbol")
        )
        numbers = source.sample(range(rows.height), each + (year in lucky))
        picked.append(rows[sorted(numbers)])
    blank = [f"my_{name}" for name in (*COMPARED, "result", "notes")]
    return pl.concat(picked).with_columns(
        pl.lit(None, dtype=pl.String).alias(name) for name in blank
    )
