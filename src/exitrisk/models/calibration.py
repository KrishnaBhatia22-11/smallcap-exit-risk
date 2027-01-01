"""Are the percentages right? The four conditions of the plan are written in `allowed`."""

import math
from collections.abc import Mapping, Sequence
from itertools import pairwise
from statistics import fmean
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression

from exitrisk.ingest.download import ModelSettings

Pair = tuple[float, bool]  # The estimate, and whether the jump ended badly.
FAR = 1e-6
ALIKE = 1e-12


def brier(pairs: Sequence[Pair]) -> float:
    """The average squared distance between estimate and ending. Lower is better."""
    return fmean((chance - bad) ** 2 for chance, bad in pairs)


def found_against_expected(pairs: Sequence[Pair]) -> float | None:
    """Bad endings found, divided by the sum of the estimates."""
    expected = math.fsum(chance for chance, _ in pairs)
    return sum(bad for _, bad in pairs) / expected if expected else None


def slope(pairs: Sequence[Pair]) -> float | None:
    """The weight of ln(p / (1 - p)) in a logistic regression of the endings. 1 is right."""
    bounded = [min(max(chance, FAR), 1 - FAR) for chance, _ in pairs]
    scores = [math.log(chance / (1 - chance)) for chance in bounded]
    bad = [ending for _, ending in pairs]
    if all(bad) or not any(bad) or max(scores) - min(scores) < ALIKE:
        return None
    model = LogisticRegression(alpha=0, solver="newton-cholesky", tol=1e-10, max_iter=1000)
    model.fit(np.array(scores).reshape(-1, 1), np.array(bad))
    return float(model.coef_[0][0])


def equal_groups(pairs: Sequence[Pair], groups: int) -> list[dict[str, Any]]:
    """Average estimate and crash rate from the safest to the riskiest group of equal size."""
    rows = sorted(pairs, key=lambda pair: pair[0])
    edges = [place * len(rows) // groups for place in range(groups + 1)]
    found = []
    for start, stop in pairwise(edges):
        part = rows[start:stop]
        if part:
            found.append(
                {
                    "jumps": len(part),
                    "bad": sum(bad for _, bad in part),
                    "expected": fmean(chance for chance, _ in part),
                    "found": fmean(bad for _, bad in part),
                }
            )
    return found


def calibration(by_year: Mapping[int, Sequence[Pair]], settings: ModelSettings) -> dict[str, Any]:
    """Everything that the four conditions need."""
    every = [pair for pairs in by_year.values() for pair in pairs]
    return {
        "brier": brier(every),
        "ratio": found_against_expected(every),
        "ratio_by_year": {
            str(year): found_against_expected(pairs) for year, pairs in sorted(by_year.items())
        },
        "slope": slope(every),
        "groups": equal_groups(every, settings.calibration_groups),
    }


def conditions(found: Mapping[str, Any], settings: ModelSettings) -> dict[str, bool]:
    """Which of the four conditions hold."""

    def inside(value: float | None, limits: tuple[float, float]) -> bool:
        return value is not None and limits[0] <= value <= limits[1]

    gaps = [abs(line["found"] - line["expected"]) for line in found["groups"]]
    return {
        "all years together": inside(found["ratio"], settings.ratio_all),
        "each year": all(
            inside(ratio, settings.ratio_year) for ratio in found["ratio_by_year"].values()
        ),
        "slope": inside(found["slope"], settings.slope),
        "five groups": all(gap <= settings.largest_gap for gap in gaps),
    }


def allowed(found: Mapping[str, Any], settings: ModelSettings) -> bool:
    """True if a percentage may be shown."""
    return all(conditions(found, settings).values())
