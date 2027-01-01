"""The only door to the features and labels for a rule or a model.

Inputs are checked against the list in the plan. An outcome, a date, a name or any unknown column is
refused, so nothing that knows the future can become an input.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from exitrisk.evaluate.labels import FUTURE, LABELS, WARNING
from exitrisk.features.catalog import KEYS, NAMES

FEATURE_FILE = "features.parquet"
LABEL_FILE = "labels_for_training.parquet"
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


def _features(folder: Path) -> pl.DataFrame:
    """The whole feature file, if it holds exactly what the plan says."""
    path = folder / FEATURE_FILE
    if WARNING in pl.read_parquet_metadata(path):
        raise InputError(f"{path.name} says that it knows the future")
    rows = pl.read_parquet(path)
    if rows.columns != [*KEYS, *NAMES]:
        raise InputError(f"{path.name} does not hold exactly the features of the plan")
    return rows


def load_inputs(folder: Path, names: Sequence[str]) -> pl.DataFrame:
    """The chosen features of every jump, and nothing else."""
    check_inputs(names)
    return _features(folder).select(names)


def load_training(folder: Path, answer: str, names: Sequence[str], period: str) -> TrainingData:
    """Inputs and answers of one open period. Jumps without an answer are left out."""
    check_inputs(names)
    if answer not in LABELS:
        raise InputError(f"{answer} is not a label")
    if period not in OPEN_PERIODS:
        raise InputError(f"{period} is not train or tune")
    labels = pl.read_parquet(folder / LABEL_FILE).select("stock_id", "day", answer)
    rows = (
        _features(folder)
        .filter(pl.col("period") == period)
        .join(labels, on=["stock_id", "day"], how="left", maintain_order="left", validate="1:1")
        .filter(pl.col(answer).is_not_null())
    )
    return TrainingData(rows.select(KEYS), rows.select(names), rows[answer])
