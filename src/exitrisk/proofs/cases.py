"""Draw a few jumps with everything that followed, so that a person can compare them with the rules.

These charts look at days after the jump. They show train and tune jumps only.
"""

import random
from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
import polars as pl

from exitrisk.config import Definitions
from exitrisk.evaluate.comparison import result_of
from exitrisk.outcomes.build import OpenData, Study
from exitrisk.outcomes.jump import JumpOutcome

mpl.use("Agg")
import matplotlib.pyplot as plt

KINDS = ("crashed only", "trapped only", "crashed and trapped", "neither")
INK, SOFT, GRID = "#191919", "#666666", "#e7e7e7"
BLUE, ORANGE, RED, GREEN = "#257de0", "#f47230", "#dc3c3d", "#008a17"
DPI = 110
LOCK_SIZE, EVENT_SIZE, RING_SIZE = 30, 110, 190


@dataclass(frozen=True)
class Case:
    """One jump picked for a look, by its place in the list."""

    kind: str
    place: int


def kind_of(item: JumpOutcome) -> str | None:
    """Name the ending of a jump in the main trapped results. None for every other jump."""
    trapped = result_of(item, True, "main", "trapped")
    if trapped is None:
        return None
    if item.crashed:
        return KINDS[2] if trapped else KINDS[0]
    return KINDS[1] if trapped else KINDS[3]


def pick_cases(study: Study, each: int, seed: int) -> list[Case]:
    """Draw the same number of jumps for each kind of ending, or all if there are fewer."""
    source = random.Random(seed)
    places: dict[str, list[int]] = {kind: [] for kind in KINDS}
    for place, item in enumerate(study.jumps.outcomes):
        kind = kind_of(item)
        if kind is not None:
            places[kind].append(place)
    return [
        Case(kind, place)
        for kind in KINDS
        for place in sorted(source.sample(places[kind], min(each, len(places[kind]))))
    ]


def case_rows(study: Study, data: OpenData, place: int, rules: Definitions) -> pl.DataFrame:
    """All trading days from t-30 to the end of the window, with the entry price as 100.

    Days after the last trade are added as days without a trade.
    """
    row = study.jumps.days.row(place, named=True)
    item = study.jumps.outcomes[place]
    path = data.market.paths[row["stock_id"]]
    assert item.entry_day is not None and item.window_end is not None
    first = row["day"] - rules.jump.return_days
    wanted = data.calendar.filter(pl.col("day").is_between(first, item.window_end))
    own = data.table.filter(pl.col("stock_id") == row["stock_id"]).select(
        *("day", "prev_close", "high", "low", "close", "volume", "traded"),
        *("upper_locked", "lower_locked", "limit_level"),
    )
    entry = path.price(item.entry_day)
    return (
        wanted.sort("day")
        .join(own, on="day", how="left", maintain_order="left")
        .with_columns(
            pl.col("traded", "upper_locked", "lower_locked").fill_null(False),
            after_jump=pl.col("day") - row["day"],
        )
        .with_columns(
            price=pl.Series([path.price(day) / entry * 100 for day in wanted["day"].sort()])
        )
    )


def draw_case(
    rows: pl.DataFrame, title: str, item: JumpOutcome, rules: Definitions, footer: str, path: Path
) -> None:
    """Draw the price, the lines that matter, and the days on which nobody could buy or sell."""
    jump, outcome = item.jump_day, rules.outcome
    figure, axis = plt.subplots(figsize=(9, 5), layout="constrained")
    days = rows["after_jump"].to_list()
    axis.plot(days, rows["price"].to_list(), color=BLUE, lw=2, label="adjusted close, entry = 100")
    for fall, name in ((outcome.crash_fall, "crash line"), (outcome.decision_fall, "sell line")):
        level = 100 * (1 - fall)
        axis.axhline(level, color=SOFT, lw=1.2, ls=(0, (6, 4)))
        axis.annotate(f"{name} {level:.0f}", (days[0], level), color=SOFT, fontsize=8, va="bottom")
    axis.axvline(0, color=SOFT, lw=1)
    axis.annotate(
        *("jump day", (0.5, 0.02)), xycoords=("data", "axes fraction"), fontsize=8, color=SOFT
    )
    marks = [
        (rows["upper_locked"], "^", GREEN, "locked at the upper limit"),
        (rows["lower_locked"], "v", RED, "locked at the lower limit"),
        (~rows["traded"], "x", ORANGE, "no trade"),
    ]
    for chosen, shape, color, label in marks:
        some = rows.filter(chosen)
        if some.height:
            axis.scatter(
                *(some["after_jump"], some["price"]),
                marker=shape,
                color=color,
                label=label,
                s=LOCK_SIZE,
                # On top of the marks below, which are open, so a locked day is never hidden.
                zorder=6,
            )
    gap = item.exit
    # The decision and the sale are often one day apart, so the legend names them, not a text.
    decided, sold = (gap.decision_day, gap.exit_day) if gap is not None else (None, None)
    for name, shape, day in (("decides to sell", "s", decided), ("can sell", "D", sold)):
        if day is not None:
            price = rows.filter(pl.col("day") == day)["price"][0]
            axis.scatter(
                [day - jump],
                [price],
                marker=shape,
                s=EVENT_SIZE,
                facecolor="none",
                edgecolor=INK,
                linewidth=1.4,
                label=f"{name}, day {day - jump}",
                zorder=5,
            )
    for name, day in (("entry", item.entry_day), ("crash", item.crash_day)):
        if day is not None:
            price = rows.filter(pl.col("day") == day)["price"][0]
            axis.scatter(
                *([day - jump], [price]),
                s=RING_SIZE,
                facecolor="none",
                edgecolor=INK,
                linewidth=1.8,
                zorder=4,
            )
            axis.annotate(
                *(name, (day - jump, price)),
                xytext=(4, 12 if name == "entry" else -14),
                textcoords="offset points",
                fontsize=8,
                color=INK,
            )
    axis.set_title(title, fontsize=11, color=INK)
    axis.set_xlabel(f"trading days after the jump day. {footer}", fontsize=8, color=SOFT)
    axis.grid(color=GRID, lw=0.8)
    axis.spines[["top", "right"]].set_visible(False)
    axis.legend(fontsize=8, loc="best", frameon=False)
    figure.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(figure)


def describe_case(study: Study, data: OpenData, case: Case) -> dict[str, object]:
    """One line for the owner: what the rules say about this jump."""
    row, item = study.jumps.days.row(case.place, named=True), study.jumps.outcomes[case.place]
    dates, gap = data.market.dates, item.exit
    assert item.entry_day is not None and item.window_end is not None and gap is not None

    def when(day: int | None) -> object:
        return None if day is None else dates[day]

    return {
        "kind": case.kind,
        "symbol": row["symbol"],
        "jump_date": row["date"],
        "entry_date": dates[item.entry_day],
        "window_end": dates[item.window_end],
        "crashed": item.crashed,
        "crash_date": when(item.crash_day),
        "trapped": item.trapped,
        "decides_to_sell": when(gap.decision_day),
        "can_sell": when(gap.exit_day),
        "exit_gap": None if gap.gap is None else round(gap.gap, 4),
        "my_result": None,
        "my_notes": None,
    }


def write_cases(
    study: Study, data: OpenData, cases: list[Case], folder: Path, rules: Definitions, commit: str
) -> list[dict[str, object]]:
    """Draw every case, and return the lines for the owner's file."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for case in cases:
        line = describe_case(study, data, case)
        symbol = str(line["symbol"]).replace("&", "and")
        line = {"chart": f"{line['jump_date']}_{symbol}.png", **line}
        title = f"{line['symbol']}, jump on {line['jump_date']}: {case.kind}"
        rows = case_rows(study, data, case.place, rules)
        item = study.jumps.outcomes[case.place]
        draw_case(rows, title, item, rules, f"Code {commit[:7]}", folder / str(line["chart"]))
        lines.append({**line, "code_commit": commit[:7]})
    return lines
