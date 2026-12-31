"""Say in the event files which rules made them, so that old events never meet new rules."""

import hashlib
import json
from pathlib import Path

import polars as pl

from exitrisk.config import Definitions

KEY = "rules_mark"
FILES = ("events", "doubtful_days")


def rules_mark(rules: Definitions) -> str:
    """A checksum of every rule, without the version name.

    The rules hold the checksum of the list of doubtful days, so another list changes this one too.
    """
    content = json.dumps(rules.model_dump(mode="json", exclude={"version"}), sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def check_built_with(data_dir: Path, rules: Definitions) -> None:
    """Stop if the events were built with other rules or another list of doubtful days."""
    for name in FILES:
        made_with = pl.read_parquet_metadata(data_dir / f"{name}.parquet").get(KEY)
        if made_with != rules_mark(rules):
            raise ValueError(
                f"{name}.parquet was built with other rules. Run `exitrisk panel` first"
            )
