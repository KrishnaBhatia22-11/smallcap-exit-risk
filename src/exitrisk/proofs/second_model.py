"""Work out the models of Phase 7 again, with other steps.

This file must not import anything from the project, and neither scikit-learn nor LightGBM. It was
written from docs/model_plan_phase7.md. The logistic regression is solved with Newton steps, trees
are added up by hand, and ranges are worked out draw by draw. It gets plain rows, one dictionary per
jump, with `stock`, `day`, `date`, `bad` and the facts.
"""

import math
import random
from typing import Any

import numpy as np

Row = dict[str, Any]
Array = np.ndarray[Any, np.dtype[np.float64]]
WINDOW = 65
LEAST_BAD = 10
FALLBACK = 3
ALPHAS = [3000.0, 1000.0, 300.0, 100.0, 30.0, 10.0, 3.0, 1.0]
NOT_CUT = ("upper_locked_days", "lower_locked_days", "trade_to_trade")


def changed(name: str, value: Any) -> float:  # noqa: ANN401
    """The fact on its new scale. A missing one stays missing."""
    if value is None:
        return math.nan
    x = float(value)
    if name in ("swing_before", "swing_during"):
        return math.log(max(x, 1e-4))
    if name == "turnover_multiple":
        return math.log(max(x, 1e-2))
    if name == "turnover_vs_market":
        return math.log(max(x, 1e-3))
    if name == "raw_price":
        return math.log(x)
    if name == "price_vs_past_high":
        return math.log(1 + max(x, -0.99))
    if name in ("own_return", "upper_locked_days", "lower_locked_days"):
        return math.log(1 + x)
    return x


def columns(rows: list[Row], names: list[str]) -> Array:
    """All facts on their new scale."""
    return np.array([[changed(name, row[name]) for name in names] for row in rows])


def prepared(known: Array, rows: Array, names: list[str]) -> Array:
    """Fill, cut and scale with the numbers of the learning rows."""
    found = np.empty_like(rows)
    for place, name in enumerate(names):
        teach, use = known[:, place].copy(), rows[:, place].copy()
        middle = np.nanmedian(teach)
        teach[np.isnan(teach)], use[np.isnan(use)] = middle, middle
        if name not in NOT_CUT:
            low, high = np.percentile(teach, [1, 99])
            teach, use = np.clip(teach, low, high), np.clip(use, low, high)
        size = np.std(teach)
        found[:, place] = (use - np.mean(teach)) / size if size > 1e-12 else 0.0
    return found


def newton(table: Array, bad: Array, alpha: float) -> Array:
    """Constant and weights with the lowest log loss plus alpha / 2 times the squared weights."""
    x = np.column_stack([np.ones(len(table)), table])
    penalty = np.diag([0.0] + [alpha] * table.shape[1])
    weights = np.zeros(x.shape[1])
    weights[0] = math.log(bad.mean() / (1 - bad.mean()))
    for _ in range(200):
        p = 1 / (1 + np.exp(-(x @ weights)))
        slope = x.T @ (p - bad) + penalty @ weights
        bend = (x * (p * (1 - p))[:, None]).T @ x + penalty
        step = np.linalg.solve(bend, slope)
        weights = weights - step
        if np.abs(step).max() < 1e-13:
            break
    return np.asarray(weights, dtype=np.float64)


def estimate(weights: Array, table: Array) -> Array:
    """The estimated chances."""
    return np.asarray(1 / (1 + np.exp(-(weights[0] + table @ weights[1:]))), dtype=np.float64)


def loss(p: Array, bad: Array) -> float:
    """The sum of the log losses."""
    return float(-(bad * np.log(p) + (1 - bad) * np.log(1 - p)).sum())


class Logistic:
    """The whole nested walk of one logistic regression."""

    def __init__(self, rows: list[Row], names: list[str], first_days: dict[int, int]) -> None:
        self.rows = sorted(rows, key=lambda row: (row["day"], row["stock"]))
        self.names, self.first_days = names, first_days
        self.raw = columns(self.rows, names)
        self.bad = np.array([1.0 if row["bad"] else 0.0 for row in self.rows])
        self.year = np.array([row["date"].year for row in self.rows])
        self.day = np.array([row["day"] for row in self.rows])

    def teachers(self, year: int | None) -> Any:  # noqa: ANN401
        """Which rows may teach before this year."""
        if year is None:
            return np.ones(len(self.rows), dtype=bool)
        return (self.year < year) & (self.first_days[year] - self.day > WINDOW)

    def trained(self, year: int | None, alpha: float) -> Array:
        """The weights learned before this year."""
        who = self.teachers(year)
        return newton(prepared(self.raw[who], self.raw[who], self.names), self.bad[who], alpha)

    def alpha(self, year: int | None) -> float:
        """The penalty chosen inside the learning years."""
        teach = self.teachers(year)
        total = dict.fromkeys(ALPHAS, 0.0)
        counted = False
        for inner in self.first_days:
            if year is not None and inner >= year:
                continue
            before, inside = self.teachers(inner), (self.year == inner) & teach
            if self.bad[before].sum() < LEAST_BAD or self.bad[inside].sum() < LEAST_BAD:
                continue
            counted = True
            table = prepared(self.raw[before], self.raw[inside], self.names)
            for alpha in ALPHAS:
                total[alpha] += loss(estimate(self.trained(inner, alpha), table), self.bad[inside])
        if not counted:
            return ALPHAS[FALLBACK]
        lowest = min(total.values())
        return next(a for a in ALPHAS if total[a] <= lowest * (1 + 1e-9))

    def walk(self, test_years: list[int]) -> list[Row]:
        """Estimate, group and penalty of every jump of the test years."""
        found = []
        for year in test_years:
            inside = self.year == year
            if not inside.any() or not self.teachers(year).any():
                continue
            alpha = self.alpha(year)
            found += self.applied(year, alpha, [r for r, yes in zip(self.rows, inside) if yes])  # noqa: B905
        return found

    def latest(self, year: int, years: int | None, alpha: float) -> list[Row]:
        """Score one year with what the latest years before it teach."""
        who = self.teachers(year) & (self.year >= (0 if years is None else year - years))
        weights = newton(prepared(self.raw[who], self.raw[who], self.names), self.bad[who], alpha)
        rows = [row for row in self.rows if row["date"].year == year]
        table = prepared(self.raw[who], columns(rows, self.names), self.names)
        return [
            {**row, "level": p, "taught": int(who.sum())}
            for row, p in zip(rows, estimate(weights, table).tolist(), strict=True)
        ]

    def applied(self, year: int | None, alpha: float, rows: list[Row]) -> list[Row]:
        """Score any rows with what was learned before a year, or on everything."""
        who, weights = self.teachers(year), self.trained(year, alpha)
        own = estimate(weights, prepared(self.raw[who], self.raw[who], self.names))
        low, high = np.percentile(own, [40, 80])
        table = prepared(self.raw[who], columns(rows, self.names), self.names)
        return [
            {
                **row,
                "level": p,
                "alpha": alpha,
                "group": "high" if p >= high else "low" if p < low else "medium",
            }
            for row, p in zip(rows, estimate(weights, table).tolist(), strict=True)
        ]


def grown(dump: dict[str, Any], table: Array) -> Array:
    """Add up the leaves of a LightGBM model by hand, from its own description."""

    def leaf(node: dict[str, Any], row: Array) -> float:
        while "leaf_value" not in node:
            if node["decision_type"] != "<=":
                raise ValueError(f"unknown question {node['decision_type']}")
            side = (
                "left_child" if row[node["split_feature"]] <= node["threshold"] else "right_child"
            )
            node = node[side]
        return float(node["leaf_value"])

    sums = [
        math.fsum(leaf(tree["tree_structure"], row) for tree in dump["tree_info"]) for row in table
    ]
    return np.array([1 / (1 + math.exp(-total)) for total in sums])


# --- Scores. `level` is the order of risk, `p` the percentage, `times` how often a row counts ---


def top_fifth(level: Array, bad: Array, times: Array) -> tuple[float, float]:
    """Bad endings among the riskiest fifth of one year, and all of them."""
    left, found = float(times.sum()) / 5, 0.0
    order = np.argsort(-level, kind="stable")
    level, bad, times = level[order], bad[order], times[order]
    edges = np.flatnonzero(np.diff(level)) + 1
    starts = np.concatenate([[0], edges]).astype(int)
    jumps, worse = np.add.reduceat(times, starts), np.add.reduceat(times * bad, starts)
    full = int(np.searchsorted(np.cumsum(jumps), left + 1e-9, side="right"))
    found = float(worse[:full].sum())
    left -= float(jumps[:full].sum())
    if full < len(jumps) and jumps[full] > 0:
        found += float(worse[full]) * left / float(jumps[full])
    return found, float(worse.sum())


def order_pairs(level: Array, bad: Array, times: Array) -> tuple[float, float]:
    """Pairs in the right order, and all pairs. Ties count half."""
    _, place = np.unique(level, return_inverse=True)
    good = np.bincount(place, weights=times * (1 - bad))
    worse = np.bincount(place, weights=times * bad)
    below = np.concatenate([[0.0], np.cumsum(good)[:-1]])
    return float(worse @ below + worse @ good / 2), float(worse.sum() * good.sum())


def scored(
    rows: list[Row], how: str, times: Array | None = None, strata: list[Any] | None = None
) -> float:
    """The main score (`top`) or the AUC (`pairs`), from year to year or stratum to stratum."""
    names = strata if strata is not None else [row["date"].year for row in rows]
    level = np.array([float(row["level"]) for row in rows])
    bad = np.array([1.0 if row["bad"] else 0.0 for row in rows])
    weight = np.ones(len(rows)) if times is None else times
    return _add(_cut(names, level, bad), how, weight)


def _cut(names: list[Any], level: Array, bad: Array) -> list[tuple[Any, Array, Array]]:
    parts = []
    for name in {name for name in names if name is not None}:
        inside = np.array([place for place, other in enumerate(names) if other == name])
        parts.append((inside, level[inside], bad[inside]))
    return parts


def _add(parts: list[tuple[Any, Array, Array]], how: str, times: Array) -> float:
    one = top_fifth if how == "top" else order_pairs
    above = below = 0.0
    for inside, level, bad in parts:
        weight = times[inside]
        if weight.sum() > 0:
            a, b = one(level, bad, weight)
            above, below = above + a, below + b
    return above / below if below else math.nan


def precision(rows: list[Row]) -> float:
    """Average precision, from every crashed jump."""
    total = count = 0.0
    for year in {row["date"].year for row in rows}:
        same = [row for row in rows if row["date"].year == year]
        for one in (row for row in same if row["bad"]):
            above = [row["bad"] for row in same if row["level"] >= one["level"]]
            total, count = total + sum(above) / len(above), count + 1
    return total / count


def squared(rows: list[Row]) -> float:
    """The Brier score from `p`."""
    return math.fsum((row["p"] - (1 if row["bad"] else 0)) ** 2 for row in rows) / len(rows)


def tilt(rows: list[Row]) -> float:
    """The calibration slope, by Newton steps without a penalty."""
    p = np.clip(np.array([row["p"] for row in rows]), 1e-6, 1 - 1e-6)
    bad = np.array([1.0 if row["bad"] else 0.0 for row in rows])
    return float(newton(np.log(p / (1 - p)).reshape(-1, 1), bad, 0.0)[1])


# --- Ranges ---


def drawn_times(rows: list[Row], draws: int, seed: int, two_ways: bool) -> list[Array]:
    """How often each row counts in each draw. The same draws as the plan: quarters, then stocks."""
    names = [f"{r['date'].year}-Q{(r['date'].month - 1) // 3 + 1}" for r in rows]
    stocks = [row["stock"] for row in rows]
    first, second = sorted(set(names)), sorted(set(stocks))
    where, which = (
        [first.index(n) for n in names],
        dict(zip(second, range(len(second)), strict=True)),
    )
    stock_place = np.array([which[stock] for stock in stocks])
    source, found = random.Random(seed), []
    for _ in range(draws):
        times = np.zeros(len(first))
        for name in source.choices(range(len(first)), k=len(first)):
            times[name] += 1
        weight = times[where]
        if two_ways:
            twice = np.zeros(len(second))
            np.add.at(twice, source.choices(range(len(second)), k=len(second)), 1)
            weight = weight * twice[stock_place]
        found.append(weight)
    return found


def over(rows: list[Row], how: str, times: list[Array], strata: list[Any] | None = None) -> Array:
    """The score in every draw."""
    names = strata if strata is not None else [row["date"].year for row in rows]
    level = np.array([float(row["level"]) for row in rows])
    bad = np.array([1.0 if row["bad"] else 0.0 for row in rows])
    parts = _cut(names, level, bad)
    return np.array([_add(parts, how, weight) for weight in times])


def ends(values: Array) -> list[float] | None:
    """The 95% range."""
    known = values[~np.isnan(values)]
    return [float(x) for x in np.percentile(known, [2.5, 97.5])] if len(known) else None
