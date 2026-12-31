"""Find the real first and last dates of each file type without downloading whole files."""

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.ingest.download import CONFIG_PATH, RAW_DIR, DataConfig, load_data_config

COVERAGE_PATH = Path("reports/data_coverage.json")
DATE_COLUMNS = {"prices_adjusted": "date", "delivery": "date", "actions": "ex_date"}


def last_full_window_day(calendar: Sequence[date], entry_wait: int, window: int) -> date:
    """Return the last day that still has entry_wait + window trading days after it."""
    return sorted(calendar)[-1 - entry_wait - window]


def remote_dates(config: DataConfig, path: str, column: str) -> list[date]:
    """Read only the date column of one remote file."""
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    address = f"datasets/{config.repo_id}@{config.revision}/{path}"
    with HfFileSystem(token=False).open(address, "rb") as handle:
        table = pq.ParquetFile(handle).read(columns=[column])
    return sorted({day for day in table.column(column).to_pylist() if day is not None})


def build_coverage(config: DataConfig, raw_dir: Path) -> dict[str, Any]:
    """Collect first and last dates, and how late a jump can have a full window."""
    settings = config.coverage
    dates: dict[str, dict[str, str]] = {}
    calendar: list[date] = []
    for name, column in DATE_COLUMNS.items():
        first = remote_dates(config, config.yearly[name].format(year=settings.first_year), column)
        last = remote_dates(config, config.yearly[name].format(year=settings.last_year), column)
        dates[name] = {"first": str(first[0]), "last": str(last[-1])}
        if name == "prices_adjusted":
            calendar = last
    universe = pl.read_parquet(raw_dir / config.single["universe"])
    history = pl.read_parquet(raw_dir / config.single["symbol_history"])
    demergers = pl.read_parquet(raw_dir / config.single["demerger_factors"])
    for name, table, start, end in (
        ("universe (list dates)", universe, "rebalance_date", "rebalance_date"),
        ("universe (last list valid to)", universe, "rebalance_date", "valid_to"),
        ("symbol_history", history, "valid_from", "valid_to"),
        ("demerger_factors", demergers, "ex_date", "ex_date"),
    ):
        dates[name] = {
            "first": str(table[start].min()),
            "last": str(table[end].max()),
        }
    return {
        "revision": config.revision,
        "dates": dates,
        "trading_days_in_last_year": len(calendar),
        "last_jump_day_with_full_window": {
            str(window): {
                "entry_on_last_allowed_day": str(
                    last_full_window_day(calendar, settings.entry_wait_days, window)
                ),
                "entry_on_next_day": str(last_full_window_day(calendar, 1, window)),
            }
            for window in settings.window_days
        },
    }


def coverage() -> None:
    """Record the real first and last date of every file type."""
    result = build_coverage(load_data_config(CONFIG_PATH), RAW_DIR)
    COVERAGE_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    typer.echo(json.dumps(result, indent=2))
