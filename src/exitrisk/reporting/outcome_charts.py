"""The five charts of Phase 4. Blue is always the jumps, and orange always the comparison stocks."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import matplotlib as mpl
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator

from exitrisk.evaluate.rates import left_out_reason
from exitrisk.outcomes.build import Study

mpl.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT, GRID = "#191919", "#666666", "#e7e7e7"
JUMPS, MATCHES = "#257de0", "#f47230"
DPI = 120
NAMES = {"together": "train and tune", "train": "train, 2012-2019", "tune": "tune, 2020-2021"}


def share(value: float, _: object = None) -> str:
    """The true value of a mark on an axis. Rounding 2.5% to 2% would be wrong."""
    return f"{round(100 * value, 1):g}%"


def start(title: str, subtitle: str, height: float = 4.5) -> tuple[Figure, Axes]:
    """An empty chart with a title that says what is shown."""
    figure, axis = plt.subplots(figsize=(8.5, height), layout="constrained")
    room = "\n" * (1 + subtitle.count("\n"))
    axis.set_title(title + room, loc="left", fontsize=13, color=INK)
    axis.text(0, 1.02, subtitle, transform=axis.transAxes, fontsize=9, color=SOFT)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color("#c2c2c2")
    axis.tick_params(colors=SOFT, length=0)
    axis.set_axisbelow(True)
    return figure, axis


def finish(figure: Figure, axis: Axes, path: Path, commit: str, legend: bool = True) -> None:
    """Add the legend and the code version, and save."""
    if legend:
        # Under the plot, so that it can never cover a line.
        figure.legend(
            loc="outside lower center", ncols=2, frameon=False, fontsize=9, labelcolor=INK
        )
    figure.text(0.995, 0.985, f"code {commit[:7]}", ha="right", va="top", fontsize=7, color=SOFT)
    figure.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(figure)


def dots(axis: Axes, found: dict[str, Any], places: Sequence[float], names: dict[str, str]) -> None:
    """Jumps and matches as dots with their 95% ranges, one pair per line."""
    for name, place in zip(NAMES, places, strict=True):
        line = found[name]
        for side, key, color, label in (
            (0.14, "rate", JUMPS, "after jumps"),
            (-0.14, "match_rate", MATCHES, "similar stocks without a jump"),
        ):
            value = line[key]
            span = line["rate_range" if key == "rate" else "match_range"]
            if value is None or span is None:
                continue
            first = label if name == "together" else None
            axis.plot(span, [place + side] * 2, color=color, lw=2, solid_capstyle="round")
            axis.scatter([value], [place + side], s=60, color=color, label=first, zorder=3)
            axis.annotate(
                f"{value:.1%}",
                (value, place + side),
                xytext=(0, 7 if side > 0 else -7),
                textcoords="offset points",
                ha="center",
                va="bottom" if side > 0 else "top",
                fontsize=9,
                color=INK,
            )
    axis.set_yticks(list(places), [f"{names[n]}\n{gap_text(found[n])}" for n in NAMES])
    axis.set_ylim(min(places) - 0.5, max(places) + 0.5)
    axis.set_xlim(left=0)
    axis.xaxis.set_major_formatter(FuncFormatter(share))
    axis.grid(axis="x", color=GRID, lw=0.8)


def gap_text(line: dict[str, Any]) -> str:
    """The number of jumps, and the difference with its range."""
    if line["difference"] is None or line["difference_range"] is None:
        return f"{line['jumps']:,} jumps"
    low, high = (f"{100 * end:+.1f}" for end in line["difference_range"])
    return (
        f"{line['jumps']:,} jumps\ndifference {100 * line['difference']:+.1f} points\n"
        f"({low} to {high})"
    )


def by_year(rows: Sequence[dict[str, Any]], path: Path, commit: str, few: int) -> None:
    """Crash rates of each year as two lines."""
    figure, axis = start(
        "Crash rate by year of the jump",
        f"A description only. White dots: fewer than {few} crashes after jumps, too few to judge.",
    )
    years = [row["name"] for row in rows]
    for key, color, label in (
        ("rate", JUMPS, "after jumps"),
        ("match_rate", MATCHES, "similar stocks without a jump"),
    ):
        axis.plot(years, [row[key] for row in rows], color=color, lw=2, marker="o", label=label)
        axis.plot(
            [row["name"] for row in rows if row["bad"] < few],
            [row[key] for row in rows if row["bad"] < few],
            ls="",
            marker="o",
            color="white",
            markeredgecolor=color,
            zorder=4,
        )
    axis.set_ylim(bottom=0)
    axis.set_xticks(years, [f"{row['name']}\n{row['jumps']:,}" for row in rows])
    axis.set_xlabel("year, and number of jumps compared", fontsize=9, color=SOFT)
    axis.yaxis.set_major_formatter(FuncFormatter(share))
    axis.grid(axis="y", color=GRID, lw=0.8)
    finish(figure, axis, path, commit)


def spread(
    axis: Axes, values: Sequence[float], weights: Sequence[float], color: str, label: str
) -> None:
    """Shares per 10 points, as an outline. The last bar holds everything above it."""
    edges = [round(-1 + 0.1 * n, 1) for n in range(26)]
    clipped = [min(value, edges[-1] - 0.05) for value in values]
    total = sum(weights)
    shares = [weight / total for weight in weights]
    axis.hist(clipped, bins=edges, weights=shares, histtype="step", color=color, lw=2, label=label)


def write_charts(
    study: Study, results: dict[str, Any], folder: Path, commit: str, few: int
) -> list[str]:
    """Draw the five charts, and return the file names."""
    folder.mkdir(parents=True, exist_ok=True)
    figure, axis = start(
        "Crashes after jumps and in similar stocks",
        "Share with a close 40% or more below entry within 60 days. Lines: 95% ranges. Jumps and "
        "matches\nshare the same waves, so lines may overlap although the difference is clear.",
    )
    dots(axis, results["main"], (2, 1, 0), NAMES)
    finish(figure, axis, folder / "1_crash_jumps_and_matches.png", commit)

    by_year(results["breakdowns"]["crash_by_year"], folder / "2_crash_by_year.png", commit, few)

    figure, axis = start(
        "Stocks with 3 or more blocked days in a row",
        "Main group: from July 2014, Rs 10 and more on the jump day. Lines: 95% ranges.\n"
        "A blocked holder is not always at a loss.",
    )
    dots(axis, results["trapped"], (2, 1, 0), {**NAMES, "train": "train, from July 2014"})
    finish(figure, axis, folder / "3_trapped.png", commit)

    figure, axis = start(
        "What waiting to sell cost",
        "Exit gap: first price at which a sale was possible, against the price of the decision. "
        "Main group.",
    )
    gaps = [
        item.exit.gap
        for item in study.jumps.outcomes
        if left_out_reason(item, True, "main") is None
        and item.result_group == "main"
        and item.exit is not None
        and item.exit.gap is not None
    ]
    edges = [round(-0.6 + 0.02 * n, 2) for n in range(46)]
    inside = [min(max(gap, edges[0]), edges[-1] - 0.001) for gap in gaps]
    axis.hist(inside, bins=edges, color=JUMPS, rwidth=0.9)
    axis.set_ylabel(f"jumps, {len(gaps):,} in all", fontsize=9, color=SOFT)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    axis.xaxis.set_major_formatter(FuncFormatter(share))
    axis.grid(axis="y", color=GRID, lw=0.8)
    finish(figure, axis, folder / "4_exit_gaps.png", commit, legend=False)

    figure, axis = start(
        "The price 60 trading days after entry",
        "Share of jumps and of similar stocks per 10 points. The last step holds all above 140%.",
    )
    own, others, weights = [], [], []
    for item, move, group in zip(
        study.jumps.outcomes, study.jumps.moves, study.groups, strict=True
    ):
        usable = [
            p for p in group if left_out_reason(study.matches.outcomes[p], True, "main") is None
        ]
        if left_out_reason(item, True, "main") is not None or move is None or not usable:
            continue
        own.append(move.at_end)
        for p in usable:
            match_move = study.matches.moves[p]
            if match_move is not None:
                others.append(match_move.at_end)
                weights.append(1 / len(usable))
    if own:
        spread(axis, own, [1.0] * len(own), JUMPS, "after jumps")
        spread(axis, others, weights, MATCHES, "similar stocks without a jump")
    axis.axvline(0, color=SOFT, lw=1)
    axis.xaxis.set_major_formatter(FuncFormatter(share))
    axis.yaxis.set_major_formatter(FuncFormatter(share))
    axis.grid(axis="y", color=GRID, lw=0.8)
    finish(figure, axis, folder / "5_returns.png", commit)
    return sorted(file.name for file in folder.glob("[1-5]_*.png"))
