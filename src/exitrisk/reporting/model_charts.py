"""The four charts of Phase 7. Blue is the years 2015 to 2019, orange 2020 and 2021."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from matplotlib.axes import Axes
from matplotlib.ticker import FuncFormatter

from exitrisk.reporting.outcome_charts import GRID, INK, SOFT, finish, share, start

FIRST, SECOND, THIRD = "#257de0", "#f47230", "#00b894"
NAMES = {
    "R0": "luck",
    "R1": "share price (R1)",
    "R3": "points card (R3)",
    "M1": "logistic regression (M1)",
    "M2": "LightGBM (M2)",
}
FILES = ("1_found.png", "2_against_price.png", "3_percentages.png", "4_more_years.png")


def _dot(axis: Axes, value: float, ends: Sequence[float] | None, place: float, color: str,
         label: str | None, text: str) -> None:  # fmt: skip
    if ends is not None:
        axis.plot(ends, [place, place], color=color, lw=2, solid_capstyle="round")
    axis.scatter([value], [place], s=60, color=color, label=label, zorder=3)
    axis.annotate(
        text, (value, place), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=9,
        color=INK,
    )  # fmt: skip


def _rows(axis: Axes, names: Sequence[str]) -> None:
    axis.set_yticks(range(len(names)), list(names))
    axis.set_ylim(-0.6, len(names) - 0.4)
    axis.grid(axis="x", color=GRID, lw=0.8)


def found_chart(f: Mapping[str, Any], path: Path, commit: str) -> None:
    """Crashes found among the riskiest 20%, for every rule and model."""
    figure, axis = start(
        "Crashes found among the riskiest 20% of jumps",
        "The dashed line is luck. Lines: 95% ranges from whole quarters.",
        height=5.2,
    )
    order = list(reversed(NAMES))
    parts = [(0.17, f["train"]["lines"], FIRST, "2015 to 2019, walking forward")]
    if f["tune"] is not None:
        parts.append((-0.2, f["tune"]["all"]["lines"], SECOND, "2020 and 2021, the one look"))
    for side, lines, color, label in parts:
        for place, name in enumerate(order):
            line = lines[name]
            _dot(axis, line["main"], line["range"], place + side, color,
                 label if place == 0 else None, f"{line['main']:.1%}")  # fmt: skip
    _rows(axis, [NAMES[name] for name in order])
    axis.axvline(0.2, color=SOFT, lw=1, ls="--")
    axis.set_xlim(left=0)
    axis.xaxis.set_major_formatter(FuncFormatter(share))
    finish(figure, axis, path, commit)


def gain_chart(f: Mapping[str, Any], path: Path, commit: str) -> None:
    """The difference to the share price, with both kinds of range."""
    figure, axis = start(
        "Better than the share price?",
        "Crashes found in the riskiest 20%, minus those of the share price, in points, 2015 to "
        "2019.\nA model adds value only if both ranges lie to the right of zero.",
    )
    order = ["M2", "M1", "R3"]
    for side, key, color, label in (
        (0.15, "gain_range", FIRST, "range from whole quarters"),
        (-0.2, "gain_both", SECOND, "range from quarters and stocks"),
    ):
        for place, name in enumerate(order):
            line = f["train"]["lines"][name]
            _dot(axis, line["gain"], line[key], place + side, color,
                 label if place == 0 else None, f"{100 * line['gain']:+.1f}")  # fmt: skip
    _rows(axis, [NAMES[name] for name in order])
    axis.axvline(0, color=SOFT, lw=1)
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{100 * value:+.0f}"))
    finish(figure, axis, path, commit)


def percent_chart(f: Mapping[str, Any], path: Path, commit: str) -> None:
    """What the chosen model said against what happened."""
    chosen = f["train"]["chosen"]
    figure, axis = start(
        "Are the percentages right?",
        f"{NAMES[chosen]}: five groups of equal size, from the safest to the riskiest.\n"
        "On the dashed line, estimate and crash rate are the same.",
        height=5.2,
    )
    parts = [(f["train"]["lines"][chosen], FIRST, "2015 to 2019, walking forward")]
    if f["tune"] is not None:
        parts.append((f["tune"]["all"]["lines"][chosen], SECOND, "2020 and 2021, the one look"))
    top = 0.0
    for line, color, label in parts:
        groups = line["calibration"]["groups"]
        expected, found = ([one[key] for one in groups] for key in ("expected", "found"))
        top = max(top, *expected, *found)
        axis.plot(expected, found, color=color, lw=2, marker="o", ms=8, label=label)
    axis.plot([0, top * 1.1], [0, top * 1.1], color=SOFT, lw=1, ls="--")
    axis.set_xlim(0, top * 1.1)
    axis.set_ylim(0, top * 1.1)
    axis.set_xlabel("average estimate", fontsize=9, color=SOFT)
    axis.set_ylabel("share that crashed", fontsize=9, color=SOFT)
    for side in (axis.xaxis, axis.yaxis):
        side.set_major_formatter(FuncFormatter(share))
    axis.grid(color=GRID, lw=0.8)
    finish(figure, axis, path, commit)


def years_chart(f: Mapping[str, Any], path: Path, commit: str) -> None:
    """The main score against the number of learning years."""
    lines = [line for line in f["train"]["D"]["lines"] if line["years"] is not None]
    years = [line["years"] for line in lines]
    figure, axis = start(
        "More years to learn from",
        "Crashes found in the riskiest 20%, test years 2017 to 2019 only. The dashed line is "
        f"luck.\nOnly {lines[0]['scores']['R1']['bad']} crashes, so small steps mean nothing.",
    )
    for name, color in (("R1", FIRST), ("M1", SECOND), ("M2", THIRD)):
        values = [line["scores"][name]["main"] for line in lines]
        axis.plot(years, values, color=color, lw=2, marker="o", ms=8, label=NAMES[name])
    axis.axhline(0.2, color=SOFT, lw=1, ls="--")
    axis.set_ylim(bottom=0)
    axis.set_xticks(years)
    axis.set_xlabel("years before the test year that it learned from", fontsize=9, color=SOFT)
    axis.yaxis.set_major_formatter(FuncFormatter(share))
    axis.grid(axis="y", color=GRID, lw=0.8)
    finish(figure, axis, path, commit)


def draw_charts(f: Mapping[str, Any], folder: Path, commit: str) -> None:
    """Draw all four."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, draw in zip(FILES, (found_chart, gain_chart, percent_chart, years_chart),
                          strict=True):  # fmt: skip
        draw(f, folder / name, commit)
