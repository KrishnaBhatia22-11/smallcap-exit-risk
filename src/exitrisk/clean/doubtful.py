"""The list of doubtful days: days on which a price check found a likely error on our side.

Each day becomes a price break, so a jump near it leaves the main results. No price is ever changed.
"""

import hashlib
from pathlib import Path

import polars as pl

from exitrisk.config import Definitions

COLUMNS = ["symbol", "isin", "date", "type", "evidence"]


def load_doubtful_days(rules: Definitions, root: Path = Path()) -> pl.DataFrame:
    """Read the list that the rules name. A changed list is refused."""
    wanted = rules.price_break.doubtful_days
    content = (root / wanted.file).read_bytes()
    if hashlib.sha256(content).hexdigest() != wanted.sha256:
        raise ValueError(f"{wanted.file} does not fit its checksum in the rules")
    listed = pl.read_csv(content, try_parse_dates=True)
    if listed.columns != COLUMNS or listed.height != wanted.rows:
        raise ValueError(f"{wanted.file} does not have the columns or rows that the rules name")
    return listed


def place_doubtful_days(
    listed: pl.DataFrame, ids: pl.DataFrame, traded: pl.DataFrame
) -> pl.DataFrame:
    """Find the stock of each listed day.

    `ids` links each ISIN with its stock_id, and `traded` holds the days on which stocks traded. A
    day that fits no stock or no trade is an error, because it would quietly do nothing.
    """
    codes = ids.select("isin", "stock_id").unique()
    found = listed.join(codes, on="isin", how="left", maintain_order="left")
    lost = found.join(traded, on=["stock_id", "date"], how="anti")
    if lost.height:
        names = [f"{symbol} {day}" for symbol, day in lost["symbol", "date"].iter_rows()]
        raise ValueError(f"doubtful days without a trade in the data: {names}")
    return found.select("stock_id", "date", "type").sort("stock_id", "date")
