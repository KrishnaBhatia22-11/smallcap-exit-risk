"""Build reports/phase0_data_profile.md from the downloaded files."""

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Annotated

import polars as pl
import typer

from exitrisk.ingest import answers
from exitrisk.ingest.answers import Tables
from exitrisk.ingest.checks import (
    KEYS,
    count_duplicates,
    impossible_prices,
    instrument_type,
    missing_days,
    weekly_traders,
    zero_volume_rows,
)
from exitrisk.ingest.coverage import COVERAGE_PATH
from exitrisk.ingest.download import (
    CONFIG_PATH,
    MANIFEST_NAME,
    RAW_DIR,
    DataConfig,
    load_data_config,
    load_manifest,
    parse_years,
)
from exitrisk.ingest.markdown import counts_to_markdown, show, to_markdown

REPORT_PATH = Path("reports/phase0_data_profile.md")


def read_years(raw_dir: Path, template: str, years: Iterable[int]) -> pl.DataFrame:
    """Read one kind of yearly file for several years."""
    paths = [raw_dir / template.format(year=year) for year in years]
    return pl.concat([pl.read_parquet(path, hive_partitioning=False) for path in paths])


def load_tables(config: DataConfig, raw_dir: Path, years: list[int]) -> Tables:
    """Read every downloaded table for the chosen years."""
    raw_template = config.yearly_raw["prices_raw"]
    has_raw = all((raw_dir / raw_template.format(year=year)).exists() for year in years)
    return Tables(
        adjusted=read_years(raw_dir, config.yearly["prices_adjusted"], years),
        raw=read_years(raw_dir, raw_template, years) if has_raw else None,
        delivery=read_years(raw_dir, config.yearly["delivery"], years),
        actions=read_years(raw_dir, config.yearly["actions"], years),
        universe=pl.read_parquet(raw_dir / config.single["universe"]),
        history=pl.read_parquet(raw_dir / config.single["symbol_history"]),
        demergers=pl.read_parquet(raw_dir / config.single["demerger_factors"]),
    )


def describe_columns(table: pl.DataFrame) -> str:
    """List each column with its type, missing values and empty texts."""
    empty = [
        table.filter(pl.col(name) == "").height if table.schema[name] == pl.String else 0
        for name in table.columns
    ]
    return to_markdown(
        pl.DataFrame(
            {
                "column": table.columns,
                "type": [str(kind) for kind in table.dtypes],
                "missing": [table[name].null_count() for name in table.columns],
                "empty text": empty,
            }
        )
    )


def describe_file(name: str, table: pl.DataFrame, date_column: str, keys: list[str]) -> str:
    """Write the facts every file has: size, dates, stocks, columns, duplicates."""
    facts = {
        "rows": f"{table.height:,}",
        "columns": str(table.width),
        "first date": str(table[date_column].min()),
        "last date": str(table[date_column].max()),
        "different dates": f"{table[date_column].n_unique():,}",
        "different symbols": f"{table['symbol'].n_unique():,}",
        "different ISINs": f"{table['isin'].n_unique():,}" if "isin" in table.columns else "none",
        f"duplicate ({', '.join(keys)}) rows": f"{count_duplicates(table, keys):,}",
    }
    summary = to_markdown(pl.DataFrame({"fact": list(facts), "value": list(facts.values())}))
    return f"### {name}\n\n{summary}\n\n{describe_columns(table)}"


def describe_prices(table: pl.DataFrame, examples: int, weekly_min: int) -> str:
    """Write the checks that only make sense for prices."""
    gaps = missing_days(table)
    weekly = weekly_traders(table, weekly_min)
    with_gaps = gaps.filter(pl.col("missing") > 0)
    last_day = table["date"].max()
    series = dict(table["series"].value_counts(sort=True).iter_rows())
    sme = {code: series.get(code, 0) for code in ("SM", "ST")}
    kinds = (
        table.with_columns(instrument_type())
        .group_by("kind")
        .agg(
            pl.len().cast(pl.Int64).alias("rows"),
            pl.col("symbol").n_unique().cast(pl.Int64).alias("symbols"),
            pl.col("symbol").sort().first().alias("example"),
        )
        .sort("rows", descending=True)
    )
    weekend = table.filter(pl.col("date").dt.weekday() > 5)["date"].unique().sort()
    return "\n\n".join(
        [
            "### Price checks",
            counts_to_markdown(impossible_prices(table), "impossible price", "rows"),
            f"Zero-volume rows: {zero_volume_rows(table):,}.",
            f"Trading days: {table['date'].n_unique()}. Weekend sessions among them: "
            f"{', '.join(str(day) for day in weekend) or 'none'}.",
            "Rows per series code:",
            counts_to_markdown(series, "series", "rows"),
            f"SME series: SM has {sme['SM']} rows and ST has {sme['ST']} rows.",
            "Kinds of instrument, read from the ISIN:",
            to_markdown(kinds),
            f"Symbols with a row on every trading day: "
            f"{gaps.filter(pl.col('rows') == table['date'].n_unique()).height:,}. "
            f"Symbols with missing days between their first and last row: {with_gaps.height:,} "
            f"({with_gaps['missing'].sum():,} missing days). "
            f"Symbols whose last row is before {show(last_day)}: "
            f"{gaps.filter(pl.col('last') < last_day).height:,}. "
            "Counted by symbol, so a renamed stock appears twice.",
            "Most missing days:",
            to_markdown(with_gaps.head(examples)),
            f"Symbols that traded about once a week for {weekly_min} or more weeks: "
            f"{weekly.height}. This looks like a weekly trading restriction, but the data does not "
            "give a reason:",
            to_markdown(weekly.head(examples)) if weekly.height else "None.",
        ]
    )


def describe_coverage(path: Path) -> str:
    """Show the dates of the whole dataset, if the coverage command was run."""
    if not path.exists():
        return "Not measured: [X]. Run `uv run exitrisk coverage` first."
    found = json.loads(path.read_text(encoding="utf-8"))
    dates = pl.DataFrame([{"file type": name, **span} for name, span in found["dates"].items()])
    limits = pl.DataFrame(
        [
            {"outcome window": f"{window} trading days", **days}
            for window, days in found["last_jump_day_with_full_window"].items()
        ]
    )
    return "\n\n".join(
        [
            "Read from the date columns of the first and last yearly files at the pinned version.",
            to_markdown(dates),
            "Latest jump day that still has a full outcome window:",
            to_markdown(limits),
        ]
    )


def build_report(tables: Tables, config: DataConfig, years: list[int], coverage: str) -> str:
    """Put the whole report together."""
    examples, ratio = config.profile.example_rows, config.profile.price_step_ratio
    files: list[tuple[str, pl.DataFrame, str, list[str]]] = [
        ("Adjusted prices", tables.adjusted, "date", KEYS),
        ("Delivery", tables.delivery, "date", KEYS),
        ("Corporate actions", tables.actions, "ex_date", list(tables.actions.columns)),
        ("Liquidity universe", tables.universe, "rebalance_date", ["rebalance_date", "symbol"]),
        ("Symbol history", tables.history, "valid_from", ["isin", "symbol", "valid_from"]),
        ("Demerger factors", tables.demergers, "ex_date", ["symbol", "ex_date"]),
    ]
    if tables.raw is not None:
        files.insert(1, ("Raw prices", tables.raw, "date", KEYS))
    questions: list[tuple[str, Callable[[], str]]] = [
        (
            "6a. Is the top-500 list monthly, with 500 stocks each month?",
            lambda: answers.answer_a(tables),
        ),
        (
            "6b. Are prices raw, and is only adj_close adjusted?",
            lambda: answers.answer_b(tables, examples),
        ),
        ("6c. What does prev_close show on ex-dates?", lambda: answers.answer_c(tables, examples)),
        (
            "6d. Is adj_close always close times the factor?",
            lambda: answers.answer_d(tables, examples, ratio),
        ),
        (
            "6e. Do rows continue when a stock moves from EQ to BE?",
            lambda: answers.answer_e(tables, examples),
        ),
        (
            "6f. Does symbol history link a renamed stock?",
            lambda: answers.answer_f(tables, examples),
        ),
        ("6g. How many corporate actions of each type?", lambda: answers.answer_g(tables)),
    ]
    parts = [
        "# Phase 0 data profile",
        f"Source: `{config.repo_id}` at commit `{config.revision}`. "
        f"Years profiled: {', '.join(map(str, years))}. "
        "Made by `uv run exitrisk profile`; do not edit by hand. "
        "It checks data quality only and holds no study results.",
        "## Dates of the whole dataset",
        coverage,
        "## Files",
        *(describe_file(*file) for file in files),
        describe_prices(tables.adjusted, examples, config.profile.weekly_min_weeks),
        "## Questions",
    ]
    for title, answer in questions:
        parts += [f"### {title}", answer()]
    return "\n\n".join(parts) + "\n"


def profile(
    years: Annotated[str, typer.Option(help="2024, or 2012-2026, or 2020,2024")],
) -> None:
    """Check the downloaded files and write reports/phase0_data_profile.md."""
    config = load_data_config(CONFIG_PATH)
    if not (RAW_DIR / MANIFEST_NAME).exists():
        raise typer.BadParameter("No data found. Run 'uv run exitrisk download' first.")
    load_manifest(RAW_DIR, config)
    chosen = parse_years(years)
    tables = load_tables(config, RAW_DIR, chosen)
    report = build_report(tables, config, chosen, describe_coverage(COVERAGE_PATH))
    REPORT_PATH.write_text(report, encoding="utf-8", newline="\n")
    typer.echo(f"Wrote {REPORT_PATH}")
