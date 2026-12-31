"""Run the jump rule on the clean dataset and save the result.

The open part, train and tune, is worked out from a panel that ends with the last tune day. So
nothing in it can depend on the test period. The test jumps go straight into a sealed file, and only
`seal_test_jumps` may read the prices of the test period.

Nothing here looks at a day after a jump: no entry, crash, trapped case, exit or stop.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import polars as pl

from exitrisk.config import Definitions
from exitrisk.features.activity import activity_measures, heavy_activity
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import daily_measures, jumps_in
from exitrisk.jumps.limits import limit_flags
from exitrisk.jumps.market import market_returns
from exitrisk.jumps.marks import add_marks, heavy_only_cheap_locks
from exitrisk.jumps.periods import jump_period, period_table, result_group
from exitrisk.jumps.problems import add_problems
from exitrisk.jumps.seal import SealedError, allowed_counts, write_sealed

TEST = "test"
JUMPS, DROPPED, MATCHES, MARKET = "jumps", "dropped_jumps", "matches", "market_return"
SEALED, TEST_COUNTS = "test_jumps.sealed", "test_counts"
NEEDED = [
    "stock_id",
    "date",
    "day",
    "traded",
    "symbol",
    "series",
    "is_company",
    "high",
    "low",
    "close",
    "prev_close",
    "volume",
    "turnover",
    "adj_factor_cumulative",
    "adj_close",
    "last_raw_close",
    "in_top_list",
    "last_traded_date",
    "price_break",
    "limit_known",
]


@dataclass
class OpenResult:
    """Everything about train and tune. `table` has one row per company and trading day."""

    table: pl.DataFrame
    every_jump: pl.DataFrame
    jumps: pl.DataFrame
    dropped: pl.DataFrame
    matches: pl.DataFrame
    market: pl.DataFrame


def _company_rows(
    panel_dir: Path, last_date: date | None, rules: Definitions, *, sealing: bool = False
) -> pl.LazyFrame:
    """The company rows up to `last_date`, not loaded yet.

    Rows of the test period need the clear word `sealing`. Only `seal_test_jumps` may say it.
    """
    if not sealing and (last_date is None or last_date >= test_start(rules)):
        raise SealedError(f"{last_date or 'the whole panel'} reaches the sealed test period")
    rows = pl.scan_parquet(sorted(panel_dir.glob("panel_*.parquet")))
    if last_date is not None:
        rows = rows.filter(pl.col("date") <= last_date)
    return rows.filter(pl.col("is_company")).select(NEEDED)


def load_companies(panel_dir: Path, last_date: date, rules: Definitions) -> pl.DataFrame:
    """Read the company rows up to and including `last_date`, which must be before the test."""
    return _company_rows(panel_dir, last_date, rules).collect()


def measure(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add everything the jump list needs. Each value uses that day and earlier only."""
    days = rules.jump.return_days
    active = activity_measures(limit_flags(daily_measures(panel, rules), rules), rules)
    return add_marks(active, rules).with_columns(
        start_date=pl.col("date").shift(days).over("stock_id")
    )


def test_start(rules: Definitions) -> date:
    """The first date of the test period."""
    return next(period.start for period in rules.periods.list if period.name == TEST)


def last_open_date(calendar: pl.DataFrame, rules: Definitions) -> date:
    """The last trading day before the test period. No check may look further."""
    last = calendar.filter(pl.col("date") < test_start(rules))["date"].max()
    assert isinstance(last, date)
    return last


def heavy_name(multiple: float) -> str:
    """The column name for one turnover multiple, such as heavy_3x."""
    return f"heavy_{multiple:g}x"


def describe(
    found: pl.DataFrame,
    table: pl.DataFrame,
    events: pl.DataFrame,
    periods: pl.DataFrame,
    rules: Definitions,
) -> pl.DataFrame:
    """Give each jump its period, its returns, its activity and the problems in its window."""
    placed = [jump_period(day, periods) for day in found["day"].to_list()]
    named = found.select("stock_id", "day").with_columns(
        pl.Series("period", [name for name, _ in placed], dtype=pl.String),
        pl.Series("usable", [usable for _, usable in placed], dtype=pl.Boolean),
    )
    locked_often = pl.col("upper_locked_days") >= rules.activity.upper_locked_days
    rows = named.join(table, on=["stock_id", "day"], how="left", maintain_order="left").select(
        "stock_id",
        "symbol",
        "series",
        "period",
        "usable",
        "start_date",
        "date",
        "day",
        "stock_return",
        "market_period_return",
        "excess_return",
        "last_raw_close",
        "turnover_multiple",
        "upper_locked_days",
        *(
            heavy_activity(rules, multiple).alias(heavy_name(multiple))
            for multiple in rules.activity.report_multiples
        ),
        heavy_by_locked_days=locked_often,
        sure_locked_days="sure_locked_days",
        heavy_only_cheap_locks=heavy_only_cheap_locks(rules),
        late="late",
    )
    groups = [
        result_group(day, close, rules) for day, close in rows["date", "last_raw_close"].iter_rows()
    ]
    rows = rows.with_columns(pl.Series("result_group", groups, dtype=pl.String))
    return add_problems(rows, events, rules).sort("day", "stock_id")


def open_part(
    panel: pl.DataFrame, events: pl.DataFrame, calendar: pl.DataFrame, rules: Definitions
) -> OpenResult:
    """Work out train and tune. The panel must end before the test period starts."""
    first_test_day = test_start(rules)
    if panel["date"].max() >= first_test_day:  # type: ignore[operator]
        raise ValueError("the panel for train and tune reaches into the test period")
    level = rules.jump.excess_threshold
    table = measure(panel, rules)
    found = jumps_in(table, rules, level)
    periods = period_table(calendar.filter(pl.col("date") < first_test_day), rules)
    every = describe(found, table, events, periods, rules)
    usable = every.filter(pl.col("usable"))
    matches = (
        find_matches(table, found, rules, level)
        .join(usable.select("stock_id", "day"), on=["stock_id", "day"], how="semi")
        .sort("day", "stock_id", "rank")
    )
    market = market_returns(table, rules).join(calendar.select("day", "date"), on="day")
    return OpenResult(
        table=table,
        every_jump=every,
        jumps=usable.drop("usable"),
        dropped=every.filter(~pl.col("usable")).drop("usable"),
        matches=matches,
        market=market.select("date", "day", "market_period_return", "market_stocks").sort("day"),
    )


def seal_test_jumps(
    panel_dir: Path,
    events: pl.DataFrame,
    calendar: pl.DataFrame,
    rules: Definitions,
    path: Path,
    metadata: dict[str, str],
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Write the jumps of the test period into the sealed file.

    Returned are the earlier jumps, which are not secret, and the allowed counts. The test jumps
    themselves never leave this function.
    """
    table = measure(_company_rows(panel_dir, None, rules, sealing=True).collect(), rules)
    found = jumps_in(table, rules, rules.jump.excess_threshold)
    every = describe(found, table, events, period_table(calendar, rules), rules)
    in_test = pl.col("period") == TEST
    write_sealed(every.filter(in_test), path, metadata)
    return every.filter(~in_test), allowed_counts(every.filter(in_test & pl.col("usable")))


def save(table: pl.DataFrame, folder: Path, name: str, metadata: dict[str, str]) -> None:
    """Write one open result file."""
    table.write_parquet(folder / f"{name}.parquet", metadata=metadata)


def build_jumps(
    data_dir: Path, folder: Path, rules: Definitions, metadata: dict[str, str]
) -> OpenResult:
    """Write all jump files. Return the open part for the checks; the test part is not returned."""
    folder.mkdir(parents=True, exist_ok=True)
    calendar = pl.read_parquet(data_dir / "calendar.parquet").select("date", "day")
    events = pl.read_parquet(data_dir / "events.parquet")
    last_open = last_open_date(calendar, rules)
    earlier, counts = seal_test_jumps(
        data_dir / "panel", events, calendar, rules, folder / SEALED, metadata
    )
    result = open_part(
        load_companies(data_dir / "panel", last_open, rules),
        events.filter(pl.col("date") <= last_open),
        calendar,
        rules,
    )
    if not earlier.equals(result.every_jump):
        raise RuntimeError("train and tune jumps change when the test period is cut off")
    save(counts, folder, TEST_COUNTS, metadata)
    save(result.jumps, folder, JUMPS, metadata)
    save(result.dropped, folder, DROPPED, metadata)
    save(result.matches, folder, MATCHES, metadata)
    save(result.market, folder, MARKET, metadata)
    return result
