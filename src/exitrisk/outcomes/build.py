"""Work out the outcomes of train and tune from a copy of the data that ends with 2021.

The copy comes first, and everything else reads only the copy. So no price, trade or event from the
test period can reach a result, not even by mistake.
"""

import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import polars as pl

from exitrisk.clean.build_mark import check_built_with
from exitrisk.config import Definitions
from exitrisk.evaluate.runs import Run
from exitrisk.jumps.build import (
    DROPPED,
    JUMPS,
    MATCHES,
    describe,
    last_open_date,
    load_companies,
    measure,
)
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import period_table
from exitrisk.outcomes.history import stock_paths
from exitrisk.outcomes.jump import JumpOutcome
from exitrisk.outcomes.windows import Market, Windows, events_by_stock, follow, future_columns

WARNING = "knows_the_future"
NOTE = "every future_ column is known only after the jump day and may never be a feature"


class OtherRulesError(ValueError):
    """The jump files were made with other rules."""


@dataclass(frozen=True)
class OpenData:
    """Everything that is known up to the last open day."""

    table: pl.DataFrame
    events: pl.DataFrame
    calendar: pl.DataFrame
    last_day: int
    market: Market


@dataclass(frozen=True)
class JumpList:
    """The jumps of one threshold, and their matches in the same order."""

    jumps: pl.DataFrame
    every_jump: pl.DataFrame
    matches: pl.DataFrame


@dataclass(frozen=True)
class Study:
    """One run: the jumps with their outcomes, and the outcomes of the matches of each jump."""

    run: Run
    jumps: Windows
    matches: Windows
    groups: list[range]

    def match_outcomes(self) -> list[list[JumpOutcome]]:
        """The outcomes of the matches, one list for each jump."""
        return [[self.matches.outcomes[place] for place in group] for group in self.groups]


def check_jump_files(folder: Path, rules: Definitions) -> None:
    """Refuse jump and match files that another version of the rules has made."""
    for name in (JUMPS, DROPPED, MATCHES):
        made_with = pl.read_parquet_metadata(folder / f"{name}.parquet").get("rules_version")
        if made_with != rules.version:
            raise OtherRulesError(
                f"{name}.parquet was made with rules {made_with}, not {rules.version}. "
                "Run `exitrisk jumps` first"
            )


def copy_open_part(data_dir: Path, target: Path, rules: Definitions) -> date:
    """Write a copy of the data that ends with the last trading day before the test period.

    The sealed file is not copied, and neither are the saved stop labels. Files of later years are
    not opened.
    """
    if target.exists():
        shutil.rmtree(target)
    (target / "panel").mkdir(parents=True)
    (target / "jumps").mkdir()
    calendar = pl.read_parquet(data_dir / "calendar.parquet").select("date", "day")
    last = last_open_date(calendar, rules)
    calendar.filter(pl.col("date") <= last).write_parquet(target / "calendar.parquet")
    for file in sorted((data_dir / "panel").glob("panel_*.parquet")):
        if int(file.stem.rpartition("_")[-1]) <= last.year:
            shutil.copyfile(file, target / "panel" / file.name)
    for name in ("events", "doubtful_days"):
        metadata = pl.read_parquet_metadata(data_dir / f"{name}.parquet")
        kept = {key: value for key, value in metadata.items() if not key.startswith("ARROW")}
        rows = pl.read_parquet(data_dir / f"{name}.parquet")
        if "ex_date" in rows.columns:
            check_placement(rows, last)
        rows.filter(pl.col("date") <= last).write_parquet(target / f"{name}.parquet", metadata=kept)
    for name in (JUMPS, DROPPED, MATCHES):
        shutil.copyfile(
            data_dir / "jumps" / f"{name}.parquet", target / "jumps" / f"{name}.parquet"
        )
    return last


def check_placement(events: pl.DataFrame, last: date) -> None:
    """Stop if an event was moved over the last open day because of when the stock traded next."""
    moved = events.filter((pl.col("ex_date") <= last) & (pl.col("date") > last))
    if moved.height:
        raise ValueError(f"{moved.height} events are placed by a trade in the test period")


def load_open(folder: Path, rules: Definitions) -> OpenData:
    """Read the copy, and work out the daily measures and the stock histories."""
    check_built_with(folder, rules)
    check_jump_files(folder / "jumps", rules)
    calendar = pl.read_parquet(folder / "calendar.parquet").sort("day")
    last_date, last_day = calendar["date"][-1], calendar["day"][-1]
    if calendar["day"].to_list() != list(range(last_day + 1)):
        raise ValueError("the trading days are not numbered 0, 1, 2 and so on")
    events = pl.read_parquet(folder / "events.parquet")
    table = measure(load_companies(folder / "panel", last_date, rules), rules)
    market = Market(
        paths=stock_paths(table, last_day, rules),
        dates=calendar["date"].to_list(),
        events=events_by_stock(events, last_date),
    )
    return OpenData(table, events, calendar, last_day, market)


def jump_list(data: OpenData, rules: Definitions, threshold: float) -> JumpList:
    """Find the jumps and their matches for one line of the excess return."""
    found = jumps_in(data.table, rules, threshold)
    every = describe(found, data.table, data.events, period_table(data.calendar, rules), rules)
    usable = every.filter(pl.col("usable")).drop("usable")
    matches = (
        find_matches(data.table, found, rules, threshold)
        .join(usable.select("stock_id", "day"), on=["stock_id", "day"], how="semi")
        .sort("day", "stock_id", "rank")
    )
    return JumpList(usable, every, matches)


def check_saved_list(folder: Path, found: JumpList) -> None:
    """The saved jumps and matches must be those that the rules give today."""
    saved = pl.read_parquet(folder / f"{JUMPS}.parquet")
    matches = pl.read_parquet(folder / f"{MATCHES}.parquet")
    if not saved.equals(found.jumps) or not matches.equals(found.matches):
        raise OtherRulesError("the saved jumps or matches are not what the rules give today")


def match_days(matches: pl.DataFrame, table: pl.DataFrame) -> pl.DataFrame:
    """Each comparison stock on the day of its jump, with its own raw close on that day."""
    closes = table.select("day", "last_raw_close", "symbol", match_id="stock_id")
    return (
        matches.select(
            "day", "date", "rank", "match_id", jump_stock_id="stock_id", stock_id="match_id"
        )
        .join(closes, on=["match_id", "day"], how="left", maintain_order="left")
        .drop("match_id")
    )


def groups_of(jumps: pl.DataFrame, days: pl.DataFrame) -> list[range]:
    """For each jump, the places of its matches. Both tables are in order of day and stock."""
    counted = days.with_row_index("place").group_by("jump_stock_id", "day", maintain_order=True)
    spans = counted.agg(first=pl.col("place").min(), count=pl.len())
    joined = jumps.select("stock_id", "day").join(
        spans,
        left_on=["stock_id", "day"],
        right_on=["jump_stock_id", "day"],
        how="left",
        maintain_order="left",
    )
    groups = [
        range(0) if first is None else range(first, first + count)
        for first, count in joined.select("first", "count").iter_rows()
    ]
    if sum(map(len, groups)) != days.height:
        raise ValueError("some matches belong to no jump")
    return groups


def run_study(
    data: OpenData, jumps: pl.DataFrame, matches: pl.DataFrame, run: Run, rules: Definitions
) -> Study:
    """Follow each jump and each match through its window."""
    days = match_days(matches, data.table)
    return Study(
        run=run,
        jumps=follow(jumps, data.market, run, rules),
        matches=follow(days, data.market, run, rules),
        groups=groups_of(jumps, days),
    )


def save_windows(study: Study, data: OpenData, folder: Path, metadata: dict[str, str]) -> None:
    """Write one row per jump and one per match. Every outcome column starts with `future_`."""
    folder.mkdir(parents=True, exist_ok=True)
    marked = {**metadata, WARNING: NOTE}
    for name, windows in (("jump_outcomes", study.jumps), ("match_outcomes", study.matches)):
        rows = pl.concat([windows.days, future_columns(windows, data.market)], how="horizontal")
        rows.write_parquet(folder / f"{name}.parquet", metadata=marked)


def last_date_used(folder: Path) -> date:
    """The latest date in the copied panel. It proves that the copy ends in time."""
    files = sorted((folder / "panel").glob("panel_*.parquet"))
    latest = pl.scan_parquet(files).select(pl.col("date").max()).collect().item()
    assert isinstance(latest, date)
    return latest
