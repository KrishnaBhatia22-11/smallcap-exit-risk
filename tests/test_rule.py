"""The simple rules, their scores and the walk through time, each against hand-made numbers."""

import ast
import math
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from exitrisk.evaluate import ranking
from exitrisk.evaluate.resample import Resampling
from exitrisk.models import rule as rules
from exitrisk.models.rule import (
    CANDIDATES,
    CARDS,
    CRASH_FACTS,
    Jump,
    Learned,
    MissingFactError,
    RuleNumbers,
    choose,
    easy_number,
    from_dict,
    group_edges,
    learn,
    learning_jumps,
)
from exitrisk.models.walk_forward import (
    Walk,
    ranges,
    score_all,
    shuffle_test,
    shuffled,
    summary,
    walk_forward,
)
from exitrisk.proofs import second_rule as second

NUMBERS = RuleNumbers(window_days=65, high_share=0.2, low_share=0.4, least_in_box=20)


def made_up_jumps(seed: int, years: range = range(2012, 2020), each: int = 120) -> list[Jump]:
    """Jumps on every second day. Cheap shares crash more often."""
    source, jumps = random.Random(seed), []
    for year in years:
        for number in range(each):
            when = date(year, 1, 1) + timedelta(days=number * 360 // each)
            price = math.exp(source.uniform(1.5, 6))
            facts: dict[str, float | None] = {
                "raw_price": round(price, 2),
                "own_return": source.uniform(0.3, 1.5),
                "turnover_multiple": math.exp(source.uniform(-1, 3)),
                "swing_before": source.uniform(0.01, 0.06),
                "turnover_vs_market": math.exp(source.uniform(-3, 3)),
                "upper_locked_days": float(source.choice([0, 0, 1, 4])),
            }
            bad = source.random() < (0.35 if price < 15 else 0.08)
            jumps.append(Jump(f"S{number}", (when - date(2012, 1, 1)).days, when, facts, bad))
    return jumps


def first_days(years: range) -> dict[int, int]:
    return {year: (date(year, 1, 1) - date(2012, 1, 1)).days for year in years}


JUMPS = made_up_jumps(1)
WALK = Walk(first_days(range(2015, 2020)), NUMBERS)


# --- Rounding and cut points ---


@pytest.mark.parametrize(
    ("value", "easy"),
    [(1, 1), (1.2, 1), (1.23, 1.5), (11.9, 10), (12.3, 15), (47, 50), (70, 80), (95, 100),
     (0.13, 0.15), (0.0072, 0.008), (2.4, 2.5), (8.9, 8), (9.0, 10), (350, 400), (340, 300)],
)  # fmt: skip
def test_easy_numbers_are_nearest_by_ratio(value: float, easy: float) -> None:
    assert easy_number(value) == pytest.approx(easy)
    assert second.rounded("raw_price", value) == pytest.approx(easy)


@pytest.mark.parametrize(
    ("name", "value", "easy"),
    [("own_return", 0.624, 0.60), ("own_return", 0.626, 0.65), ("own_return", 1.0, 1.0),
     ("swing_before", 0.0324, 0.03), ("swing_before", 0.0326, 0.035)],
)  # fmt: skip
def test_rise_and_swing_go_to_the_nearest_step(name: str, value: float, easy: float) -> None:
    assert rules.ROUNDING[name](value) == pytest.approx(easy)
    assert second.rounded(name, value) == pytest.approx(easy)


def jump_with(**facts: float | None) -> Jump:
    return Jump("A", 1, date(2012, 1, 2), facts, False)


def test_cut_points_lie_between_places_and_equal_ones_become_one() -> None:
    jumps = [jump_with(raw_price=value) for value in (10.0, 20.0, 30.0, 40.0)]
    assert rules.cut_points(jumps, "raw_price", (0.5,)) == (25.0,)
    assert rules.cut_points(jumps, "raw_price", (0.5, 0.49)) == (25.0,)
    assert rules.cut_points(jumps, "raw_price", (0.8, 0.0)) == (10.0, 30.0)


def test_under_is_strict_and_equal_within_rounding_is_not_under() -> None:
    assert rules.under(9.99, 10)
    assert not rules.under(10, 10)
    assert not rules.under(10 - 1e-10, 10)
    fact = CARDS["R3"][3]
    assert fact.name == "own_return"
    assert fact.holds(0.6, 0.6)
    assert fact.holds(0.1 * 6, 0.6)
    assert not fact.holds(0.59, 0.6)
    assert not CARDS["R3"][0].holds(10, 10)


# --- The candidates ---


def test_the_cards_are_those_of_the_plan() -> None:
    told = {
        name: [(f.name, "low" if f.low else "high") for f in card] for name, card in CARDS.items()
    }
    assert told == {
        "R3": [("raw_price", "low"), ("swing_before", "high"), ("turnover_vs_market", "low"),
               ("own_return", "high")],
        "trapped": [("upper_locked_days", "high"), ("turnover_vs_market", "low")],
    }  # fmt: skip
    shares = {f.name: f.share for f in CARDS["R3"]}
    assert shares == pytest.approx(
        {
            "raw_price": 1 / 3,
            "swing_before": 2 / 3,
            "turnover_vs_market": 1 / 3,
            "own_return": 2 / 3,
        }
    )
    assert CARDS["trapped"][0].fixed == 1.0


def test_the_points_card_by_hand() -> None:
    card = Learned(
        "R3",
        {"raw_price": (15.0,), "swing_before": (0.035,), "turnover_vs_market": (0.5,),
         "own_return": (0.6,)},
    )  # fmt: skip
    worst = {"raw_price": 9.0, "swing_before": 0.05, "turnover_vs_market": 0.1, "own_return": 0.9}
    best = {"raw_price": 90.0, "swing_before": 0.01, "turnover_vs_market": 3, "own_return": 0.4}
    edge = {"raw_price": 15.0, "swing_before": 0.035, "turnover_vs_market": 0.5, "own_return": 0.6}
    assert [card.level(facts) for facts in (worst, best, edge)] == [4, 0, 2]
    for name in worst:
        assert card.level({**best, name: worst[name]}) == 1
        with pytest.raises(MissingFactError, match=name):
            card.level({**best, name: None})
        with pytest.raises(MissingFactError):
            card.level({k: v for k, v in best.items() if k != name})
        with pytest.raises(MissingFactError):
            card.level({**best, name: float("nan")})


def test_price_groups_by_hand() -> None:
    rule = Learned("R1", {"raw_price": (10.0, 20.0, 50.0, 100.0)})
    prices = [5, 10, 19.9, 20, 99, 100, 5000]
    assert [rule.level({"raw_price": p}) for p in prices] == [4, 3, 3, 2, 1, 0, 0]


def test_nine_boxes_learn_their_rate_and_small_boxes_get_the_rate_of_all() -> None:
    jumps = []
    for rise in (0.35, 0.6, 1.0):
        for busy in (1.0, 2.0, 5.0):
            count = {(0.35, 1.0): 19, (1.0, 5.0): 19, (0.35, 5.0): 41, (1.0, 1.0): 41}.get(
                (rise, busy), 30
            )
            crashes = {0.35: 3, 0.6: 6, 1.0: 15}[rise]
            jumps += [
                Jump(
                    "A",
                    n,
                    date(2012, 1, 2),
                    {"own_return": rise, "turnover_multiple": busy},
                    n < crashes,
                )
                for n in range(count)
            ]
    rule = learn("R2", jumps, NUMBERS)
    assert len(rule.boxes) == 9
    every = sum(j.bad for j in jumps) / len(jumps)
    small = rule.box({"own_return": 1.0, "turnover_multiple": 5.0})
    assert rule.boxes[small] == every
    assert rule.cuts == {"own_return": (0.5, 0.75), "turnover_multiple": (1.5, 3.0)}
    assert rule.level({"own_return": 1.0, "turnover_multiple": 1.0}) == 15 / 41
    assert rule.level({"own_return": 0.35, "turnover_multiple": 2.0}) == 0.1
    assert rule.level({"own_return": 0.35, "turnover_multiple": 1.0}) == every


def test_everybody_the_same() -> None:
    rule = learn("R0", JUMPS, NUMBERS)
    assert rule.level({}) == 0
    assert rule.group(0) == "everybody"
    found = summary(walk_forward("R0", JUMPS, WALK), 0.2)
    assert found["main"] == pytest.approx(0.2)
    assert found["auc"] == 0.5
    assert list(found["groups"]) == ["everybody"]


@pytest.mark.parametrize(
    ("counts", "high", "low"),
    [
        # From the top: 5% then 15%, which is nearer to 20%, then 45%, which is not.
        ({4: 5, 3: 10, 2: 30, 1: 35, 0: 20}, 3, 1),
        # The top level alone is too large, and it is still the high group.
        ({4: 60, 3: 20, 2: 20}, 4, 3),
        # One more level is exactly as far away: 10% and 30%. It is not closer, so it stays out.
        ({2: 10, 1: 20, 0: 70}, 2, 0),
        # 80% is exactly as far from 40% as nothing is, so no level is low.
        ({1: 20, 0: 80}, 1, None),
        # Low may never take a level of high.
        ({0: 10}, 0, None),
    ],
)
def test_groups_take_whole_levels(counts: dict[int, int], high: int, low: int | None) -> None:
    levels = [float(level) for level, count in counts.items() for _ in range(count)]
    assert group_edges(levels, 0.2, 0.4) == (high, low)


def test_low_stays_empty_if_a_level_is_further_away_than_nothing() -> None:
    assert group_edges([1.0] * 10 + [0.0] * 90, 0.2, 0.4) == (1.0, None)


# --- Scores ---


def rows(*levels: tuple[float, int, int], year: int = 2015) -> list[ranking.Row]:
    """Level, jumps and bad ones."""
    return [(year, level, n < bad) for level, jumps, bad in levels for n in range(jumps)]


def test_ties_across_the_line_are_split_fairly() -> None:
    # 20 jumps, so 4 are taken: 2 from the top, then 2 of the 8 that are equal.
    years = ranking.by_level(rows((3, 2, 1), (2, 8, 4), (1, 10, 0)))
    assert ranking.main_score(years, 0.2) == pytest.approx((1 + 4 * 2 / 8) / 5)
    # 20% of 7 jumps is 1.4.
    years = ranking.by_level(rows((2, 1, 1), (1, 6, 3)))
    assert ranking.main_score(years, 0.2) == pytest.approx((1 + 3 * 0.4 / 6) / 4)


def test_each_year_has_its_own_line_and_crashes_are_added() -> None:
    both = rows((9, 5, 5), (8, 20, 0)) + rows((2, 5, 1), (1, 20, 4), year=2016)
    assert ranking.main_score(ranking.by_level(both), 0.2) == pytest.approx((5 + 1) / 10)
    assert ranking.main_score(ranking.by_level(rows((1, 5, 0))), 0.2) is None


def test_auc_and_average_precision_by_hand() -> None:
    years = ranking.by_level(rows((3, 2, 1), (2, 2, 1), (1, 4, 0)))
    # Bad ones at 3 and 2. Good ones: one at 3, one at 2, four at 1.
    assert ranking.auc(years) == pytest.approx((5.5 + 4.5) / 12)
    assert ranking.average_precision(years) == pytest.approx((1 / 2 + 2 / 4) / 2)
    other = ranking.by_level(rows((1, 4, 0)))
    assert ranking.auc(other) is None
    assert ranking.average_precision(other) is None


def test_pairs_of_different_years_are_not_compared() -> None:
    both = rows((2, 1, 1), (1, 1, 0)) + rows((9, 3, 0), (8, 1, 1), year=2016)
    assert ranking.auc(ranking.by_level(both)) == pytest.approx(1 / 4)


def test_scores_agree_with_the_second_implementation_on_random_levels() -> None:
    source = random.Random(6)
    for _ in range(40):
        data = [
            (source.choice([2015, 2016]), float(source.randint(0, 4)), source.random() < 0.3)
            for _ in range(source.randint(10, 60))
        ]
        years = ranking.by_level(data)
        other = second.measures(
            [
                {"date": date(y, 1, 1), "level": int(lv), "bad": b, "group": "low"}
                for y, lv, b in data
            ]
        )
        assert ranking.main_score(years, 0.2) == pytest.approx(other["main"])
        assert ranking.auc(years) == pytest.approx(other["auc"])
        assert ranking.average_precision(years) == pytest.approx(other["average_precision"])


# --- Walking forward ---


def test_no_window_of_a_learning_jump_reaches_into_the_test_year() -> None:
    def at(day: int, year: int = 2014) -> Jump:
        return Jump("A", day, date(year, 12, 1), {}, False)

    jumps = [at(100), at(134), at(135), at(136), at(10, 2015)]
    # 134 + 65 = 199 is the day before. 135 + 65 = 200 is the first day of the year.
    assert [j.day for j in learning_jumps(jumps, 2015, 200, NUMBERS)] == [100, 134]


def test_the_endings_of_the_test_year_change_nothing_that_was_learned() -> None:
    turned = [
        Jump(j.stock, j.day, j.date, j.facts, j.bad if j.date.year < 2019 else not j.bad)
        for j in JUMPS
    ]
    for name in CANDIDATES:
        before, after = walk_forward(name, JUMPS, WALK), walk_forward(name, turned, WALK)
        assert [(s.level, s.group) for s in before] == [(s.level, s.group) for s in after]


def test_later_years_change_nothing_for_earlier_ones() -> None:
    for name in CANDIDATES:
        early = [j for j in JUMPS if j.date.year < 2018]
        whole = [s for s in walk_forward(name, JUMPS, WALK) if s.jump.date.year < 2018]
        assert walk_forward(name, early, WALK) == whole


@pytest.mark.parametrize("name", [*CANDIDATES, "trapped"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_second_implementation_agrees(name: str, seed: int) -> None:
    jumps = made_up_jumps(seed)
    plain: list[dict[str, Any]] = [
        {"stock": j.stock, "day": j.day, "date": j.date, "bad": j.bad, **j.facts} for j in jumps
    ]
    other = second.walk(name, plain, dict(WALK.first_days))
    ours = walk_forward(name, jumps, WALK)
    assert [s.group for s in ours] == [r["group"] for r in other]
    assert [s.level for s in ours] == pytest.approx([float(r["level"]) for r in other])
    found, again = summary(ours, 0.2), second.measures(other)
    for key in ("jumps", "bad", "main", "auc", "average_precision"):
        assert found[key] == pytest.approx(again[key])


def test_a_real_pattern_is_found_and_a_shuffle_removes_it() -> None:
    assert summary(walk_forward("R1", JUMPS, WALK), 0.2)["main"] > 0.3
    found = shuffle_test(["R1", "R2"], JUMPS, WALK, 0.2, 60, 5)
    for line in found.values():
        assert line["tries"] == 60
        assert 0.17 < line["average"] < 0.23
    assert found["R1"]["as_good"] <= 2
    # With shuffled endings the words "it held up" come out far too often to prove anything.
    assert 10 < found["R1"]["held_up"] <= 60


def test_shuffling_stays_inside_the_quarter() -> None:
    mixed = shuffled(JUMPS, random.Random(3))
    assert [j.bad for j in mixed] != [j.bad for j in JUMPS]
    assert [(j.stock, j.day, j.facts) for j in mixed] == [(j.stock, j.day, j.facts) for j in JUMPS]
    for quarter in {j.quarter for j in JUMPS}:
        assert sum(j.bad for j in mixed if j.quarter == quarter) == sum(
            j.bad for j in JUMPS if j.quarter == quarter
        )


def test_ranges_rank_the_drawn_jumps_again() -> None:
    scored = {name: walk_forward(name, JUMPS, WALK) for name in ("R0", "R1")}
    how = Resampling(400, 0.025, 11)
    found = ranges(scored, "R1", 0.2, how)
    main, gap = found["R1"]["main"], found["R0"]["difference"]
    assert main is not None
    assert gap is not None
    assert main.low < summary(scored["R1"], 0.2)["main"] < main.high
    assert gap.high < 0
    zero = found["R0"]["main"]
    assert zero is not None
    assert (zero.low, zero.high) == pytest.approx((0.2, 0.2))
    assert found["R1"]["difference"] is None
    plain = [{"date": s.jump.date, "bad": s.jump.bad, "level": s.level} for s in scored["R1"]]
    again = second.rough_range(plain, 400, 3)
    assert (main.low, main.high) == pytest.approx(again, abs=0.03)


def test_one_quarter_has_no_range() -> None:
    some = score_all(Learned("R0", {}), JUMPS[:20])
    assert ranges({"R0": some}, None, 0.2, Resampling(10, 0.025, 1))["R0"]["main"] is None


# --- Choosing and saving ---


@pytest.mark.parametrize(
    ("scores", "chosen"),
    [
        ((0.20, 0.35, 0.22, 0.37), "R1"),  # Exactly 2 points.
        ((0.20, 0.35, 0.22, 0.3701), "R3"),
        ((0.20, 0.21, 0.19, 0.22), "R0"),
        ((0.20, 0.30, 0.33, 0.34), "R2"),
    ],
)
def test_the_simplest_rule_within_two_points_is_chosen(
    scores: tuple[float, ...], chosen: str
) -> None:
    named = dict(zip(CANDIDATES, scores, strict=True))
    assert choose(named, 0.02) == chosen
    assert second.choose(named) == chosen


@pytest.mark.parametrize("name", [*CANDIDATES, "trapped"])
def test_a_saved_rule_gives_the_same_answers(name: str) -> None:
    rule = learn(name, JUMPS, NUMBERS)
    again = from_dict(rule.as_dict())
    assert again == rule
    assert score_all(again, JUMPS) == score_all(rule, JUMPS)


def test_no_rule_has_more_facts_than_allowed_and_all_are_features_for_crashes() -> None:
    from exitrisk.features.catalog import CRASH_SET, TRAPPED_SET

    assert set(CRASH_FACTS) <= set(CRASH_SET)
    assert len(CARDS["R3"]) <= 5
    assert len(CARDS["trapped"]) <= 2
    assert {fact.name for fact in CARDS["trapped"]} <= set(TRAPPED_SET)


def test_the_second_implementation_imports_nothing_from_the_project() -> None:
    tree = ast.parse(Path("src/exitrisk/proofs/second_rule.py").read_text(encoding="utf-8"))
    names = [
        str(node.module) if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    ]
    assert not [name for name in names if name.startswith("exitrisk")]
