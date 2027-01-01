"""Judge a rule by walking forward in time: learn on earlier years, test on the next one."""

import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from exitrisk.evaluate.ranking import (
    Years,
    add_up,
    auc,
    average_precision,
    by_level,
    main_score,
)
from exitrisk.evaluate.resample import Interval, Resampling, cut
from exitrisk.models.rule import (
    EVERYBODY,
    GROUPS,
    Jump,
    Learned,
    RuleNumbers,
    learn,
    learning_jumps,
)

SMALLEST = 1e-9


@dataclass(frozen=True)
class Scored:
    """One jump of a test year with what the rule said about it."""

    jump: Jump
    level: float
    group: str


@dataclass(frozen=True)
class Walk:
    """The test years, and the first trading day of each."""

    first_days: Mapping[int, int]
    numbers: RuleNumbers


def score_all(rule: Learned, jumps: Sequence[Jump]) -> list[Scored]:
    """Score jumps with a learned rule."""
    levels = [rule.level(jump.facts) for jump in jumps]
    return [
        Scored(jump, level, rule.group(level)) for jump, level in zip(jumps, levels, strict=True)
    ]


def walk_forward(name: str, jumps: Sequence[Jump], walk: Walk) -> list[Scored]:
    """Score every jump of the test years with a rule that knew only earlier jumps."""
    found: list[Scored] = []
    for year, first_day in sorted(walk.first_days.items()):
        test = [jump for jump in jumps if jump.date.year == year]
        known = learning_jumps(jumps, year, first_day, walk.numbers)
        if test and known:
            found += score_all(learn(name, known, walk.numbers), test)
    return found


def count_years(scored: Sequence[Scored]) -> Years:
    """Jumps and bad endings by year and level."""
    return by_level((one.jump.date.year, one.level, one.jump.bad) for one in scored)


def group_rates(scored: Sequence[Scored]) -> dict[str, dict[str, Any]]:
    """How often each group of risk ended badly, with counts."""
    names = (EVERYBODY,) if all(one.group == EVERYBODY for one in scored) else GROUPS
    rates = {}
    for name in names:
        endings = [one.jump.bad for one in scored if one.group == name]
        rate = sum(endings) / len(endings) if endings else None
        rates[name] = {"jumps": len(endings), "bad": sum(endings), "rate": rate}
    return rates


def summary(scored: Sequence[Scored], share: float) -> dict[str, Any]:
    """Every measure of the plan for one rule."""
    years = count_years(scored)
    return {
        "jumps": len(scored),
        "bad": sum(one.jump.bad for one in scored),
        "main": main_score(years, share),
        "auc": auc(years),
        "average_precision": average_precision(years),
        "groups": group_rates(scored),
        "by_year": {
            str(year): {
                "jumps": sum(jumps for jumps, _ in levels.values()),
                "bad": sum(bad for _, bad in levels.values()),
                "main": main_score({year: levels}, share),
            }
            for year, levels in sorted(years.items())
        },
    }


def held_up(line: Mapping[str, Any], luck: float) -> bool:
    """Better than luck, and the high group ended badly more often than the low one."""
    low, high = (line["groups"].get(name, {}).get("rate") for name in ("low", "high"))
    better = line["main"] is not None and line["main"] > luck + SMALLEST
    return better and low is not None and high is not None and high > low


def _quarters(scored: Sequence[Scored]) -> dict[str, Years]:
    groups: dict[str, list[Scored]] = defaultdict(list)
    for one in scored:
        groups[one.jump.quarter].append(one)
    return {quarter: count_years(rows) for quarter, rows in groups.items()}


def ranges(
    rules: Mapping[str, Sequence[Scored]], against: str | None, share: float, how: Resampling
) -> dict[str, dict[str, Interval | None]]:
    """The range of each main score, and of its difference to one rule on the same draws.

    Whole quarters are drawn, and the drawn jumps of each year are put in order again.
    """
    parts = {name: _quarters(scored) for name, scored in rules.items()}
    names = sorted({quarter for part in parts.values() for quarter in part})
    if len(names) <= 1:
        return {name: {"main": None, "difference": None} for name in rules}
    source = random.Random(how.seed)
    scores: dict[str, list[float]] = defaultdict(list)
    gaps: dict[str, list[float]] = defaultdict(list)
    for _ in range(how.draws):
        drawn = source.choices(names, k=len(names))
        found = {
            name: main_score(add_up([part[q] for q in drawn if q in part]), share)
            for name, part in parts.items()
        }
        base = None if against is None else found[against]
        for name, value in found.items():
            if value is not None:
                scores[name].append(value)
                if base is not None:
                    gaps[name].append(value - base)
    return {
        name: {
            "main": cut(scores[name], how),
            "difference": None if name == against else cut(gaps[name], how),
        }
        for name in rules
    }


def shuffled(jumps: Sequence[Jump], source: random.Random) -> list[Jump]:
    """The same jumps, with the endings mixed among the jumps of the same quarter."""
    places: dict[str, list[int]] = defaultdict(list)
    for place, jump in enumerate(jumps):
        places[jump.quarter].append(place)
    endings = [jump.bad for jump in jumps]
    for quarter in sorted(places):
        mixed = [endings[place] for place in places[quarter]]
        source.shuffle(mixed)
        for place, bad in zip(places[quarter], mixed, strict=True):
            endings[place] = bad
    return [
        Jump(jump.stock, jump.day, jump.date, jump.facts, bad)
        for jump, bad in zip(jumps, endings, strict=True)
    ]


def shuffle_test(
    names: Sequence[str], jumps: Sequence[Jump], walk: Walk, share: float, tries: int, seed: int
) -> dict[str, dict[str, Any]]:
    """Learn and score everything again on shuffled endings. Luck should give `share`.

    `held_up` counts the shuffles that would pass the words of the plan for tune.
    """
    source = random.Random(seed)
    real = {name: main_score(count_years(walk_forward(name, jumps, walk)), share) for name in names}
    scores: dict[str, list[float]] = {name: [] for name in names}
    passed = dict.fromkeys(names, 0)
    for _ in range(tries):
        mixed = shuffled(jumps, source)
        for name in names:
            line = summary(walk_forward(name, mixed, walk), share)
            if line["main"] is not None:
                scores[name].append(line["main"])
                passed[name] += held_up(line, share)
    found = {}
    for name in names:
        values, own = scores[name], real[name]
        found[name] = {
            "tries": len(values),
            "average": sum(values) / len(values) if values else None,
            "as_good": None if own is None else sum(value >= own - SMALLEST for value in values),
            "held_up": passed[name],
        }
    return found
