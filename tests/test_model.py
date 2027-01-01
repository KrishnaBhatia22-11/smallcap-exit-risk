"""The models of Phase 7 on made-up jumps: preparation, walk through time, scores and ranges."""

import ast
import json
import math
import random
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from exitrisk.evaluate.drawn import (
    found_at_the_top,
    make_draws,
    once,
    over_draws,
    pairs_in_order,
    split,
)
from exitrisk.evaluate.ranking import auc, by_level, main_score
from exitrisk.evaluate.resample import Interval, Resampling, cut
from exitrisk.features.catalog import CRASH_SET, TRAPPED_SET
from exitrisk.ingest.download import CONFIG_PATH, ModelSettings, load_data_config
from exitrisk.models import calibration as cal
from exitrisk.models.learners import (
    LOGISTIC,
    TREES,
    Weights,
    best_setting,
    fit,
    setting_text,
    settings_of,
)
from exitrisk.models.model import (
    Search,
    Spec,
    endings_of,
    final_model,
    lay_ground,
    learn_model,
    read_model,
    walk_model,
)
from exitrisk.models.prepare import SCALES, back, learn_line, learn_preparation, rescale
from exitrisk.models.rule import Jump, learn, learning_jumps
from exitrisk.models.walk_forward import Scored, count_years, ranges, walk_forward
from exitrisk.proofs import second_model as second
from exitrisk.reporting import model as report
from exitrisk.reporting import model_questions as questions
from exitrisk.reporting import model_study as study
from exitrisk.reporting import model_words
from exitrisk.reporting.model_questions import (
    latest,
    mixed,
    places_in_year,
    plain_price,
    price_strata,
    rank_correlation,
)
from exitrisk.reporting.model_second import plain
from exitrisk.reporting.model_study import (
    Judged,
    Trained,
    adds_value,
    choose_model,
    of_model,
    verdict,
)
from exitrisk.reporting.model_words import in_words, reasons
from exitrisk.reporting.rule_study import Setup
from tests.test_rule import NUMBERS, first_days, made_up_jumps

FULL = load_data_config(CONFIG_PATH).model
SMALL = FULL.model_copy(
    update={"alphas": [100.0, 10.0, 1.0, 30.0], "leaves": [3], "trees": [20], "least_in_leaf": [20],
            "workers": 1}
)  # fmt: skip
FIRST = first_days(range(2013, 2020))
YEARS = list(range(2015, 2020))


def full_jumps(seed: int, years: range = range(2012, 2020), each: int = 120) -> list[Jump]:
    """Made-up jumps with every fact. Cheap shares crash more often. Some facts are missing."""
    source, found = random.Random(seed), []
    for jump in made_up_jumps(seed, years, each):
        facts = dict(jump.facts) | {
            "own_return": source.uniform(0.9, 1.9),
            "market_return": source.uniform(-0.1, 0.3),
            "largest_day_share": source.uniform(0.1, 0.45) if source.random() > 0.02 else None,
            "fall_from_high": -source.uniform(0, 0.2),
            "swing_during": source.uniform(0.02, 0.08),
            "price_vs_past_high": source.uniform(-0.5, 1),
            "market_jump_share": source.uniform(0.01, 0.1) if source.random() > 0.02 else None,
            "lower_locked_days": float(source.choice([0, 0, 0, 2])),
            "trade_to_trade": float(source.choice([0, 0, 1])),
        }
        found.append(replace(jump, facts=facts))
    return found


JUMPS = full_jumps(1)


def spec(kind: str = LOGISTIC, names: tuple[str, ...] = CRASH_SET,
         settings: ModelSettings = SMALL) -> Spec:  # fmt: skip
    return Spec(kind, names, settings, NUMBERS.window_days)


def made_up_work(draws: int = 60) -> study.Work:
    """Everything a question needs, with a calendar of plain days."""
    dates = {n: date(2012, 1, 1) + timedelta(days=n) for n in range(3653)}
    full = load_data_config(CONFIG_PATH)
    setup = Setup(full.rule, NUMBERS, Resampling(draws, 0.025, 7), dates)
    few = SMALL.model_copy(update={"trees": [5, 8], "seeds": 3, "worst": 4})
    return study.Work(setup, few)


@pytest.fixture(scope="module")
def trained() -> Trained:
    return study.study_train(JUMPS, full_jumps(2), made_up_work())


# --- The plan ---


def test_every_number_of_the_plan() -> None:
    """The plan was fixed before the first run. Changing a setting must fail here."""
    found = FULL.model_dump(exclude={"sensible", "workers"})
    assert found == {
        "first_inner_year": 2013, "least_bad": 10, "fallback": 3, "cut_tail": 0.01,
        "alphas": [3000, 1000, 300, 100, 30, 10, 3, 1],
        "leaves": [2, 4, 8], "trees": [60, 150], "least_in_leaf": [50, 20],
        "tree_params": {
            "learning_rate": 0.05, "feature_fraction": 0.5, "bagging_fraction": 0.8,
            "bagging_freq": 1, "lambda_l2": 1.0,
        },
        "seed": 20270101, "high_from": 0.8, "low_under": 0.4,
        "ratio_all": (0.8, 1.25), "ratio_year": (0.67, 1.5), "slope": (0.8, 1.25),
        "calibration_groups": 5, "largest_gap": 0.05,
        "seeds": 20, "more_years": [1, 2, 3, 4, 5], "more_years_test": [2017, 2018, 2019],
        "improving": 0.02, "worst": 10,
        "shuffles": {"M1": 1000, "M2": 200, "trapped": 1000}, "shuffle_range": (0.17, 0.23),
        "guesses": {
            "m1_train": (0.33, 0.44), "m2_train": (0.30, 0.43), "gain_train": (-0.03, 0.07),
            "tune": (0.25, 0.45), "inside_price": (0.52, 0.62), "trapped": (0.42, 0.56),
        },
    }  # fmt: skip


# --- Preparation ---


def test_every_model_fact_has_a_scale() -> None:
    assert set(SCALES) == {*CRASH_SET, *TRAPPED_SET}


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("raw_price", 20.0, math.log(20)),
        ("own_return", 0.5, math.log(1.5)),
        ("market_return", -0.1, -0.1),
        ("turnover_multiple", 0.0, math.log(0.01)),
        ("turnover_vs_market", 0.0, math.log(0.001)),
        ("swing_during", 0.0, math.log(0.0001)),
        ("price_vs_past_high", -1.0, math.log(0.01)),
        ("upper_locked_days", 4.0, math.log(5)),
        ("trade_to_trade", True, 1.0),
    ],
)
def test_the_scales_of_the_plan(name: str, value: float, expected: float) -> None:
    assert rescale(name, value) == pytest.approx(expected, abs=1e-12)
    assert second.changed(name, value) == pytest.approx(expected, abs=1e-12)


def test_a_scale_can_be_undone() -> None:
    assert back("raw_price", rescale("raw_price", 33.55)) == pytest.approx(33.55)
    assert back("own_return", rescale("own_return", 0.6)) == pytest.approx(0.6)
    assert back("market_return", 0.1) == 0.1


def test_one_fact_is_prepared_by_hand() -> None:
    values: list[float | None] = [float(n) for n in range(101)]
    line = learn_line("market_return", [{"market_return": v} for v in [*values, None]], 0.01)
    assert line.fill == 50
    # 102 values with the filled one, so the points lie at places 1.01 and 99.99.
    assert line.low == pytest.approx(1.01)
    assert line.high == pytest.approx(98.99)
    assert line.prepared(None) == pytest.approx((50 - line.average) / line.spread)
    assert line.prepared(5000.0) == line.prepared(99.5)
    assert line.outside(5000.0)
    assert not line.outside(50.0)


def test_counts_are_not_cut_and_a_constant_fact_becomes_zero() -> None:
    days = [{"upper_locked_days": v} for v in [0.0] * 200 + [20.0]]
    line = learn_line("upper_locked_days", days, 0.01)
    assert line.prepared(20.0) > 10
    same = learn_line("trade_to_trade", [{"trade_to_trade": 0.0}] * 9, 0.01)
    assert same.prepared(1.0) == 0


def test_preparation_agrees_with_the_second_program() -> None:
    rows = [jump.facts for jump in JUMPS]
    table = learn_preparation(CRASH_SET, rows[:300], 0.01).table(rows)
    raw = second.columns(plain(JUMPS), list(CRASH_SET))
    other = second.prepared(raw[:300], raw, list(CRASH_SET))
    assert np.abs(table - other).max() < 1e-9


# --- Training ---


def test_the_plan_allows_at_most_twelve_settings() -> None:
    assert [s["alpha"] for s in settings_of(LOGISTIC, FULL)] == second.ALPHAS
    assert len(settings_of(TREES, FULL)) == 12
    assert settings_of(TREES, FULL)[0] == {
        "num_leaves": 2, "trees": 60, "min_data_in_leaf": 50,
    }  # fmt: skip
    assert setting_text({"alpha": 100}) == "alpha 100"


def test_logistic_regression_equals_newton_steps() -> None:
    table = learn_preparation(CRASH_SET, [j.facts for j in JUMPS], 0.01).table(
        [j.facts for j in JUMPS]
    )
    bad = endings_of(JUMPS)
    for alpha in (1.0, 100.0, 3000.0):
        ours = fit(LOGISTIC, {"alpha": alpha}, table, bad, SMALL)
        other = second.newton(table, bad.astype(float), alpha)
        assert isinstance(ours, Weights)
        assert np.abs(np.array([ours.constant, *ours.weights]) - other).max() < 1e-7


def test_trees_are_the_same_twice_and_the_seed_matters() -> None:
    table = learn_preparation(CRASH_SET, [j.facts for j in JUMPS], 0.01).table(
        [j.facts for j in JUMPS]
    )
    setting = settings_of(TREES, SMALL)[0]
    one, two, other = (
        fit(TREES, setting, table, endings_of(JUMPS), SMALL, seed).as_dict()["trees"]
        for seed in (None, SMALL.seed, 5)
    )
    assert one == two
    assert one != other


def test_if_all_ended_alike_everybody_gets_the_same_estimate() -> None:
    table = np.random.default_rng(1).normal(size=(50, 2))
    for kind in (LOGISTIC, TREES):
        fitted = fit(kind, {"alpha": 1}, table, np.zeros(50, dtype=np.bool_), SMALL)
        assert fitted.estimate(table).tolist() == pytest.approx([1e-6] * 50)


def test_ties_go_to_the_simpler_setting() -> None:
    assert best_setting([3.0, 2.0, 2.0]) == 1
    assert best_setting([2.0 + 1e-10, 2.0]) == 0
    assert best_setting([2.0 + 1e-6, 2.0]) == 1


@pytest.mark.parametrize("kind", [LOGISTIC, TREES])
def test_shares_add_up_to_the_estimate(kind: str) -> None:
    model = learn_model(spec(kind), settings_of(kind, SMALL)[0], JUMPS)
    table = model.preparation.table([j.facts for j in JUMPS[:40]])
    estimates = model.fitted.estimate(table)
    rest = np.log(estimates / (1 - estimates)) - model.fitted.shares(table).sum(axis=1)
    assert np.ptp(rest) < 1e-6


# --- The walk through time ---


@pytest.mark.parametrize("kind", [LOGISTIC, TREES])
def test_nothing_from_the_test_year_or_later_changes_an_estimate(kind: str) -> None:
    """Endings that close only inside the test year may not even help to choose a setting."""
    year = 2018
    open_ = {id(j) for j in learning_jumps(JUMPS, year, FIRST[year], NUMBERS)}
    other = [
        j if id(j) in open_ else replace(j, bad=not j.bad,
                                         facts=j.facts if j.date.year == year else {
                                             **j.facts, "raw_price": 7.0})
        for j in JUMPS
    ]  # fmt: skip
    assert sum(a.bad != b.bad for a, b in zip(JUMPS, other, strict=True)) > 240
    one, two = (walk_model(rows, spec(kind), FIRST, [year]) for rows in (JUMPS, other))
    assert [x.level for x in one.scored] == [x.level for x in two.scored]
    assert one.choices == two.choices


def test_folds_hold_exactly_the_learning_jumps_of_phase_6() -> None:
    ground = lay_ground(JUMPS, FIRST, spec())
    for year, fold in ground.folds.items():
        wanted = {(j.stock, j.day) for j in learning_jumps(JUMPS, year, FIRST[year], NUMBERS)}
        assert {(ground.jumps[p].stock, ground.jumps[p].day) for p in fold.known} == wanted
        assert {ground.jumps[p].date.year for p in fold.test} == {year}


def test_a_year_with_few_bad_endings_does_not_choose() -> None:
    rows = [replace(j, bad=j.bad and j.date.year > 2014) for j in JUMPS]
    ground = lay_ground(rows, FIRST, spec())
    search = Search(ground, endings_of(ground.jumps), spec())
    assert search.choose(2015).years == ()
    assert search.choose(2015).place == SMALL.fallback
    assert search.choose(2016).years == ()
    assert search.choose(2017).years == (2016,)
    assert search.choose(None).years == (2016, 2017, 2018, 2019)


def test_the_walk_agrees_with_the_second_program() -> None:
    settings = FULL.model_copy(update={"workers": 1})
    for names in (CRASH_SET, TRAPPED_SET):
        walked = walk_model(JUMPS, spec(LOGISTIC, names, settings), FIRST, YEARS)
        other = second.Logistic(plain(JUMPS), list(names), FIRST)
        theirs = {(r["stock"], r["day"]): r for r in other.walk(YEARS)}
        assert len(theirs) == len(walked.scored) > 500
        for one in walked.scored:
            row = theirs[one.jump.stock, one.jump.day]
            assert one.level == pytest.approx(row["level"], abs=1e-6)
            assert one.group == row["group"]
        for year, choice in walked.choices.items():
            assert settings.alphas[choice.place] == other.alpha(year)


def test_trees_can_be_added_up_by_hand() -> None:
    model = learn_model(spec(TREES), settings_of(TREES, SMALL)[0], JUMPS)
    raw = second.columns(plain(JUMPS), list(CRASH_SET))
    dump = model.fitted.booster().dump_model()  # type: ignore[attr-defined]
    by_hand = second.grown(dump, second.prepared(raw, raw, list(CRASH_SET)))
    assert np.abs(by_hand - model.estimates([j.facts for j in JUMPS])).max() < 1e-9


def test_groups_come_from_the_learning_jumps() -> None:
    model = learn_model(spec(), {"alpha": 10}, JUMPS)
    groups = [one.group for one in model.score(JUMPS)]
    assert groups.count("high") == pytest.approx(len(JUMPS) * 0.2, abs=2)
    assert groups.count("low") == pytest.approx(len(JUMPS) * 0.4, abs=2)
    assert model.group(model.high_from) == "high"
    assert model.group(model.low_under) == "medium"


@pytest.mark.parametrize("kind", [LOGISTIC, TREES])
def test_a_saved_model_gives_the_same_estimates(kind: str) -> None:
    model, _ = final_model(JUMPS, spec(kind), FIRST)
    again = read_model(json.loads(json.dumps(model.as_dict())))
    facts = [j.facts for j in JUMPS]
    assert list(again.estimates(facts)) == list(model.estimates(facts))
    assert again.as_dict() == model.as_dict()


# --- Scores and ranges ---


def levels_and_rows(seed: int) -> tuple[list[Jump], Judged]:
    source = random.Random(seed)
    jumps = [j for j in JUMPS if j.date.year >= 2017]
    return jumps, of_model([Scored(j, source.choice([0.1, 0.2, 0.2, 0.5, 0.9]), "") for j in jumps])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_fast_scores_equal_the_scores_of_phase_6(seed: int) -> None:
    jumps, line = levels_and_rows(seed)
    parts = split([j.date.year for j in jumps], line.levels, [j.bad for j in jumps])
    rows = by_level(
        (j.date.year, level, j.bad) for j, level in zip(jumps, line.levels, strict=True)
    )
    top = found_at_the_top(0.2)
    assert once(parts, len(jumps), top) == pytest.approx(main_score(rows, 0.2), abs=1e-12)
    assert once(parts, len(jumps), pairs_in_order) == pytest.approx(auc(rows), abs=1e-12)


@pytest.mark.parametrize("two_ways", [False, True])
def test_ranges_equal_phase_6_and_the_second_program(two_ways: bool) -> None:
    jumps, line = levels_and_rows(4)
    how = Resampling(300, 0.025, 7)
    draws = make_draws([j.quarter for j in jumps], [j.stock for j in jumps], how, two_ways)
    assert draws is not None
    parts = split([j.date.year for j in jumps], line.levels, [j.bad for j in jumps])
    rows = [{**r, "level": x} for r, x in zip(plain(jumps), line.levels, strict=True)]
    times = second.drawn_times(rows, 300, 7, two_ways)
    for name, measure in (("top", found_at_the_top(0.2)), ("pairs", pairs_in_order)):
        ours, theirs = over_draws(parts, draws, measure), second.over(rows, name, times)
        assert np.abs(ours - theirs).max() < 1e-9
    if not two_ways:
        old = ranges({"R": line.scored}, None, 0.2, how)["R"]["main"]
        new = cut(list(over_draws(parts, draws, found_at_the_top(0.2))), how)
        assert isinstance(old, Interval)
        assert isinstance(new, Interval)
        assert [new.low, new.high] == pytest.approx([old.low, old.high])


def test_two_way_draws_count_quarter_times_stock() -> None:
    draws = make_draws(["a", "a", "b"], ["x", "y", "x"], Resampling(50, 0.025, 1), True)
    assert draws is not None
    weights = draws.weights(slice(None))
    assert draws.stocks is not None
    assert (weights[:, 0] == draws.quarters[:, 0] * draws.stocks[:, 0]).all()
    assert (weights[:, 1] == draws.quarters[:, 0] * draws.stocks[:, 1]).all()
    assert (draws.quarters.sum(axis=1) == 2).all()
    assert make_draws(["a", "a"], ["x", "y"], Resampling(5, 0.025, 1), False) is None


def test_only_the_same_jumps_can_be_compared() -> None:
    jumps, line = levels_and_rows(1)
    arena = study.Arena(jumps, Resampling(10, 0.025, 1))
    with pytest.raises(ValueError, match="same jumps"):
        arena.score(of_model(line.scored[1:]), pairs_in_order)


# --- Percentages ---


def test_calibration_by_hand() -> None:
    pairs = [(0.5, True), (0.5, False), (0.25, False), (0.25, False)]
    assert cal.brier(pairs) == pytest.approx((0.25 + 0.25 + 0.0625 + 0.0625) / 4)
    assert cal.found_against_expected(pairs) == pytest.approx(1 / 1.5)
    groups = cal.equal_groups(pairs, 2)
    assert [(g["jumps"], g["bad"], g["expected"], g["found"]) for g in groups] == [
        (2, 0, 0.25, 0.0), (2, 1, 0.5, 0.5),
    ]  # fmt: skip


def test_the_slope_sees_estimates_that_are_too_extreme() -> None:
    source = random.Random(3)
    true = [source.uniform(0.05, 0.5) for _ in range(20000)]
    pairs = [(p, source.random() < p) for p in true]
    steep = [(1 / (1 + ((1 - p) / p) ** 2), bad) for p, bad in pairs]
    assert cal.slope(pairs) == pytest.approx(1, abs=0.06)
    assert cal.slope(steep) == pytest.approx(0.5, abs=0.03)
    rows = [{"p": p, "bad": bad} for p, bad in steep]
    assert cal.slope(steep) == pytest.approx(second.tilt(rows), abs=1e-6)
    assert cal.slope([(0.1, True), (0.1, False)]) is None


def test_each_condition_alone_forbids_a_percentage() -> None:
    good: dict[str, Any] = {
        "ratio": 1.0, "ratio_by_year": {"2015": 0.7, "2016": 1.4}, "slope": 0.9,
        "groups": [{"found": 0.1, "expected": 0.05}],
    }  # fmt: skip
    assert cal.allowed(good, FULL)
    for bad in (
        {"ratio": 0.79}, {"ratio": 1.26}, {"ratio_by_year": {"2015": 0.66}},
        {"ratio_by_year": {"2015": 1.0, "2016": 1.51}}, {"slope": 0.79}, {"slope": 1.26},
        {"slope": None}, {"ratio": None}, {"groups": [{"found": 0.1, "expected": 0.16}]},
    ):  # fmt: skip
        assert not cal.allowed({**good, **bad}, FULL), bad


# --- Choosing and the words ---


@pytest.mark.parametrize(
    ("first", "second_", "chosen"),
    [(0.36, 0.38, "M1"), (0.36, 0.3801, "M2"), (0.36, 0.30, "M1"), (0.30, 0.36, "M2")],
)
def test_within_two_points_the_logistic_regression_is_taken(
    first: float, second_: float, chosen: str
) -> None:
    assert choose_model({"M1": {"main": first}, "M2": {"main": second_}}, 0.02) == chosen


def test_the_words_of_the_verdict() -> None:
    def line(low: float, both: float) -> dict[str, Any]:
        return {"lines": {"M1": {"gain_range": [low, 1], "gain_both": [both, 1]}}, "chosen": "M1"}

    def tune(one: float, two: float) -> dict[str, Any]:
        return {
            "all": {"lines": {"M1": {"gain": one}}},
            "without_covid": {"lines": {"M1": {"gain": two}}},
        }

    no = "not shown to be better than the share price"
    assert verdict(line(0.01, 0.01), None) == "adds value on train"
    assert verdict(line(0.01, -0.01), None) == no
    assert verdict(line(0.0, 0.01), None) == no
    assert verdict(line(-0.01, 0.01), tune(0.5, 0.5)) == no
    assert verdict(line(0.01, 0.01), tune(0.1, 0.1)) == "adds value"
    lost = "added value on train, and it did not hold up on tune"
    assert verdict(line(0.01, 0.01), tune(0.1, 0.0)) == lost
    assert not adds_value({"gain_range": None, "gain_both": [1, 2]})


# --- Questions ---


def test_price_strata_keep_years_and_price_groups_apart() -> None:
    jumps = [j for j in JUMPS if j.date.year == 2015][:4]
    levels, groups = [4.0, 4.0, 1.0, 0.0], ["high", "high", "low", "low"]
    rule = Judged([Scored(*x) for x in zip(jumps, levels, groups, strict=True)], [0.1] * 4)
    assert price_strata(rule) == [(2015, 4.0), (2015, 4.0), (2015, 1.0), (2015, 0.0)]
    assert price_strata(rule, "low") == [None, None, (2015, 1.0), (2015, 0.0)]


def test_a_copy_of_the_price_groups_knows_nothing_inside_them() -> None:
    jumps = [j for j in JUMPS if j.date.year >= 2015]
    strata = [(j.date.year, (j.facts["raw_price"] or 0) < 20) for j in jumps]
    levels = [float(cheap) for _, cheap in strata]
    parts = split(strata, levels, [j.bad for j in jumps])
    assert once(parts, len(jumps), pairs_in_order) == pytest.approx(0.5)


def test_place_in_the_year_counts_ties_half() -> None:
    jumps = [j for j in JUMPS if j.date.year == 2015][:4]
    line = of_model([Scored(j, x, "") for j, x in zip(jumps, [1, 2, 2, 3], strict=True)])
    assert places_in_year(line) == [0.125, 0.5, 0.5, 0.875]


def test_mixing_stays_inside_the_group() -> None:
    groups = ["a"] * 50 + ["b"] * 50
    endings = np.array([True] * 20 + [False] * 30 + [True] * 5 + [False] * 45)
    found = mixed(groups, endings, random.Random(1))
    assert [int(found[:50].sum()), int(found[50:].sum())] == [20, 5]
    assert (found != endings).any()


def test_latest_years_and_rank_correlation() -> None:
    assert {j.date.year for j in latest(JUMPS, 2018, 2)} == {2016, 2017, 2018, 2019}
    assert latest(JUMPS, 2018, None) == JUMPS
    assert rank_correlation([1, 2, 3], [5, 6, 90]) == pytest.approx(1)
    assert rank_correlation([1, 2, 3], [4, 4, 4]) is None
    cheap = plain_price(JUMPS[:2])
    assert cheap.levels == [-(j.facts["raw_price"] or 0) for j in JUMPS[:2]]


def test_a_leak_would_be_seen() -> None:
    """If a fact knew the ending, the main score would jump far above luck."""
    leak = [replace(j, facts={**j.facts, "market_return": float(j.bad)}) for j in JUMPS]
    line = walk_model(leak, spec(), FIRST, YEARS)
    score = main_score(count_years(line.scored), 0.2)
    assert score is not None
    assert score > 0.9


def test_the_second_program_imports_nothing_from_the_project_or_the_model_packages() -> None:
    tree = ast.parse(Path("src/exitrisk/proofs/second_model.py").read_text(encoding="utf-8"))
    names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    names += [n.module or "." for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not [n for n in names if n.startswith((".", "exitrisk", "sklearn", "lightgbm"))]


def test_the_walk_of_a_rule_is_that_of_phase_6() -> None:
    work = made_up_work()
    for name in study.RULES:
        ours = study.walk_rule(name, JUMPS, work).scored
        assert ours == walk_forward(name, JUMPS, work.setup.walk())


def test_windows_that_touch_covid_are_left_out() -> None:
    work = made_up_work()
    place = {when: day for day, when in work.setup.dates.items()}
    first, last = work.setup.settings.covid
    days = {
        "before": place[first] - 66, "touches": place[first] - 65,
        "last day": place[last] - 1, "after": place[last],
    }  # fmt: skip
    jumps = [replace(JUMPS[0], stock=name, day=day) for name, day in days.items()]
    assert [jump.stock for jump in study.calm(jumps, work)] == ["before", "after"]


@pytest.mark.parametrize(("train", "tune"), [(True, True), (True, False), (False, True)])
def test_percentages_need_train_and_tune(
    trained: Trained, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, train: bool, tune: bool
) -> None:
    work, jumps = made_up_work(), {"crash": JUMPS[:300], "trapped": full_jumps(2)[:300]}
    content = study.frozen_model(trained.found["chosen"], trained.models, trained.found, "1")
    study.write_frozen(tmp_path / "model.json", content)
    rules = {"crash": learn("R1", JUMPS, NUMBERS), "trapped": learn("trapped", JUMPS, NUMBERS)}
    monkeypatch.setattr(study, "load_frozen", lambda _: rules)
    monkeypatch.setattr(study, "allowed", lambda *_: tune)
    some = replace(trained, found={**trained.found, "percentages": train})
    found = study.study_tune(jumps, jumps, some, tmp_path / "model.json", tmp_path, work)
    assert found["percentages"] is (train and tune)


def test_seeds_differ_and_the_first_is_the_seed_of_the_plan(trained: Trained) -> None:
    work = made_up_work()
    scores = [questions.with_seed(questions.Seeded(n, JUMPS, work)) for n in range(4)]
    assert scores[0] == trained.found["lines"]["M2"]["main"]
    assert len(set(scores)) > 1


def test_mixed_rows_really_are_mixed(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: set[bytes] = set()
    real = fit

    def watched(kind: str, setting: Any, table: Any, *more: Any) -> Any:  # noqa: ANN401
        seen.add(table.tobytes())
        return real(kind, setting, table, *more)

    monkeypatch.setattr(questions, "fit", watched)
    assert questions.order_changes(JUMPS, {2016: {"alpha": 10}}, made_up_work()) < 1e-9
    assert len(seen) == 4


def test_needed_means_that_the_whole_range_is_a_loss(monkeypatch: pytest.MonkeyPatch) -> None:
    jumps, _ = levels_and_rows(1)
    good = of_model([Scored(j, float(j.bad), "") for j in jumps])
    weak = [Scored(j, -float(j.bad), "") for j in jumps]
    monkeypatch.setattr(
        questions, "run_all",
        lambda _, tasks, __: [
            {"M1": weak if t.group == "price" else good.scored, "M2": good.scored} for t in tasks
        ],
    )  # fmt: skip
    found = questions.question_b(JUMPS, {"R1": good, "M1": good, "M2": good}, made_up_work())
    assert [g for g, line in found.items() if line["M1"]["needed"]] == ["price"]
    assert not any(line["M2"]["needed"] for line in found.values())
    monkeypatch.setattr(study.Arena, "ends", lambda *_: [-0.1, 0.1])
    found = questions.question_b(JUMPS, {"R1": good, "M1": good, "M2": good}, made_up_work())
    assert not any(line["M1"]["needed"] for line in found.values())


def test_signs_and_directions_of_the_facts(trained: Trained) -> None:
    found = questions.question_e(JUMPS, trained)
    assert found["raw_price"]["weight"] < 0
    assert found["raw_price"]["same_sign"]
    assert found["raw_price"]["direction"] < 0
    for line in found.values():
        every = [*line["weights_by_year"], line["weight"]]
        assert line["same_sign"] == (min(every) > 0 or max(every) < 0)
    assert not all(line["same_sign"] for line in found.values())
    row = next(x for x in report._part_e(found)[2].splitlines() if "`raw_price`" in x)
    assert "| a lower estimate |" in row


def test_the_worst_misses_crashed_and_stood_low(trained: Trained) -> None:
    found = questions.question_f(trained.judged, "M1", {}, made_up_work())
    places = places_in_year(trained.judged["M1"])
    crashed = sorted(p for p, one in zip(places, trained.judged["M1"].scored, strict=True)
                     if one.jump.bad)  # fmt: skip
    fine = sorted((p for p, one in zip(places, trained.judged["M1"].scored, strict=True)
                   if not one.jump.bad), reverse=True)  # fmt: skip
    assert [row["place"] for row in found["misses"]] == crashed[:4]
    assert [row["place"] for row in found["alarms"]] == fine[:4]
    assert all(row["bad"] for row in found["misses"])
    assert not any(row["bad"] for row in found["alarms"])


@pytest.mark.parametrize(
    ("five", "words"),
    [(0.43, "still improving"), (0.42, "levelled off"), (0.38, "levelled off"),
     (0.37, "got worse")],
)  # fmt: skip
def test_the_words_about_more_years(five: float, words: str) -> None:
    lines = [{"years": n, "scores": {"M1": {"main": 0.4 if n == 3 else five}}} for n in range(1, 6)]
    assert questions.trend(lines, "M1", made_up_work()) == words


def test_shuffles_count_scores_as_good_as_the_real_one() -> None:
    work = made_up_work()
    few = work.settings.model_copy(update={"shuffles": {"M1": 6, "M2": 6, "trapped": 6}})
    work = replace(work, settings=few)
    for real, expected in ((0.0, 6), (1.1, 0)):
        found = questions.shuffle_tests({"M1": (JUMPS, work.spec(LOGISTIC, CRASH_SET), real)}, work)
        assert [found["M1"][k]["as_good"] for k in ("quarter", "year")] == [expected] * 2


def test_beating_luck_needs_both_ranges(trained: Trained, monkeypatch: pytest.MonkeyPatch) -> None:
    both = iter([[0.6, 0.7], [0.4, 0.7]] * 100)
    monkeypatch.setattr(study.Arena, "ends", lambda *_: next(both))
    found = questions.question_a(trained.judged, made_up_work())
    assert not found["M1"]["beats_luck"]


@pytest.mark.parametrize("kind", [LOGISTIC, TREES])
def test_reasons_fit_the_comparison_that_is_shown(kind: str) -> None:
    """The review found reasons that pointed the wrong way against the middle jump."""
    model = learn_model(spec(kind), settings_of(kind, SMALL)[0], JUMPS)
    middle = {line.name: back(line.name, line.fill) for line in model.preparation.lines}
    base, said = model.estimates([middle])[0], 0
    for jump in JUMPS[:150]:
        found = reasons(model, jump.facts)
        for side, sentences in found.items():
            for sentence in sentences:
                own, other = sentence[:-1].split(" (middle jump: ")
                assert own != other
                name = next(
                    n for n, v in jump.facts.items()
                    if n in middle and v is not None and in_words(n, v) == own
                )  # fmt: skip
                if kind == LOGISTIC:
                    changed = model.estimates([{**middle, name: jump.facts[name]}])[0]
                    assert (changed > base) == (side == "higher"), sentence
                said += 1
    assert said > 100


def test_a_fact_at_its_middle_value_is_no_reason() -> None:
    """No locked day is the middle, but the average is above zero. It was given as a reason."""
    rows = [replace(j, facts={**j.facts, "upper_locked_days": 9.0 if n % 4 == 0 else 0.0},
                    bad=n % 4 == 0 or j.bad) for n, j in enumerate(JUMPS)]  # fmt: skip
    model = learn_model(spec(), {"alpha": 1}, rows)
    facts = {**rows[1].facts, "upper_locked_days": 0.0}
    assert not [s for side in reasons(model, facts).values() for s in side if "upper limit" in s]
    facts["upper_locked_days"] = 9.0
    assert any("upper limit on 9 days" in s for s in reasons(model, facts)["higher"])


def test_reasons_start_from_the_middle_and_not_from_the_average(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A value halfway between the two goes the other way if the average is the start."""
    monkeypatch.setattr(model_words, "SMALL_SHARE", 0.0)
    model, seen = learn_model(spec(), {"alpha": 1}, JUMPS), 0
    middle = {line.name: back(line.name, line.fill) for line in model.preparation.lines}
    weights = model.fitted.as_dict()["weights"]
    for line, weight in zip(model.preparation.lines, weights, strict=True):
        half = back(line.name, (line.fill + line.average) / 2)
        found = reasons(model, {**middle, line.name: half})
        side = "higher" if weight * (line.average - line.fill) > 0 else "lower"
        seen += len(found[side])
        assert sum(map(len, found.values())) == len(found[side]), line.name
    assert seen >= 3


def test_a_value_never_seen_is_called_strange() -> None:
    line = learn_line(
        "upper_locked_days", [{"upper_locked_days": float(n)} for n in range(9)], 0.01
    )
    assert [line.outside(value) for value in (0, 8, 9)] == [False, False, True]


def test_dates_are_real() -> None:
    assert date(2013, 1, 1).toordinal() - date(2012, 1, 1).toordinal() == FIRST[2013]
