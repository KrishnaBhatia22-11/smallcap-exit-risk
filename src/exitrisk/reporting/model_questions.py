"""Questions A to F of the plan, and the shuffled endings. Train only."""

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import polars as pl

from exitrisk.evaluate.drawn import found_at_the_top, pairs_in_order
from exitrisk.evaluate.ranking import by_level, main_score
from exitrisk.features.catalog import CRASH_SET
from exitrisk.models.learners import LOGISTIC, Endings, Setting, fit
from exitrisk.models.model import (
    Fold,
    Spec,
    endings_of,
    lay_ground,
    learn_model,
    quick_scores,
)
from exitrisk.models.prepare import Numbers
from exitrisk.models.rule import GROUPS, PRICE, Jump, learn, learning_jumps
from exitrisk.models.walk_forward import Scored, score_all, summary
from exitrisk.reporting.model_study import (
    BASE,
    MODELS,
    Arena,
    Judged,
    Trained,
    Work,
    choose_model,
    minus,
    of_model,
    run_all,
    walk_models,
    walk_rule,
)

GROUPS_OF_FACTS = {
    "price": ("raw_price",),
    "past high": ("price_vs_past_high",),
    "rise": ("own_return",),
    "shape": ("largest_day_share", "fall_from_high"),
    "wildness": ("swing_before", "swing_during"),
    "trading": ("turnover_multiple", "turnover_vs_market"),
    "locked days": ("upper_locked_days",),
    "market": ("market_return", "market_jump_share"),
}
PLAIN_PRICE = "plain price"
EQUAL = 1e-9


# --- A. Inside each price group ---


def plain_price(jumps: Sequence[Jump]) -> Judged:
    """The cheaper the riskier, without groups. A check of R1, and no candidate."""
    levels = [-float(jump.facts[PRICE] or 0.0) for jump in jumps]
    return Judged(
        [Scored(jump, level, "") for jump, level in zip(jumps, levels, strict=True)], levels
    )


def rank_correlation(left: Sequence[float], right: Sequence[float]) -> float | None:
    """Spearman's rank correlation. None if one side never changes."""
    table = pl.DataFrame({"left": left, "right": right})
    value = table.select(pl.corr("left", "right", method="spearman")).item()
    return None if value is None or np.isnan(value) else float(value)


def by_year(judged: Judged, other: Judged) -> float | None:
    """The rank correlation inside each test year, averaged with the number of jumps."""
    total, count = 0.0, 0
    years = [jump.date.year for jump in judged.jumps]
    for year in sorted(set(years)):
        inside = [place for place, when in enumerate(years) if when == year]
        value = rank_correlation(
            [judged.levels[p] for p in inside], [other.levels[p] for p in inside]
        )
        if value is not None:
            total, count = total + value * len(inside), count + len(inside)
    return total / count if count else None


def price_strata(rule: Judged, only: str | None = None) -> list[tuple[int, float] | None]:
    """The test year and price group of each jump. None leaves a jump out."""
    return [
        (one.jump.date.year, one.level) if only is None or one.group == only else None
        for one in rule.scored
    ]


def question_a(judged: Mapping[str, Judged], work: Work) -> dict[str, Any]:
    """Does a model help among jumps of the same price group?"""
    rule = judged[BASE]
    price = plain_price(rule.jumps)
    arena, found = Arena(rule.jumps, work.setup.how), dict[str, Any]()
    lines = {**{name: judged[name] for name in MODELS}, PLAIN_PRICE: price}
    for name, line in lines.items():
        inside: dict[str, dict[str, Any]] = {}
        for group in (None, *GROUPS):
            strata = price_strata(rule, group)
            value, one, two = arena.score(line, pairs_in_order, strata)
            places = [place for place, name_ in enumerate(strata) if name_ is not None]
            inside[group or "all"] = {
                "jumps": len(places),
                "bad": sum(rule.scored[place].jump.bad for place in places),
                "auc": value,
                "range": arena.ends(one),
                "range_both": arena.ends(two),
            }
        found[name] = {
            "inside": inside,
            "follows_price": by_year(line, price),
            "beats_luck": all(
                ends is not None and ends[0] > 1 / 2
                for ends in (inside["all"]["range"], inside["all"]["range_both"])
            ),
        }
    top = found_at_the_top(work.share)
    main, one, two = arena.score(rule, top)
    value, price_one, price_two = arena.score(price, top)
    for name in MODELS:
        ours, left, right = arena.score(judged[name], top)
        inner, by_quarter, both = arena.score(judged[name], pairs_in_order, price_strata(rule))
        base, base_one, base_two = arena.score(price, pairs_in_order, price_strata(rule))
        found[name]["against_plain_price"] = {
            "main": None if ours is None or value is None else ours - value,
            "main_range": arena.ends(minus(left, price_one)),
            "main_both": arena.ends(minus(right, price_two)),
            "inside": None if inner is None or base is None else inner - base,
            "inside_range": arena.ends(minus(by_quarter, base_one)),
            "inside_both": arena.ends(minus(both, base_two)),
        }
    found[PLAIN_PRICE] |= {
        "main": value,
        "range": arena.ends(price_one),
        "gain": None if value is None or main is None else value - main,
        "gain_range": arena.ends(minus(price_one, one)),
        "gain_both": arena.ends(minus(price_two, two)),
    }
    return found


# --- B. Without one group of facts ---


@dataclass(frozen=True)
class Without:
    """One task: everything again without some facts."""

    group: str
    jumps: list[Jump]
    work: Work


def without_facts(task: Without) -> dict[str, list[Scored]]:
    """M1 and M2 without one group of facts."""
    names = [name for name in CRASH_SET if name not in GROUPS_OF_FACTS[task.group]]
    walked = walk_models(task.jumps, task.work, names)
    return {name: walk.scored for name, walk in walked.items()}


def question_b(jumps: list[Jump], judged: Mapping[str, Judged], work: Work) -> dict[str, Any]:
    """How much is lost without each group of facts?"""
    arena, measure = Arena(judged[BASE].jumps, work.setup.how), found_at_the_top(work.share)
    tasks = [Without(group, jumps, work) for group in GROUPS_OF_FACTS]
    answers = run_all(without_facts, tasks, work.settings.workers)
    full = {name: arena.score(judged[name], measure) for name in MODELS}
    found: dict[str, Any] = {}
    for task, answer in zip(tasks, answers, strict=True):
        found[task.group] = {}
        for name, scored in answer.items():
            value, one, _ = arena.score(of_model(scored), measure)
            loss = arena.ends(minus(one, full[name][1]))
            before = full[name][0]
            found[task.group][name] = {
                "main": value,
                "auc": summary(scored, work.share)["auc"],
                "change": None if value is None or before is None else value - before,
                "range": loss,
                "needed": loss is not None and loss[1] < 0,
            }
    return found


# --- C. Seeds and years ---


@dataclass(frozen=True)
class Seeded:
    """One task: M2 with another seed, or M1 with its rows in another order."""

    number: int
    jumps: list[Jump]
    work: Work


def with_seed(task: Seeded) -> float | None:
    """The main score of M2 with another seed."""
    walked = walk_models(task.jumps, task.work, seed=task.work.settings.seed + task.number)["M2"]
    score: float | None = summary(walked.scored, task.work.share)["main"]
    return score


def order_changes(jumps: Sequence[Jump], settings: Mapping[int, Setting], work: Work) -> float:
    """The largest change of an estimate of M1, in any test year, if its rows are mixed."""
    spec, largest = work.spec(LOGISTIC, CRASH_SET), 0.0
    ground = lay_ground(jumps, work.first_days(), spec)
    for year, setting in settings.items():
        fold = ground.folds[year]
        bad = endings_of([ground.jumps[place] for place in fold.known])

        def estimates(places: list[int], fold: Fold = fold, bad: Endings = bad,
                      setting: Setting = setting) -> Numbers:  # fmt: skip
            fitted = fit(spec.kind, setting, fold.known_table[places], bad[places], work.settings)
            return fitted.estimate(fold.test_table)

        usual = estimates(list(range(len(bad))))
        for number in range(work.settings.seeds):
            places = list(range(len(bad)))
            random.Random(number).shuffle(places)
            largest = max(largest, float(np.abs(estimates(places) - usual).max()))
    return largest


def without_year(task: Seeded) -> dict[str, Any]:
    """Main scores and choice if one year had never been there. `number` is the year."""
    year, work = task.number, task.work
    some = [jump for jump in task.jumps if jump.date.year != year]
    scores = {
        name: summary(walk.scored, work.share)
        for name, walk in walk_models(some, work, without=year).items()
    }
    scores[BASE] = summary(walk_rule(BASE, some, work, without=year).scored, work.share)
    return {
        "year": year,
        "scores": {name: line["main"] for name, line in scores.items()},
        "chosen": choose_model(scores, work.setup.settings.within),
    }


def question_c(jumps: list[Jump], trained: Trained, work: Work) -> dict[str, Any]:
    """Is the result the same with other seeds and without each year?"""
    seeds = [Seeded(number, jumps, work) for number in range(work.settings.seeds)]
    years = sorted({jump.date.year for jump in jumps})
    settings = {year: model.setting for year, model in trained.walked["M1"].models.items()}
    return {
        "seeds": run_all(with_seed, seeds, work.settings.workers),
        "order_changes": order_changes(jumps, settings, work),
        "without_year": run_all(
            without_year, [Seeded(year, jumps, work) for year in years], work.settings.workers
        ),
    }


# --- D. More training years ---


def latest(jumps: Sequence[Jump], year: int, years: int | None) -> list[Jump]:
    """Only jumps of the latest years before a test year."""
    return [jump for jump in jumps if years is None or jump.date.year >= year - years]


def question_d(jumps: list[Jump], trained: Trained, work: Work) -> dict[str, Any]:
    """Does it get better with more years to learn from?"""
    walk, lines = work.setup.walk(), []
    for years in (*work.settings.more_years, None):
        scored: dict[str, list[Scored]] = {name: [] for name in (BASE, *MODELS)}
        sizes = []
        for year in work.settings.more_years_test:
            test = [jump for jump in jumps if jump.date.year == year]
            known = learning_jumps(jumps, year, walk.first_days[year], walk.numbers)
            known = latest(known, year, years)
            sizes.append([len(known), sum(jump.bad for jump in known)])
            scored[BASE] += score_all(learn(BASE, known, walk.numbers), test)
            for name, kind in MODELS.items():
                setting = trained.walked[name].models[year].setting
                model = learn_model(work.spec(kind, CRASH_SET), setting, known)
                scored[name] += model.score(test)
        lines.append(
            {
                "years": years,
                "learned_from": sizes,
                "scores": {
                    name: {key: summary(rows, work.share)[key] for key in ("main", "auc", "bad")}
                    for name, rows in scored.items()
                },
            }
        )
    return {"lines": lines, "words": {name: trend(lines, name, work) for name in (BASE, *MODELS)}}


def trend(lines: Sequence[Mapping[str, Any]], name: str, work: Work) -> str:
    """The fixed words of the plan: the most years against the middle number of years."""
    years = work.settings.more_years
    score = {line["years"]: line["scores"][name]["main"] for line in lines}
    gain = score[max(years)] - score[sorted(years)[len(years) // 2]]
    if abs(gain) <= work.settings.improving + EQUAL:
        return "levelled off"
    return "still improving" if gain > 0 else "got worse"


# --- E. Which facts go with a higher estimate ---


def question_e(jumps: Sequence[Jump], trained: Trained) -> dict[str, Any]:
    """Weights of M1 and shares of M2, with their direction."""
    first = trained.models["M1"].as_dict()["weights"]
    yearly = [m.as_dict()["weights"] for _, m in sorted(trained.walked["M1"].models.items())]
    model, rows = trained.models["M2"], [jump.facts for jump in jumps]
    table = model.preparation.table(rows)
    shares = np.asarray(model.fitted.shares(table))
    found = {}
    for place, name in enumerate(CRASH_SET):
        weights = [line[place] for line in yearly]
        every = [*weights, first[place]]
        found[name] = {
            "weight": first[place],
            "weights_by_year": weights,
            "same_sign": all(w > 0 for w in every) or all(w < 0 for w in every),
            "share": float(np.abs(shares[:, place]).mean()),
            "direction": rank_correlation(table[:, place].tolist(), shares[:, place].tolist()),
        }
    return found


# --- F. Whom it misses ---


def places_in_year(judged: Judged) -> list[float]:
    """The share of the jumps of the same year that stand lower. Ties count half."""
    years: dict[int, list[float]] = {}
    for one in judged.scored:
        years.setdefault(one.jump.date.year, []).append(one.level)
    return [
        sum((other < one.level) + (other == one.level) / 2 for other in years[one.jump.date.year])
        / len(years[one.jump.date.year])
        for one in judged.scored
    ]


def question_f(
    judged: Mapping[str, Judged], chosen: str, names: Mapping[tuple[str, int], str], work: Work
) -> dict[str, Any]:
    """The worst misses and the worst false alarms on the test years."""
    line, rule = judged[chosen], judged[BASE]
    rows: list[dict[str, Any]] = [
        {
            "stock": names.get((one.jump.stock, one.jump.day), one.jump.stock),
            "date": str(one.jump.date),
            "place": place,
            "estimate": one.level,
            "group": one.group,
            "rule": other.group,
            "facts": {name: one.jump.facts[name] for name in CRASH_SET},
            "bad": one.jump.bad,
            "key": (one.jump.day, one.jump.stock),
        }
        for one, other, place in zip(line.scored, rule.scored, places_in_year(line), strict=True)
    ]
    worst = work.settings.worst
    misses = sorted((r for r in rows if r["bad"]), key=lambda r: (r["place"], r["key"]))[:worst]
    alarms = sorted((r for r in rows if not r["bad"]), key=lambda r: (-r["place"], r["key"]))
    return {"misses": [_line(r) for r in misses], "alarms": [_line(r) for r in alarms[:worst]]}


def _line(row: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if key != "key"}


# --- Shuffled endings ---


@dataclass(frozen=True)
class Shuffle:
    """One task: some shuffles of one model, inside quarters or inside years."""

    jumps: list[Jump]
    spec: Spec
    first_days: dict[int, int]
    test_years: list[int]
    inside: str
    numbers: range
    seed: int
    share: float


def mixed(groups: Sequence[object], endings: Endings, source: random.Random) -> Endings:
    """The endings mixed among the jumps of the same group."""
    found = endings.copy()
    for name in sorted(set(groups), key=str):
        places = [place for place, other in enumerate(groups) if other == name]
        values = [bool(endings[place]) for place in places]
        source.shuffle(values)
        found[places] = values
    return found


def shuffled_scores(task: Shuffle) -> list[float]:
    """The main score of a model that learned from mixed endings and is judged on them."""
    ground = lay_ground(task.jumps, task.first_days, task.spec)
    groups = [jump.quarter if task.inside == "quarter" else jump.date.year for jump in ground.jumps]
    real, found = endings_of(ground.jumps), []
    for number in task.numbers:
        endings = mixed(groups, real, random.Random(f"{task.seed}-{task.inside}-{number}"))
        rows = quick_scores(ground, endings, task.spec, task.test_years)
        score = main_score(by_level(rows), task.share)
        if score is not None:
            found.append(score)
    return found


def shuffle_tests(
    data: Mapping[str, tuple[list[Jump], Spec, float]], work: Work
) -> dict[str, dict[str, Any]]:
    """For each model: its jumps, its numbers, and its real score."""
    found: dict[str, dict[str, Any]] = {}
    for name, (jumps, spec, real) in data.items():
        tries = work.settings.shuffles["trapped" if name not in MODELS else name]
        found[name] = {"real": real}
        for inside in ("quarter", "year"):
            size = max(1, tries // (work.settings.workers * 2))
            tasks = [
                Shuffle(
                    jumps, spec, work.first_days(), work.test_years, inside,
                    range(start, min(start + size, tries)), work.settings.seed, work.share,
                )
                for start in range(0, tries, size)
            ]  # fmt: skip
            scores = [s for part in run_all(shuffled_scores, tasks, work.settings.workers)
                      for s in part]  # fmt: skip
            found[name][inside] = {
                "tries": len(scores),
                "average": sum(scores) / len(scores),
                "as_good": sum(score >= real - EQUAL for score in scores),
            }
    return found
