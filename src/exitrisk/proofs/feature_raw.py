"""Work out features from a download that ends on the jump day.

The other leak tests start from the finished panel. A look-ahead made while that panel was built
would be in every row they see, so they could not find it. Here the raw files are cut, the whole
dataset is built again from them, and only then the features are worked out.

It still cannot see a value that the publisher filled in later, because the download itself was made
in 2026.
"""

import shutil
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import polars as pl

from exitrisk.checks.feature_future import LeakTest, compare
from exitrisk.clean.build import build_panel
from exitrisk.config import Definitions, load_definitions
from exitrisk.features.build import features_on_day
from exitrisk.ingest.download import DataConfig
from exitrisk.jumps.build import load_companies, test_start

DATE_OF = {
    "prices_adjusted": "date",
    "delivery": "date",
    "actions": "ex_date",
    "universe": "rebalance_date",
    "demerger_factors": "ex_date",
}


def spread_days(days: Sequence[int], wanted: int) -> list[int]:
    """Some of the days, evenly spread, with the first and the last one."""
    if len(days) <= wanted or wanted == 1:
        return list(days[:wanted])
    return [days[place * (len(days) - 1) // (wanted - 1)] for place in range(wanted)]


def cut_raw(
    raw_dir: Path, target: Path, config: DataConfig, last: date, rules: Definitions | None = None
) -> DataConfig:
    """Write the raw files as if the download ended on `last`. Return the config for them."""
    if last >= test_start(rules or load_definitions()):
        raise ValueError(f"{last} is in the sealed test period")
    files = [
        (name, path.format(year=year))
        for name, path in config.yearly.items()
        for year in range(config.panel.first_year, last.year + 1)
    ]
    files += [(name, config.single[name]) for name in DATE_OF if name in config.single]
    for name, path in files:
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        rows = pl.scan_parquet(raw_dir / path, hive_partitioning=False)
        rows.filter(pl.col(DATE_OF[name]) <= last).collect().write_parquet(target / path)
    panel = config.panel.model_copy(update={"last_year": last.year})
    return config.model_copy(update={"panel": panel})


def raw_test(
    raw_dir: Path,
    work: Path,
    rows: pl.DataFrame,
    config: DataConfig,
    rules: Definitions,
    listed: pl.DataFrame,
) -> LeakTest:
    """Rebuild everything for some jump days, spread over all years, and compare each feature.

    `listed` holds the doubtful days. `work` is a folder for the cut files. It is removed again.
    """
    chosen = spread_days(rows["day"].unique().sort().to_list(), config.features.raw_cut_days)
    changed, largest, jumps = [], 0.0, 0
    for day in chosen:
        before = rows.filter(pl.col("day") == day)
        last = before["date"][0]
        raw, built = work / "raw", work / "built"
        short = cut_raw(raw_dir, raw, config, last, rules)
        build_panel(short, rules, raw, built, listed.filter(pl.col("date") <= last))
        now = features_on_day(
            load_companies(built / "panel", last, rules),
            pl.read_parquet(built / "events.parquet"),
            pl.read_parquet(built / "doubtful_days.parquet"),
            before["stock_id"].to_list(),
            day,
            rules,
            config.features,
            events_until=day,
        )
        different, gap = compare(now, before, rules.numeric.comparison_tolerance)
        changed += different
        largest, jumps = max(largest, gap), jumps + before.height
        shutil.rmtree(work)
    return LeakTest("raw files", jumps, len(chosen), changed, largest)
