"""Keep the jumps of the test period closed until the study is ready for them.

The sealed file is not a normal Parquet file: its bytes are stored backwards after a short warning.
So no data tool can open it by accident. This is a guard against mistakes, not a lock against
people.
"""

import io
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

WARNING = b"SEALED: jumps of the test period. Open only with read_sealed(..., unseal=True).\n"
LOG_HEAD = (
    "# Every time the test period was opened\n\n| time (UTC) | file | reason |\n|---|---|---|\n"
)


class SealedError(RuntimeError):
    """Somebody tried to read the test period without saying so."""


def write_sealed(table: pl.DataFrame, path: Path, metadata: dict[str, str]) -> None:
    """Write a table so that only `read_sealed` can read it."""
    buffer = io.BytesIO()
    table.write_parquet(buffer, metadata=metadata)
    path.write_bytes(WARNING + buffer.getvalue()[::-1])


def read_sealed(path: Path, log: Path, *, unseal: bool = False, reason: str = "") -> pl.DataFrame:
    """Read the sealed file, but only if asked clearly and with a reason. The log comes first."""
    if not unseal:
        raise SealedError(f"{path.name} is sealed. It needs unseal=True and a reason.")
    if not reason.strip():
        raise SealedError("Opening the test period needs a reason for the log.")
    content = path.read_bytes()
    if not content.startswith(WARNING):
        raise SealedError(f"{path.name} is not a sealed file.")
    if not log.exists():
        log.write_text(LOG_HEAD, encoding="utf-8", newline="\n")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    safe = " ".join(reason.split()).replace("|", "/")
    with log.open("a", encoding="utf-8", newline="\n") as file:
        file.write(f"| {now} | {path.name} | {safe} |\n")
    return pl.read_parquet(io.BytesIO(content[len(WARNING) :][::-1]))


def allowed_counts(jumps: pl.DataFrame) -> pl.DataFrame:
    """The only two numbers about the test period that may be shown: jumps and stocks per year."""
    return (
        jumps.group_by(year=pl.col("date").dt.year())
        .agg(
            pl.len().cast(pl.Int64).alias("jumps"),
            pl.col("stock_id").n_unique().cast(pl.Int64).alias("stocks"),
        )
        .sort("year")
    )
