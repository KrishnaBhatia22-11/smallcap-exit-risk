"""Draw a few train jumps for the owner to look at. Every chart ends on the jump day."""

import random
from pathlib import Path
from typing import Any

import matplotlib as mpl
import polars as pl

from exitrisk.config import Definitions

mpl.use("Agg")
import matplotlib.pyplot as plt

TRAIN = "train"
DPI = 110


def pick_jumps(jumps: pl.DataFrame, wanted: int, seed: int) -> pl.DataFrame:
    """Pick train jumps at random: one per year, then again from the start."""
    source = random.Random(seed)
    train = jumps.filter(pl.col("period") == TRAIN).sort("day", "stock_id").with_row_index("place")
    years = {
        str(year[0]): source.sample(group["place"].to_list(), group.height)
        for year, group in train.group_by(pl.col("date").dt.year(), maintain_order=True)
    }
    picked: list[int] = []
    while len(picked) < min(wanted, train.height):
        for places in years.values():
            if places and len(picked) < wanted:
                picked.append(places.pop())
    return train.filter(pl.col("place").is_in(picked)).drop("place")


def market_path(table: pl.DataFrame, day: int, rules: Definitions) -> pl.DataFrame:
    """What the typical small stock did from day t-30 to each day up to day t, starting at 100.

    It follows the stocks that were small on day t-30. On day t it is the market return of the rule.
    """
    first = day - rules.jump.return_days
    start = table.filter((pl.col("day") == first) & pl.col("small")).select(
        "stock_id", start_close="adj_close"
    )
    return (
        table.filter(pl.col("day").is_between(first, day))
        .join(start, on="stock_id")
        .filter(pl.col("traded") | (pl.col("day") == first))
        .group_by("day")
        .agg(market=(pl.col("adj_close") / pl.col("start_close")).median() * 100)
        .sort("day")
    )


def chart_rows(table: pl.DataFrame, stock_id: str, day: int, rules: Definitions) -> pl.DataFrame:
    """The 31 rows from day t-30 to day t, as numbers that start at 100.

    Volume is counted in shares of the jump day, so that a split does not look like more trading.
    """
    first = day - rules.jump.return_days
    rows = table.filter(
        (pl.col("stock_id") == stock_id) & pl.col("day").is_between(first, day)
    ).sort("day")
    if rows["day"].to_list() != list(range(first, day + 1)):
        raise ValueError(f"{stock_id} does not have every day before day {day}")
    rows = rows.join(market_path(table, day, rules), on="day", how="left", maintain_order="left")
    factor = pl.col("adj_factor_cumulative").forward_fill()
    return rows.select(
        "date",
        "traded",
        "upper_locked",
        "lower_locked",
        "market",
        days_before=pl.col("day") - day,
        price=pl.col("adj_close") / pl.col("adj_close").first() * 100,
        volume=pl.col("volume") * (factor.last() / factor).fill_null(1.0),
    )


def draw(rows: pl.DataFrame, title: str, footer: str, path: Path) -> None:
    """Draw price, market, volume and marks. The last point is the jump day."""
    figure, (top, bottom) = plt.subplots(
        2, 1, sharex=True, figsize=(8, 5.5), height_ratios=[3, 1], layout="constrained"
    )
    days = rows["days_before"].to_list()
    top.plot(days, rows["price"].to_list(), color="#1f4e79", label="stock")
    top.plot(days, rows["market"].to_list(), color="#8a8a8a", ls="--", label="typical small stock")
    marks: list[tuple[str, dict[str, Any]]] = [
        ("upper_locked", {"marker": "^", "color": "#2e7d32", "label": "locked at the upper limit"}),
        ("lower_locked", {"marker": "v", "color": "#c62828", "label": "locked at the lower limit"}),
        ("no_trade", {"marker": "x", "color": "#ef6c00", "label": "no trade"}),
    ]
    marked = rows.with_columns(no_trade=~pl.col("traded"))
    for column, style in marks:
        some = marked.filter(pl.col(column))
        if some.height:
            top.scatter(some["days_before"].to_list(), some["price"].to_list(), zorder=3, **style)
    top.set_ylabel("day t-30 = 100")
    top.set_title(title, fontsize=11)
    top.legend(fontsize=8, loc="upper left")
    top.grid(alpha=0.3)
    bottom.bar(days, rows["volume"].to_list(), color="#90a4ae")
    bottom.set_ylabel("shares traded")
    bottom.set_xlabel(f"trading days before the jump day. {footer}", fontsize=8)
    bottom.set_xlim(days[0] - 1, days[-1] + 1)
    figure.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(figure)


def write_charts(
    picked: pl.DataFrame,
    table: pl.DataFrame,
    folder: Path,
    rules: Definitions,
    commit: str,
) -> list[str]:
    """Draw one chart per picked jump and return the file names."""
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for row in picked.iter_rows(named=True):
        rows = chart_rows(table, row["stock_id"], row["day"], rules)
        name = f"{row['date']}_{row['symbol'].replace('&', 'and')}.png"
        title = (
            f"{row['symbol']}, jump day {row['date']}: stock {row['stock_return']:+.0%}, "
            f"market {row['market_period_return']:+.0%}, excess {row['excess_return']:+.0%}"
        )
        draw(rows, title, f"Nothing after it is shown. Code {commit[:7]}", folder / name)
        names.append(name)
    return names
