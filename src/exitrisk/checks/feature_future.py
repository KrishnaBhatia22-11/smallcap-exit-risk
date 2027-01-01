"""Try to make a feature change by changing only what nobody could know on the jump day.

Three tests: the rows after the jump day are cut off, they are filled with nonsense, and all
adjusted prices of a stock are multiplied by one number, as a later split would do.

These tests start from the finished panel. They cannot see a look-ahead that was made while the
panel was built: `proofs/feature_raw.py` looks for that. And they cannot see values that the
publisher filled in later and that already sit in rows up to the jump day, such as a corrected
price.
"""

import random
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date
from functools import partial
from pathlib import Path

import polars as pl

from exitrisk.config import Definitions
from exitrisk.features.build import feature_rows, features_on_day, price_break_days
from exitrisk.features.catalog import NAMES
from exitrisk.ingest.download import FeatureSettings
from exitrisk.jumps.build import load_companies, measure
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.problems import PRICE_BREAK

PAIR = ["stock_id", "day"]
Change = tuple[str, int, str]
NOTHING = 1e-12  # Below this two numbers are both zero for us.


@dataclass(frozen=True)
class LeakTest:
    """The result of one test. `changed` names stock, day and feature."""

    name: str
    jumps: int
    days: int
    changed: list[Change]
    largest_gap: float


def compare(
    now: pl.DataFrame, before: pl.DataFrame, tolerance: float
) -> tuple[list[Change], float]:
    """List every feature that differs, and the largest relative gap between two numbers."""
    if now.select(PAIR).rows() != before.select(PAIR).rows():
        raise ValueError("the two tables do not hold the same jumps")
    changed: list[Change] = []
    largest = 0.0
    keys = before.select(PAIR).rows()
    for name in NAMES:
        pairs = zip(keys, now[name].to_list(), before[name].to_list(), strict=True)
        for (stock, day), value, other in pairs:
            if value is None or other is None:
                same = value is other
            else:
                gap = abs(value - other)
                relative = 0.0 if gap <= NOTHING else gap / max(abs(value), abs(other))
                largest = max(largest, relative)
                same = relative <= tolerance
            if not same:
                changed.append((stock, day, name))
    return changed, largest


def nonsense_after(panel: pl.DataFrame, day: int, days: int, source: random.Random) -> pl.DataFrame:
    """Keep every row up to `day`, fill the next `days` days with nonsense, drop the rest."""
    past = panel.filter(pl.col("day") <= day)
    later = panel.filter(pl.col("day") > day, pl.col("day") <= day + days)
    size, seed = pl.len(), source.randrange(2**32)

    def noise(number: int, low: float, high: float) -> pl.Expr:
        order = pl.int_range(size).shuffle(seed + number)
        return low + (high - low) * order / size

    def coin(number: int) -> pl.Expr:
        return pl.int_range(size).shuffle(seed + number) % 2 == 0

    wild = later.with_columns(
        *(
            noise(number, 0.01, 90_000.0).alias(name)
            for number, name in enumerate(
                ("high", "low", "close", "prev_close", "adj_close", "last_raw_close", "turnover")
            )
        ),
        volume=noise(10, 1, 1e9).cast(pl.Int64),
        adj_factor_cumulative=noise(11, 0.001, 50.0),
        traded=coin(12),
        in_top_list=coin(13),
        limit_known=coin(14),
        series=pl.when(coin(15)).then(pl.lit("BZ")).otherwise(pl.lit("EQ")),
        symbol=pl.lit("NONSENSE"),
    )
    return pl.concat([past, wild.select(past.columns)]).sort("stock_id", "date")


def _cut_day(
    panel: pl.DataFrame,
    events: pl.DataFrame,
    doubtful: pl.DataFrame,
    stocks: list[str],
    day: int,
    rules: Definitions,
    settings: FeatureSettings,
) -> pl.DataFrame:
    """The features as on the evening of that day, by the function for new jumps."""
    past = panel.filter(pl.col("day") <= day)
    return features_on_day(
        past,
        events.filter(pl.col("day") <= day),
        doubtful,
        stocks,
        day,
        rules,
        settings,
        events_until=day,
    )


def _nonsense_day(
    panel: pl.DataFrame,
    events: pl.DataFrame,
    doubtful: pl.DataFrame,
    stocks: list[str],
    day: int,
    rules: Definitions,
    settings: FeatureSettings,
) -> pl.DataFrame:
    """The features by the way the whole list is built, with nonsense after that day."""
    source = random.Random(settings.seed + day)
    table = measure(nonsense_after(panel, day, settings.nonsense_days, source), rules)
    found = jumps_in(table, rules, rules.jump.excess_threshold)
    false_breaks = pl.DataFrame(
        {"stock_id": stocks * 2, "day": [day + 1] * len(stocks) + [day + 2] * len(stocks)},
        schema={"stock_id": pl.String, "day": pl.Int64},
    ).with_columns(kind=pl.lit(PRICE_BREAK))
    known = events.filter(pl.col("day") <= day).select("stock_id", "day", "kind")
    breaks = price_break_days(pl.concat([known, false_breaks]), doubtful)
    wanted = pl.DataFrame({"stock_id": stocks, "day": [day] * len(stocks)})
    return feature_rows(table, found, wanted, breaks, rules, settings)


TESTS = {"cut": _cut_day, "nonsense": _nonsense_day}


def _some_days(
    folder: Path, last: date, rules: Definitions, settings: FeatureSettings, part: pl.DataFrame
) -> dict[str, tuple[list[Change], float]]:
    """Both tests for some of the jump days. It reads the data itself, so it can run apart."""
    panel = load_companies(folder / "panel", last, rules)
    events = pl.read_parquet(folder / "events.parquet")
    doubtful = pl.read_parquet(folder / "doubtful_days.parquet")
    changed: dict[str, list[Change]] = {name: [] for name in TESTS}
    largest = dict.fromkeys(TESTS, 0.0)
    for before in part.partition_by("day", maintain_order=True):
        stocks, day = before["stock_id"].to_list(), before["day"][0]
        for name, work in TESTS.items():
            now = work(panel, events, doubtful, stocks, day, rules, settings)
            different, gap = compare(now, before, rules.numeric.comparison_tolerance)
            changed[name] += different
            largest[name] = max(largest[name], gap)
    return {name: (changed[name], largest[name]) for name in TESTS}


def _parts(rows: pl.DataFrame, size: int) -> Iterator[pl.DataFrame]:
    """Groups of jump days. Each group mixes early and late days, so they take equally long."""
    days = rows["day"].unique().sort().to_list()
    groups = max(1, -(-len(days) // size))
    for start in range(groups):
        yield rows.filter(pl.col("day").is_in(days[start::groups]))


def leak_tests(
    folder: Path,
    rows: pl.DataFrame,
    last: date,
    rules: Definitions,
    settings: FeatureSettings,
    progress: Callable[[str], None] = lambda _: None,
    days_per_part: int = 20,
) -> list[LeakTest]:
    """Cut, and then nonsense, after every jump day of `rows`. `folder` is the open copy."""
    work = partial(_some_days, folder, last, rules, settings)
    parts = list(_parts(rows, days_per_part))
    done: list[dict[str, tuple[list[Change], float]]] = []
    if settings.workers == 1:
        done = [work(part) for part in parts]
    else:
        with ProcessPoolExecutor(settings.workers) as pool:
            for number, result in enumerate(pool.map(work, parts), start=1):
                done.append(result)
                if number % 10 == 0 or number == len(parts):
                    bad = sum(len(changes) for one in done for changes, _ in one.values())
                    progress(f"leak tests: {number} of {len(parts)} parts, {bad} changed")
    return [
        LeakTest(
            name=name,
            jumps=rows.height,
            days=rows["day"].n_unique(),
            changed=sorted(change for one in done for change in one[name][0]),
            largest_gap=max((one[name][1] for one in done), default=0.0),
        )
        for name in TESTS
    ]


def split_test(
    folder: Path, rows: pl.DataFrame, last: date, rules: Definitions, settings: FeatureSettings
) -> LeakTest:
    """Multiply all adjusted prices of each stock by its own number and compare everything."""
    source = random.Random(settings.seed)
    panel = load_companies(folder / "panel", last, rules)
    factors = pl.DataFrame({"stock_id": panel["stock_id"].unique().sort()}).with_columns(
        pl.Series("later", [source.uniform(0.01, 10) for _ in range(panel["stock_id"].n_unique())])
    )
    other = panel.join(factors, on="stock_id", maintain_order="left").with_columns(
        pl.col("adj_close", "adj_factor_cumulative") * pl.col("later")
    )
    table = measure(other.drop("later"), rules)
    found = jumps_in(table, rules, rules.jump.excess_threshold)
    breaks = price_break_days(
        pl.read_parquet(folder / "events.parquet"),
        pl.read_parquet(folder / "doubtful_days.parquet"),
    )
    now = feature_rows(table, found, rows, breaks, rules, settings)
    changed, largest = compare(now, rows, rules.numeric.comparison_tolerance)
    return LeakTest("later split", rows.height, rows["day"].n_unique(), changed, largest)
