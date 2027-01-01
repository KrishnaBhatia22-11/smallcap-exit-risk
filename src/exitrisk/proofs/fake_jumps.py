"""Treat ordinary stocks as if they had jumped. Our comparison should then find no difference."""

import random

import polars as pl

from exitrisk.config import Definitions
from exitrisk.evaluate.runs import Run
from exitrisk.jumps.comparison import candidates, find_matches, with_match_values
from exitrisk.outcomes.build import JumpList, OpenData, Study, run_study

KEYS = ["stock_id", "date", "day"]
PLACED = [*KEYS, "period"]


def ordinary_stocks(data: OpenData, found: JumpList, rules: Definitions) -> dict[int, list[str]]:
    """For each day, the stocks that could have been a match, before turnover and price."""
    days = found.jumps.select("day").unique()
    pool = candidates(
        with_match_values(data.table, rules),
        found.every_jump,
        rules,
        rules.jump.excess_threshold,
    ).join(days, on="day", how="semi")
    return {
        day: sorted(names)
        for day, names in pool.group_by("day").agg(pl.col("match_id")).iter_rows()
    }


def draw_fakes(used: pl.DataFrame, pool: dict[int, list[str]], seed: int) -> pl.DataFrame:
    """Draw one ordinary stock for each used jump, on the same day. No stock twice on one day."""
    source = random.Random(seed)
    rows = []
    counts = used.group_by("day", "date", "period").len("wanted").sort("day")
    for day, when, period, wanted in counts.iter_rows():
        names = pool.get(day, [])
        rows += [
            (name, when, day, period) for name in source.sample(names, min(wanted, len(names)))
        ]
    columns = used.select(PLACED).schema
    return pl.DataFrame(rows, schema=columns, orient="row").sort("day", "stock_id")


def fake_study(
    data: OpenData, found: JumpList, fakes: pl.DataFrame, run: Run, rules: Definitions
) -> Study:
    """Match the fake jumps by the same rule, and follow them and their matches.

    The fakes count as jumps, so no fake can be the match of another fake on that day or in the next
    60 days. The real jumps still count too.
    """
    marked = pl.concat([found.every_jump.select(KEYS), fakes.select(KEYS)])
    matches = (
        find_matches(data.table, marked, rules, run.excess_threshold)
        .join(fakes, on=["stock_id", "day"], how="semi")
        .sort("day", "stock_id", "rank")
    )
    closes = data.table.select("stock_id", "day", "last_raw_close", "symbol")
    rows = fakes.join(closes, on=["stock_id", "day"], how="left", maintain_order="left")
    return run_study(data, rows, matches, run, rules)
