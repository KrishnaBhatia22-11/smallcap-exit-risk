"""Compare every answer of Phase 7 with the second implementation."""

import json
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from exitrisk.features.catalog import CRASH_SET, TRAPPED_SET
from exitrisk.models.learners import Forest
from exitrisk.models.model import Model
from exitrisk.models.rule import GROUPS, Jump, learning_jumps
from exitrisk.proofs import second_model as second
from exitrisk.reporting.model_questions import (
    GROUPS_OF_FACTS,
    PLAIN_PRICE,
    Without,
    plain_price,
    price_strata,
    without_facts,
)
from exitrisk.reporting.model_study import (
    BASE,
    MODELS,
    ROUGH,
    TUNE,
    Judged,
    Trained,
    Work,
    calm,
    judge_tune,
    of_model,
    run_all,
)
from exitrisk.reporting.rule_study import TRAPPED_CARD

ESTIMATE_GAP = 1e-6
SCORE_GAP = 1e-9
Row = dict[str, Any]


class Check:
    """Counts the answers that were compared, and keeps the ones that differ."""

    def __init__(self) -> None:
        self.compared = 0
        self.wrong: list[str] = []
        self.largest = 0.0

    def one(self, name: str, ours: Any, other: Any, gap: float = SCORE_GAP) -> None:  # noqa: ANN401
        """Equal, or for numbers closer than `gap`."""
        self.compared += 1
        if isinstance(ours, float | int) and isinstance(other, float | int):
            distance = abs(float(ours) - float(other))
            self.largest = max(self.largest, distance)
            same = distance <= gap
        else:
            same = ours == other
        if not same:
            self.wrong.append(f"{name}: {ours} against {other}")

    def ends(self, name: str, ours: Sequence[float] | None, other: Sequence[float] | None) -> None:
        """Both ends of a range."""
        for place, side in enumerate(("low", "high")):
            self.one(
                f"{name} {side}",
                None if ours is None else ours[place],
                None if other is None else other[place],
            )


def plain(jumps: Sequence[Jump]) -> list[Row]:
    """The jumps as plain dictionaries."""
    return [
        {"stock": j.stock, "day": j.day, "date": j.date, "bad": j.bad, **j.facts} for j in jumps
    ]


def rows_of(judged: Judged) -> list[Row]:
    """Order of risk, percentage and ending of each jump."""
    return [
        {**row, "level": one.level, "p": p, "group": one.group}
        for row, one, p in zip(plain(judged.jumps), judged.scored, judged.chances, strict=True)
    ]


def check_estimates(check: Check, name: str, ours: Judged, other: list[Row]) -> None:
    """Estimate and group of every jump."""
    theirs = {(row["stock"], row["day"]): row for row in other}
    check.one(f"{name} jumps", len(ours.scored), len(theirs))
    for one in ours.scored:
        row = theirs.get((one.jump.stock, one.jump.day), {"level": None, "group": None})
        label = f"{name} {one.jump.stock} {one.jump.day}"
        check.one(label, one.level, row["level"], ESTIMATE_GAP)
        check.one(label, one.group, row["group"])


def check_trees(check: Check, name: str, model: Model, known: list[Row], ours: Judged) -> None:
    """Estimates of LightGBM, added up by hand from facts prepared by the second program."""
    if not isinstance(model.fitted, Forest):
        raise TypeError("this model has no trees")
    names = list(model.preparation.names)
    teach = second.columns(known, names)
    table = second.prepared(teach, second.columns(plain(ours.jumps), names), names)
    dump = json.loads(json.dumps(model.fitted.booster().dump_model()))
    for one, p in zip(ours.scored, second.grown(dump, table).tolist(), strict=True):
        check.one(f"{name} {one.jump.stock} {one.jump.day}", one.level, p, ESTIMATE_GAP)


class Ranges:
    """The same draws as ours, made and used by the second program."""

    def __init__(self, rows: list[Row], work: Work) -> None:
        how = work.setup.how
        self.rows = rows
        self.times = {
            "range": second.drawn_times(rows, how.draws, how.seed, False),
            "range_both": second.drawn_times(rows, how.draws, how.seed, True),
        }

    def over(self, rows: list[Row], how: str, strata: list[Any] | None = None) -> dict[str, Any]:
        """The score in every draw of both kinds."""
        return {key: second.over(rows, how, times, strata) for key, times in self.times.items()}


def check_scores(
    check: Check, name: str, lines: Mapping[str, Mapping[str, Any]], judged: Mapping[str, Judged],
    base: str, work: Work,
) -> Ranges:  # fmt: skip
    """Every score and range of a table."""
    rows = {key: rows_of(line) for key, line in judged.items()}
    ranges = Ranges(rows[base], work)
    drawn = {key: ranges.over(value, "top") for key, value in rows.items()}
    mains = {key: second.scored(value, "top") for key, value in rows.items()}
    for key, line in lines.items():
        label, cal = f"{name} {key}", line["calibration"]
        check.one(f"{label} jumps", line["jumps"], len(rows[key]))
        check.one(f"{label} bad", line["bad"], sum(row["bad"] for row in rows[key]))
        check.one(f"{label} main", line["main"], mains[key])
        check.one(f"{label} auc", line["auc"], second.scored(rows[key], "pairs"))
        check.one(f"{label} precision", line["average_precision"], second.precision(rows[key]))
        check.one(f"{label} brier", cal["brier"], second.squared(rows[key]))
        bad, expected = sum(r["bad"] for r in rows[key]), sum(r["p"] for r in rows[key])
        check.one(f"{label} ratio", cal["ratio"], bad / expected)
        if cal["slope"] is not None:
            check.one(f"{label} slope", cal["slope"], second.tilt(rows[key]), ESTIMATE_GAP)
        for year, ratio in cal["ratio_by_year"].items():
            part = [r for r in rows[key] if str(r["date"].year) == year]
            share = sum(r["bad"] for r in part) / sum(r["p"] for r in part)
            check.one(f"{label} ratio {year}", ratio, share)
        order, size = sorted(rows[key], key=lambda r: float(r["p"])), len(rows[key])
        for place, numbers in enumerate(cal["groups"]):
            part = order[place * size // 5 : (place + 1) * size // 5]
            check.one(f"{label} fifth {place}", numbers["jumps"], len(part))
            for name_, kind in (("expected", "p"), ("found", "bad")):
                average = sum(r[kind] for r in part) / len(part)
                check.one(f"{label} fifth {place} {name_}", numbers[name_], average)
        for group, numbers in line["groups"].items():
            inside = [r["bad"] for r in rows[key] if r["group"] == group]
            check.one(f"{label} {group}", numbers["jumps"], len(inside))
            check.one(f"{label} {group} bad", numbers["bad"], sum(inside))
        check.one(f"{label} gain", line["gain"], mains[key] - mains[base])
        for kind, gain in (("range", "gain_range"), ("range_both", "gain_both")):
            check.ends(f"{label} {kind}", line[kind], second.ends(drawn[key][kind]))
            if key != base:
                gap = drawn[key][kind] - drawn[base][kind]
                check.ends(f"{label} {gain}", line[gain], second.ends(gap))
    return ranges


def check_choices(
    check: Check, name: str, other: second.Logistic, choices: Mapping[str, Any], work: Work
) -> None:
    """The penalty of every test year and of the frozen model."""
    for year, line in choices.items():
        place = second.ALPHAS.index(other.alpha(None if year == "frozen" else int(year)))
        check.one(f"{name} setting {year}", line["place"], place)


def check_frozen(check: Check, name: str, model: Model, other: second.Logistic) -> None:
    """Constant, weights and edges of a frozen logistic regression."""
    weights = other.trained(None, other.alpha(None))
    saved = model.fitted.as_dict()
    for place, one in enumerate([saved["constant"], *saved["weights"]]):
        check.one(f"{name} weight {place}", one, float(weights[place]), ESTIMATE_GAP)
    table = second.prepared(other.raw, other.raw, other.names)
    low, high = np.percentile(second.estimate(weights, table), [40, 80])
    check.one(f"{name} low", model.low_under, float(low), ESTIMATE_GAP)
    check.one(f"{name} high", model.high_from, float(high), ESTIMATE_GAP)


def check_train(
    check: Check, crash: list[Jump], trapped: list[Jump], trained: Trained, work: Work
) -> None:
    """Everything on train and questions A, B and C again."""
    first, found = work.first_days(), trained.found
    for name, jumps, names, ours in (
        ("M1", crash, CRASH_SET, trained.judged["M1"]),
        (ROUGH, trapped, TRAPPED_SET, trained.rough[ROUGH]),
    ):
        other = second.Logistic(plain(jumps), list(names), first)
        check_estimates(check, name, ours, other.walk(work.test_years))
        check_choices(check, name, other, found["choices"][name], work)
        check_frozen(check, name, trained.models[name], other)
    walk = work.setup.walk()
    for year, model in trained.walked["M2"].models.items():
        known = learning_jumps(crash, year, walk.first_days[year], walk.numbers)
        line = of_model([o for o in trained.judged["M2"].scored if o.jump.date.year == year])
        check_trees(check, f"M2 {year}", model, plain(known), line)
    ranges = check_scores(check, "train", found["lines"], trained.judged, BASE, work)
    check_scores(check, "trapped", found["trapped"], trained.rough, TRAPPED_CARD, work)
    _check_a(check, trained, ranges)
    _check_b(check, crash, trained, ranges, work)
    _check_c(check, crash, trained, work)
    _check_d(check, crash, trained, work)


def _check_a(check: Check, trained: Trained, ranges: Ranges) -> None:
    rule = trained.judged[BASE]
    lines = {**{n: trained.judged[n] for n in MODELS}, PLAIN_PRICE: plain_price(rule.jumps)}
    for name, line in lines.items():
        rows = rows_of(line)
        for group in (None, *GROUPS):
            strata = price_strata(rule, group)
            ours = trained.found["A"][name]["inside"][group or "all"]
            check.one(f"A {name} {group}", ours["auc"], second.scored(rows, "pairs", None, strata))
            for kind, values in ranges.over(rows, "pairs", strata).items():
                check.ends(f"A {name} {group} {kind}", ours[kind], second.ends(values))

    plain_rows = rows_of(lines[PLAIN_PRICE])
    strata = price_strata(rule)
    for name in MODELS:
        ours, rows = trained.found["A"][name]["against_plain_price"], rows_of(lines[name])
        for how, label, where in (("top", "main", None), ("pairs", "inside", strata)):
            one, two = (second.scored(r, how, None, where) for r in (rows, plain_rows))
            check.one(f"A {name} {label} minus price", ours[label], one - two)
            left, right = (ranges.over(r, how, where) for r in (rows, plain_rows))
            for kind, key in (("range", f"{label}_range"), ("range_both", f"{label}_both")):
                gap = second.ends(left[kind] - right[kind])
                check.ends(f"A {name} {key} minus price", ours[key], gap)


def _check_b(check: Check, crash: list[Jump], trained: Trained, ranges: Ranges, work: Work) -> None:
    times = ranges.times["range"]
    full = {n: second.over(rows_of(trained.judged[n]), "top", times) for n in MODELS}
    tasks = [Without(group, crash, work) for group in GROUPS_OF_FACTS]
    for task, answer in zip(
        tasks, run_all(without_facts, tasks, work.settings.workers), strict=True
    ):
        names = [name for name in CRASH_SET if name not in GROUPS_OF_FACTS[task.group]]
        other = second.Logistic(plain(crash), names, work.first_days()).walk(work.test_years)
        check_estimates(check, f"B {task.group}", of_model(answer["M1"]), other)
        for name, scored in answer.items():
            rows, ours = rows_of(of_model(scored)), trained.found["B"][task.group][name]
            check.one(f"B {task.group} {name}", ours["main"], second.scored(rows, "top"))
            gap = second.over(rows, "top", times) - full[name]
            check.ends(f"B {task.group} {name}", ours["range"], second.ends(gap))


def _check_c(check: Check, crash: list[Jump], trained: Trained, work: Work) -> None:
    for line in trained.found["C"]["without_year"]:
        some = plain([jump for jump in crash if jump.date.year != line["year"]])
        first = work.first_days(without=line["year"])
        other = second.Logistic(some, list(CRASH_SET), first)
        rows = other.walk([year for year in work.test_years if year != line["year"]])
        check.one(f"C {line['year']}", line["scores"]["M1"], second.scored(rows, "top"), 1e-6)


def _check_d(check: Check, crash: list[Jump], trained: Trained, work: Work) -> None:
    other = second.Logistic(plain(crash), list(CRASH_SET), work.first_days())
    for line in trained.found["D"]["lines"]:
        rows = [
            row
            for year in work.settings.more_years_test
            for row in other.latest(year, line["years"], other.alpha(year))
        ]
        check.one(f"D {line['years']}", line["scores"]["M1"]["main"], second.scored(rows, "top"),
                  ESTIMATE_GAP)  # fmt: skip
        sizes = [size for size, _ in line["learned_from"]]
        taught = [
            next(row["taught"] for row in rows if row["date"].year == year)
            for year in work.settings.more_years_test
        ]
        check.one(f"D {line['years']} jumps", sizes, taught)


def check_tune(
    check: Check, data: Mapping[str, Mapping[str, list[Jump]]], tune: Mapping[str, Any],
    trained: Trained, rules: Mapping[str, Any], work: Work,
) -> None:  # fmt: skip
    """Everything on tune again. The second program learns on train by itself."""
    train, first = data["train"], work.first_days()
    frozen = {"crash": trained.models[trained.found["chosen"]], "trapped": trained.models[ROUGH]}
    others = {
        "M1": second.Logistic(plain(train["crash"]), list(CRASH_SET), first),
        ROUGH: second.Logistic(plain(train["trapped"]), list(TRAPPED_SET), first),
    }
    for label in TUNE:
        some = {
            name: calm(jumps, work) if label == "without_covid" else jumps
            for name, jumps in data["tune"].items()
        }
        lines, rough = judge_tune(train, some, trained.models, frozen, rules, work)
        for name, ours in (("M1", lines["M1"]), (ROUGH, rough[ROUGH])):
            other = others[name]
            rows = other.applied(None, other.alpha(None), plain(ours.jumps))
            check_estimates(check, f"tune {label} {name}", ours, rows)
        known = plain(train["crash"])
        check_trees(check, f"tune {label} M2", trained.models["M2"], known, lines["M2"])
        check_scores(check, f"tune {label}", tune[label]["lines"], lines, BASE, work)
        check_scores(check, f"tune {label}", tune[label]["trapped"], rough, TRAPPED_CARD, work)
