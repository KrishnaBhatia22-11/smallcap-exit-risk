"""Work out the rules of Phase 6 again, with other steps.

This file must not import anything from the project. It was written from docs/rule_plan_phase6.md.
It gets plain rows, one dictionary per jump, with `day`, `date`, `bad` and the facts.
"""

import math
import random
from fractions import Fraction
from itertools import groupby
from typing import Any

Row = dict[str, Any]
Part = dict[str, Any]
STEPS = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8]
LADDER = sorted(step * 10**power for step in STEPS for power in range(-9, 13))
BY_RATIO = ("raw_price", "turnover_multiple", "turnover_vs_market")
GRID = {"own_return": 20, "swing_before": 200}  # Steps in one whole: 5 points, half a point.
WINDOW = 65


def percentile(values: list[float], share: float) -> float:
    """The point at place share x (n - 1), on a straight line between two places."""
    ordered = sorted(values)
    place = share * (len(ordered) - 1)
    lower, upper = ordered[math.floor(place)], ordered[math.ceil(place)]
    return lower * (1 - (place - math.floor(place))) + upper * (place - math.floor(place))


def rounded(name: str, value: float) -> float:
    """The easy number of the plan."""
    if name in BY_RATIO:
        above = next(number for number in LADDER if number >= value)
        below = max((number for number in LADDER if number <= value), default=above)
        return float(below if value * value <= below * above * (1 + 1e-12) else above)
    return math.floor(value * GRID[name] + 0.5) / GRID[name]


def cuts_of(rows: list[Row], name: str, *shares: float) -> list[float]:
    """Rounded cut points without doubles."""
    found: list[float] = []
    for share in shares:
        number = rounded(name, percentile([row[name] for row in rows], share))
        if all(not math.isclose(number, old) for old in found):
            found.append(number)
    return sorted(found)


def at_least(value: float, cut: float) -> bool:
    """X or more, where equal within one part in a billion counts as equal."""
    return value >= cut or math.isclose(value, cut, rel_tol=1e-9)


def points_of(rule: str, rows: list[Row]) -> Part:
    """Cut points of one rule from its learning rows."""
    if rule == "R0":
        return {}
    if rule == "R1":
        return {"raw_price": cuts_of(rows, "raw_price", 0.2, 0.4, 0.6, 0.8)}
    if rule == "R2":
        return {n: cuts_of(rows, n, 1 / 3, 2 / 3) for n in ("own_return", "turnover_multiple")}
    if rule == "R3":
        return {
            "raw_price": cuts_of(rows, "raw_price", 1 / 3),
            "swing_before": cuts_of(rows, "swing_before", 2 / 3),
            "turnover_vs_market": cuts_of(rows, "turnover_vs_market", 1 / 3),
            "own_return": cuts_of(rows, "own_return", 2 / 3),
        }
    return {
        "upper_locked_days": [1.0],
        "turnover_vs_market": cuts_of(rows, "turnover_vs_market", 1 / 3),
    }


def level_of(rule: str, points: Part, boxes: dict[str, Fraction], row: Row) -> Fraction:
    """The level of risk of one jump."""
    if rule == "R0":
        return Fraction(0)
    if rule == "R1":
        cuts = points["raw_price"]
        return Fraction(len(cuts) - sum(at_least(row["raw_price"], cut) for cut in cuts))
    if rule == "R2":
        return boxes[box_of(points, row)]
    low = ("raw_price", "turnover_vs_market")
    yes = [at_least(row[name], cuts[0]) != (name in low) for name, cuts in points.items()]
    return Fraction(yes.count(True))


def box_of(points: Part, row: Row) -> str:
    """The place in the grid of rise and turnover multiple."""
    rise = len([c for c in points["own_return"] if at_least(row["own_return"], c)])
    busy = len([c for c in points["turnover_multiple"] if at_least(row["turnover_multiple"], c)])
    return f"{rise}-{busy}"


def box_rates(points: Part, rows: list[Row]) -> dict[str, Fraction]:
    """The crash rate of each box, or of all jumps if the box has fewer than 20."""
    every = Fraction(sum(row["bad"] for row in rows), len(rows))
    rates = {}
    for rise in range(len(points["own_return"]) + 1):
        for busy in range(len(points["turnover_multiple"]) + 1):
            name = f"{rise}-{busy}"
            inside = [row["bad"] for row in rows if box_of(points, row) == name]
            rates[name] = Fraction(sum(inside), len(inside)) if len(inside) >= 20 else every
    return rates


def learned(rule: str, rows: list[Row]) -> Part:
    """Everything that one rule learns."""
    points = points_of(rule, rows)
    boxes = box_rates(points, rows) if rule == "R2" else {}
    part: Part = {"points": points, "boxes": boxes, "high": None, "low": None}
    if rule == "R0":
        return part
    levels = [level_of(rule, points, boxes, row) for row in rows]
    order, n = sorted(set(levels), reverse=True), len(levels)
    size = [levels.count(level) for level in order]
    # How many levels from the top belong to `high`: the first place where one more is no better.
    top = 1
    while top < len(order) and abs(Fraction(sum(size[: top + 1]), n) - Fraction(1, 5)) < abs(
        Fraction(sum(size[:top]), n) - Fraction(1, 5)
    ):
        top += 1
    bottom = 0
    while bottom < len(order) - top and abs(
        Fraction(sum(size[len(order) - bottom - 1 :]), n) - Fraction(2, 5)
    ) < abs(Fraction(sum(size[len(order) - bottom :]), n) - Fraction(2, 5)):
        bottom += 1
    part["high"] = order[top - 1]
    part["low"] = order[len(order) - bottom] if bottom else None
    return part


def apply(rule: str, part: Part, rows: list[Row]) -> list[Row]:
    """Give each row its level and group."""
    found = []
    for row in rows:
        level = level_of(rule, part["points"], part["boxes"], row)
        if part["high"] is None:
            group = "everybody"
        elif level >= part["high"]:
            group = "high"
        elif part["low"] is not None and level <= part["low"]:
            group = "low"
        else:
            group = "medium"
        found.append({**row, "level": level, "group": group})
    return found


def walk(rule: str, rows: list[Row], first_days: dict[int, int]) -> list[Row]:
    """Learn on earlier years, score the next one."""
    found = []
    for year, first_day in first_days.items():
        known = [r for r in rows if r["date"].year < year and first_day - r["day"] > WINDOW]
        test = [r for r in rows if r["date"].year == year]
        if known and test:
            found += apply(rule, learned(rule, known), test)
    return found


def found_in_year(rows: list[Row]) -> Fraction:
    """Crashes among the riskiest fifth. Each row gets its expected place in the fifth."""
    ordered = sorted(rows, key=lambda row: -row["level"])
    left, found = Fraction(len(rows), 5), Fraction(0)
    for _, same in groupby(ordered, key=lambda row: row["level"]):
        tied = list(same)
        part = min(Fraction(1), max(Fraction(0), left) / len(tied))
        found += part * sum(row["bad"] for row in tied)
        left -= len(tied)
    return found


def main_score(rows: list[Row]) -> float | None:
    """The share of all crashes found among the riskiest fifth of each year."""
    bad = sum(row["bad"] for row in rows)
    years = sorted({row["date"].year for row in rows})
    found = sum(found_in_year([r for r in rows if r["date"].year == year]) for year in years)
    return float(Fraction(found) / bad) if bad else None


def measures(rows: list[Row]) -> Part:
    """Every measure, from pairs and from single rows."""
    right, pairs, precision, weight = Fraction(0), 0, Fraction(0), 0
    for year in sorted({row["date"].year for row in rows}):
        same = [r for r in rows if r["date"].year == year]
        bad = [r["level"] for r in same if r["bad"]]
        good = [r["level"] for r in same if not r["bad"]]
        for one in bad:
            right += sum(one > other for other in good)
            right += Fraction(sum(one == other for other in good), 2)
            above_bad = sum(one <= other for other in bad)
            above_good = sum(one <= other for other in good)
            precision += Fraction(above_bad, above_bad + above_good)
        pairs += len(bad) * len(good)
        weight += len(bad)
    names = ["everybody"] if all(r["group"] == "everybody" for r in rows) else []
    names = names or ["low", "medium", "high"]
    return {
        "jumps": len(rows),
        "bad": sum(r["bad"] for r in rows),
        "main": main_score(rows),
        "auc": float(right / pairs) if pairs else None,
        "average_precision": float(precision / weight) if weight else None,
        "groups": {
            name: {
                "jumps": len([r for r in rows if r["group"] == name]),
                "bad": len([r for r in rows if r["group"] == name and r["bad"]]),
            }
            for name in names
        },
    }


def choose(scores: dict[str, float]) -> str:
    """The simplest rule within 2 points of the best."""
    for name in ("R0", "R1", "R2", "R3"):
        if all(scores[name] + 0.02 + 1e-9 >= other for other in scores.values()):
            return name
    raise ValueError("no score")


def rough_range(rows: list[Row], draws: int, seed: int) -> tuple[float, float]:
    """The 95% range of the main score: whole quarters are copied row by row and ranked again."""
    quarters: dict[tuple[int, int], list[Row]] = {}
    for row in rows:
        quarters.setdefault((row["date"].year, (row["date"].month - 1) // 3), []).append(row)
    source, names, results = random.Random(seed), sorted(quarters), []
    for _ in range(draws):
        drawn = [row for _ in names for row in quarters[source.choice(names)]]
        value = main_score(drawn)
        if value is not None:
            results.append(value)
    return percentile(results, 0.025), percentile(results, 0.975)
