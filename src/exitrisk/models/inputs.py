"""The door to the features and labels for a rule or a model.

Inputs are checked against the list in the plan. An outcome, a date, a name or any unknown column is
refused, and so is a file that changed after the checks, or a jump whose date does not fit its
period. This guards against mistakes. It cannot stop somebody who reads the files another way.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import polars as pl

from exitrisk.config import load_definitions
from exitrisk.evaluate.labels import FUTURE, LABELS, WARNING
from exitrisk.features.catalog import KEYS, NAMES

FEATURE_FILE = "features.parquet"
LABEL_FILE = "labels_for_training.parquet"
CHECKSUMS = "checksums.json"
OPEN_PERIODS = ("train", "tune")


class InputError(ValueError):
    """Somebody asked for an input that is not a feature of the plan."""


@dataclass(frozen=True)
class TrainingData:
    """Inputs and answers, in the same order but never in one table. `keys` say which jump it is."""

    keys: pl.DataFrame
    inputs: pl.DataFrame
    answers: pl.Series


def check_inputs(names: Sequence[str]) -> None:
    """Refuse every input that is not a feature of the plan."""
    future = [name for name in names if name.startswith(FUTURE)]
    if future:
        raise InputError(f"{future} are known only after the jump day and can never be an input")
    unknown = [name for name in names if name not in NAMES]
    if unknown:
        raise InputError(f"{unknown} are not features of the plan")
    if not names or len(set(names)) != len(names):
        raise InputError("name each input once, and at least one")


def checksums(folder: Path) -> dict[str, str]:
    """The SHA-256 of the feature file and the label file."""
    return {
        name: sha256((folder / name).read_bytes()).hexdigest()
        for name in (FEATURE_FILE, LABEL_FILE)
    }


def write_checksums(folder: Path) -> None:
    """Say which files were checked. Without this the files cannot be loaded."""
    text = json.dumps(checksums(folder), indent=1) + "\n"
    (folder / CHECKSUMS).write_text(text, encoding="utf-8", newline="\n")


def _check_files(folder: Path) -> None:
    """Refuse files that were never checked, or that changed since."""
    path = folder / CHECKSUMS
    if not path.exists():
        raise InputError("these files were not checked. Run `exitrisk features` first")
    if json.loads(path.read_text(encoding="utf-8")) != checksums(folder):
        raise InputError("the features or labels changed after they were checked")


def _check_periods(rows: pl.DataFrame) -> None:
    """Every jump must lie in an open period, and its date must fit that period."""
    fits = pl.lit(False)
    for period in load_definitions().periods.list:
        if period.name in OPEN_PERIODS:
            inside = pl.col("date").is_between(pl.lit(period.start), pl.lit(period.end))
            fits = fits | ((pl.col("period") == period.name) & inside)
    if not rows.select(fits.all()).item():
        raise InputError("a jump has a date that does not fit its period, or a sealed period")


def _features(folder: Path) -> pl.DataFrame:
    """The whole feature file, if it holds exactly what the plan says."""
    _check_files(folder)
    path = folder / FEATURE_FILE
    if WARNING in pl.read_parquet_metadata(path):
        raise InputError(f"{path.name} says that it knows the future")
    rows = pl.read_parquet(path)
    if rows.columns != [*KEYS, *NAMES]:
        raise InputError(f"{path.name} does not hold exactly the features of the plan")
    _check_periods(rows)
    return rows


def _check_period_name(period: str) -> None:
    """Only train and tune may be asked for, one at a time."""
    if period not in OPEN_PERIODS:
        raise InputError(f"{period} is not train or tune")


def load_inputs(folder: Path, names: Sequence[str], period: str) -> pl.DataFrame:
    """The chosen features of every jump of one open period, and nothing else."""
    check_inputs(names)
    _check_period_name(period)
    return _features(folder).filter(pl.col("period") == period).select(names)


def load_training(folder: Path, answer: str, names: Sequence[str], period: str) -> TrainingData:
    """Inputs and answers of one open period. Jumps without an answer are left out."""
    check_inputs(names)
    if answer not in LABELS:
        raise InputError(f"{answer} is not a label")
    _check_period_name(period)
    labels = pl.read_parquet(folder / LABEL_FILE).select("stock_id", "day", answer)
    rows = (
        _features(folder)
        .filter(pl.col("period") == period)
        .join(labels, on=["stock_id", "day"], how="left", maintain_order="left", validate="1:1")
        .filter(pl.col(answer).is_not_null())
    )
    return TrainingData(rows.select(KEYS), rows.select(names), rows[answer])
