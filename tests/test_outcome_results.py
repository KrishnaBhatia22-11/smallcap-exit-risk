"""Count every table of the report again, with plain loops over the saved rows."""

import random
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path
from statistics import mean, median
from typing import Any

import polars as pl
import pytest

from exitrisk.config import DEFINITIONS_PATH
from exitrisk.evaluate.resample import Resampling
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.evaluate.swings import add_swings
from exitrisk.ingest.download import load_data_config
from exitrisk.outcomes.build import JumpList, OpenData, Study, run_study
from exitrisk.outcomes.windows import future_columns
from exitrisk.proofs.cases import KINDS, kind_of, pick_cases
from exitrisk.proofs.fake_jumps import draw_fakes
from exitrisk.proofs.outcome_agreement import compare_windows
from exitrisk.proofs.second_outcomes import read
from exitrisk.reporting import added_later
from exitrisk.reporting import outcome_results as made
from exitrisk.reporting.outcomes import CONFIG_PATH
from tests.helpers import RULES, outcome, path
from tests.stress_market import write_stress

SETTINGS = load_data_config(CONFIG_PATH).outcomes
HOW = Resampling(50, 0.025, 1)
Row = dict[str, Any]


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("results") / "data"


@pytest.fixture(scope="module")
def data(folder: Path) -> OpenData:
    return write_stress(folder, 3)


@pytest.fixture(scope="module")
def study(data: OpenData) -> Study:
    """Random stock-days that play the jumps, each with up to five others of the same day."""
    source = random.Random(5)
    every = data.table.filter(pl.col("traded") & pl.col("day").is_between(30, 560))
    by_day = {
        day[0]: rows.sort("stock_id").rows(named=True)
        for day, rows in every.select(
            "stock_id", "symbol", "day", "date", "last_raw_close"
        ).group_by("day")
    }
    jumps, matches = [], []
    for day in sorted(source.sample(sorted(by_day), 250)):
        rows = by_day[day]
        picked = source.sample(rows, min(len(rows), source.randint(1, 9)))
        for jump in sorted(picked[:3], key=lambda row: str(row["stock_id"])):
            jumps.append(
                {
                    **jump,
                    "period": "train" if day < 200 else "tune",
                    "heavy_3x": source.choice([True, True, False, None]),
                    "late": source.random() < 0.2,
                    "heavy_only_cheap_locks": source.random() < 0.2,
                    "stock_return": source.uniform(0.5, 1.4),
                }
            )
            matches += [
                {
                    "stock_id": jump["stock_id"],
                    "day": day,
                    "date": jump["date"],
                    "rank": rank,
                    "match_id": other["stock_id"],
                }
                for rank, other in enumerate(picked[3 : 3 + source.randint(0, 5)], 1)
            ]
    table = pl.DataFrame(jumps, infer_schema_length=None)
    run = sensitivity_runs(RULES)[0]
    first = run_study(data, table, pl.DataFrame(matches), run, RULES)
    groups = [item.result_group for item in first.jumps.outcomes]
    table = table.with_columns(result_group=pl.Series(groups))
    return run_study(data, table, pl.DataFrame(matches), run, RULES)


@pytest.fixture(scope="module")
def view(study: Study) -> made.View:
    return made.View(study, HOW)


@pytest.fixture(scope="module")
def table(study: Study, data: OpenData) -> list[Row]:
    """One row per jump as it is saved, with the rows of its matches inside."""

    def rows(windows: Any) -> list[Row]:  # noqa: ANN401
        found = [
            {name.removeprefix("future_"): value for name, value in row.items()}
            for row in future_columns(windows, data.market).iter_rows(named=True)
        ]
        groups = [item.result_group for item in windows.outcomes]
        days = windows.days.rows(named=True)
        return [
            {**day, **row, "result_group": group}
            for day, row, group in zip(days, found, groups, strict=True)
        ]

    jumps, matches = rows(study.jumps), rows(study.matches)
    for row in jumps:
        row["matches"] = [
            m for m in matches if (m["jump_stock_id"], m["day"]) == (row["stock_id"], row["day"])
        ]
    return jumps


def used(row: Row) -> bool:
    """In the main rates: a full window, and no reason to leave it out."""
    return row["status"] == "complete" and not (
        row["other_action"] or row["demerger"] or row["price_break"]
    )


def in_main(row: Row) -> bool:
    return used(row) and row["result_group"] == "main" and not row["weekly"]


def rate(table: list[Row], inside: Any, bad: Any) -> Row:  # noqa: ANN401
    """Jumps compared, bad ones, and the difference in plain arithmetic."""
    pairs = [
        (float(bad(row)), mean(float(bad(m)) for m in row["matches"] if inside(m)))
        for row in table
        if inside(row) and any(inside(m) for m in row["matches"])
    ]
    return {
        "jumps": len(pairs),
        "bad": sum(own for own, _ in pairs),
        "rate": mean(own for own, _ in pairs) if pairs else None,
        "match_rate": mean(other for _, other in pairs) if pairs else None,
        "difference": mean(own - other for own, other in pairs) if pairs else None,
    }


def check(found: Row, expected: Row) -> None:
    assert {name: found[name] for name in expected} == pytest.approx(expected)


def crashed(row: Row) -> bool:
    return bool(row["crashed"])


def trapped(row: Row) -> bool:
    return bool(row["trapped"])


def test_the_made_up_list_has_enough_of_everything(table: list[Row]) -> None:
    for period in ("train", "tune"):
        assert sum(used(row) for row in table if row["period"] == period) > 100
    assert sum(used(row) and not row["matches"] for row in table) > 5
    assert sum(used(r) and bool(r["matches"]) and not any(map(used, r["matches"])) for r in table)
    for name in ("crashed", "trapped", "mass_stop", "weekly", "late"):
        assert sum(bool(row[name]) for row in table if used(row)) > 3, name


def test_main_and_trapped(view: made.View, table: list[Row]) -> None:
    for value, inside, bad in ((made.CRASH, used, crashed), (made.TRAPPED, in_main, trapped)):
        found = made.judged(view, value, 30)
        check(found["together"], rate(table, inside, bad))
        for name in ("train", "tune"):
            part = [row for row in table if row["period"] == name]
            check(found[name], rate(part, inside, bad))
    assert made.judged(view, made.CRASH, 10_000)["verdict"] == made.FEW
    assert made.judged(view, made.CRASH, 1)["verdict"] != made.FEW


def test_path_of_the_jumps(view: made.View, table: list[Row]) -> None:
    found = made.path_counts(view)
    for name in ("train", "tune", "together"):
        rows = [row for row in table if name in (row["period"], "together")]
        kept = [row for row in rows if used(row)]
        full = [row for row in rows if row["status"] == "complete"]
        action = [row for row in full if row["other_action"] or row["demerger"]]
        check(
            found[name],
            {
                "jumps": len(rows),
                "not_enterable": sum(row["status"] == "not_enterable" for row in rows),
                "incomplete": sum(row["status"] == "incomplete" for row in rows),
                "corporate_action": len(action),
                "price_break": len(full) - len(action) - len(kept),
                "in_main_rates": len(kept),
                "no_match": sum(not row["matches"] for row in kept),
                "compared": sum(any(map(used, row["matches"])) for row in kept),
                "corporate_action_with_demerger": sum(row["demerger"] for row in action),
                "not_enterable_and_silent": sum(
                    row["status"] == "not_enterable" and row["stop_status"] != "trading"
                    for row in rows
                ),
            },
        )
    matches = made.match_counts(view)
    kept = [m for row in table if used(row) for m in row["matches"]]
    assert matches["matches"] == sum(len(row["matches"]) for row in table)
    assert matches["jump_left_out"] == matches["matches"] - len(kept)
    assert matches["used"] == sum(map(used, kept))


def test_versions(view: made.View, table: list[Row]) -> None:
    found = {(line["version"], line["outcome"]): line for line in made.version_results(view, 30)}

    def full(row: Row) -> bool:
        return bool(row["status"] == "complete")

    def main(row: Row) -> bool:
        return bool(row["result_group"] == "main")

    allowed: dict[str, Any] = {
        "main": used,
        "with_all_excluded": full,
        "without_late_jumps": lambda r: used(r) and not r.get("late"),
        "without_cheap_locks": lambda r: used(r) and not r.get("heavy_only_cheap_locks"),
    }
    for name, inside in allowed.items():
        check(found[name, "crash"]["together"], rate(table, inside, crashed))

        def caught(row: Row, inside: Any = inside) -> bool:  # noqa: ANN401
            return bool(inside(row) and main(row) and not row["weekly"])

        check(found[name, "trapped"]["together"], rate(table, caught, trapped))

    def gone(row: Row) -> bool:
        return bool(row["stop_status"] == "stopped")

    check(
        found["stopped_counts_as_crash", "crash"]["together"],
        rate(table, used, lambda r: crashed(r) or gone(r)),
    )
    check(
        found["stopped_counts_as_crash_without_mass_stops", "crash"]["together"],
        rate(table, lambda r: used(r) and not r["mass_stop"], lambda r: crashed(r) or gone(r)),
    )
    check(
        found["with_weekly_windows", "trapped"]["together"],
        rate(table, lambda r: used(r) and main(r), trapped),
    )
    check(
        found["without_silent_windows", "trapped"]["together"],
        rate(table, lambda r: used(r) and main(r) and not r["weekly_or_silent"], trapped),
    )


def test_breakdowns_and_leaving_out_years(view: made.View, table: list[Row]) -> None:
    found = made.breakdowns(view, SETTINGS)
    for line in found["crash_by_year"]:
        rows = [row for row in table if f"{row['date']:%Y}" == line["name"]]
        check(line, rate(rows, used, crashed))
    names = {True: "heavy activity", False: "no heavy activity", None: "activity unknown"}
    for busy, name in names.items():
        rows = [row for row in table if row["heavy_3x"] is busy]
        line = next(line for line in found["trapped_by_activity"] if line["name"] == name)
        check(line, rate(rows, in_main, trapped))
    edges = {"Rs 10 to Rs 20": (10, 20), "under Rs 10": (0, 10), "Rs 100 and more": (100, 1e9)}
    for name, (low, high) in edges.items():
        rows = [row for row in table if low <= row["last_raw_close"] < high]
        line = next(line for line in found["crash_by_price"] if line["name"] == name)
        check(line, rate(rows, used, crashed))
    rows = [row for row in table if 0.75 <= row["stock_return"] < 1]
    check(found["crash_by_rise"][1], rate(rows, used, crashed))
    for name, lines in found.items():
        assert sum(line["all_jumps"] for line in lines) == sum(
            map(in_main if name.startswith("trapped") else used, table)
        )
    assert "trapped_by_group" not in found
    left = made.leave_out(view)
    for line in left["years"]:
        rows = [row for row in table if f"without {row['date']:%Y}" != line["name"]]
        check(line, rate(rows, used, crashed))
    for month, value in (left["lowest_without_month"], left["highest_without_month"]):
        rows = [row for row in table if f"{row['date']:%Y-%m}" != month]
        assert value == pytest.approx(rate(rows, used, crashed)["difference"])


def test_exits_stops_and_trapped_counts(view: made.View, table: list[Row]) -> None:
    kept = [row for row in table if used(row)]
    items = [i for i, row in zip(view.outcomes, table, strict=True) if used(row)]
    quarters = [q for q, row in zip(view.quarters, table, strict=True) if used(row)]
    found = made.exit_results(items, quarters, HOW, -0.10)
    sold = [row for row in kept if row["exit_gap"] is not None]
    gaps = [row["exit_gap"] for row in sold]
    waits = [row["exit_day"] - row["decision_day"] for row in sold]
    check(
        found,
        {
            "windows": len(kept),
            "decided": sum(row["decision_day"] is not None for row in kept),
            "sold": len(sold),
            "no_exit": sum(row["exit_status"] == "no_exit" for row in kept),
            "no_exit_on_last_day": sum(
                row["exit_status"] == "no_exit" and row["decision_day"] == row["window_end"]
                for row in kept
            ),
            "median_gap": median(gaps),
            "worst_gap": min(gaps),
            "bad_gaps": sum(gap < -0.10 for gap in gaps),
            "bad_share": mean(gap < -0.10 for gap in gaps),
            "sold_next_day": waits.count(1),
            "longest_wait": max(waits),
        },
    )
    assert found["bad_gaps"] > 0
    check(
        made.stop_counts(view.outcomes),
        {
            "windows": len(kept),
            "stopped": sum(row["stop_status"] == "stopped" for row in kept),
            "mass_stop": sum(row["mass_stop"] for row in kept),
            "came_back_later": sum(row["stop_status"] == "came_back_later" for row in kept),
            "still_open": sum(row["stop_status"] == "stop_unconfirmed" for row in kept),
            "stopped_and_crashed": sum(
                row["stop_status"] == "stopped" and crashed(row) for row in kept
            ),
        },
    )
    for group in ("main", "cheap", "earlier"):
        rows = [row for row in kept if row["result_group"] == group]
        daily = [row for row in rows if not row["weekly"]]
        check(
            made.trapped_counts(view.outcomes, group),
            {
                "windows": len(rows),
                "weekly_windows": len(rows) - len(daily),
                "trapped": sum(map(trapped, daily)),
                "trapped_with_weekly": sum(map(trapped, rows)),
                "only_through_silent_tail": sum(
                    bool(row["trapped_from_silent_tail"]) for row in daily
                ),
                "only_through_cheap_locked_days": sum(
                    bool(row["trapped_from_low_confidence"]) for row in daily
                ),
                "only_no_trade_runs": sum(
                    bool(row["no_trade_only_run"]) and not trapped(row) for row in daily
                ),
            },
        )


def test_heavy_activity_and_the_pattern(view: made.View, study: Study, table: list[Row]) -> None:
    heavy = study.jumps.days["heavy_3x"].to_list()
    found = made.split_rates(view, view.lists(made.CRASH)[0], heavy, 1)
    for name in ("train", "tune", "together"):
        rows = [row for row in table if used(row) and name in (row["period"], "together")]
        busy = [row for row in rows if row["heavy_3x"] is True]
        quiet = [row for row in rows if row["heavy_3x"] is False]
        check(
            found[name],
            {
                "with_bad": sum(map(crashed, busy)),
                "with_jumps": len(busy),
                "without_bad": sum(map(crashed, quiet)),
                "without_jumps": len(quiet),
                "difference": mean([*map(crashed, busy)]) - mean([*map(crashed, quiet)]),
            },
        )
    pattern = made.pattern_results(view, heavy, 1)
    known = [row for row in table if in_main(row) and row["heavy_3x"] is not None]
    seen = [row for row in known if row["heavy_3x"] and (crashed(row) or trapped(row))]
    check(pattern["together"], {"jumps_in_group": len(known), "pattern": len(seen)})
    assert pattern["together"]["pattern_share"] == pytest.approx(len(seen) / len(known))
    for group in ("cheap", "earlier"):
        assert pattern[f"count_{group}"] == sum(
            used(r) and r["result_group"] == group and r["heavy_3x"] is True
            and (crashed(r) or trapped(r))
            for r in table
        )  # fmt: skip


def test_winners(view: made.View, table: list[Row]) -> None:
    found = made.winners(view, SETTINGS)
    limits: dict[str, Any] = {
        "higher": lambda row: row["return_at_end"] > 0.05,
        "about_the_same": lambda row: -0.05 <= row["return_at_end"] <= 0.05,
        "lower": lambda row: row["return_at_end"] < -0.05,
    }
    for name, bad in limits.items():
        check(found[name]["together"], rate(table, used, bad))
    for name in ("return_at_end", "highest_rise"):

        def inside(row: Row, name: str = name) -> bool:
            return used(row) and row[name] is not None

        pairs = [
            (row, [m[name] for m in row["matches"] if inside(m)]) for row in table if inside(row)
        ]
        pairs = [(row, others) for row, others in pairs if others]
        own = [row[name] for row, _ in pairs]
        check(
            found[name],
            {
                "jumps": len(own),
                "median": median(own),
                "median_gap": median(row[name] - mean(others) for row, others in pairs),
                "mean": mean(own),
                "match_mean": mean(mean(others) for _, others in pairs),
                "largest": max(own),
                "smallest": min(own),
            },
        )
        # Every jump counts once, so 60 copies of a match of 5 stand for 12 copies of one of 1.
        copies = sorted(v for _, others in pairs for v in others * (60 // len(others)))
        assert found[name]["match_median"] == pytest.approx(median(copies))
        train = median(row[name] for row, _ in pairs if row["period"] == "train")
        assert found[name]["by_period"]["train"] == pytest.approx(train)


def test_similar_swings(view: made.View, study: Study, data: OpenData, table: list[Row]) -> None:
    masks = made.swing_masks(view, data, RULES, SETTINGS)
    swings = add_swings(data.table, RULES, SETTINGS.swing_min_moves)
    known = {(stock, day): value for stock, day, value in swings.iter_rows()}
    for row, mask in zip(table, masks, strict=True):
        own = known.get((row["stock_id"], row["day"]))
        for match, kept in zip(row["matches"], mask, strict=True):
            other = known.get((match["stock_id"], match["day"]))
            near = bool(own and other) and 1 / 1.5 <= own / other <= 1.5  # type: ignore[operator]
            assert kept is near
    assert 0 < sum(map(sum, masks)) < study.matches.days.height


def test_overlaps_matches_that_jump_and_model_counts(
    view: made.View, study: Study, table: list[Row]
) -> None:
    def later(row: Row) -> bool:
        return any(
            other["stock_id"] == row["stock_id"]
            and other["day"] < row["day"]
            and other["entry_day"] is not None
            and other["window_end"] is not None
            and row["entry_day"] is not None
            and row["entry_day"] <= other["window_end"]
            for other in table
        )

    assert made.overlap_count(view) == sum(used(row) and later(row) for row in table) > 0

    def days_of(match: Row) -> range:
        return range(match["day"] + 1, match["window_end"] + 1)

    fake = study.jumps.days.select("stock_id", "day")
    found = made.matches_that_jump(view, JumpList(fake, fake, fake))
    jumps = {(row["stock_id"], row["day"]) for row in table}
    rows = [m for row in table if used(row) for m in row["matches"] if used(m)]
    jumped = [m for m in rows if any((m["stock_id"], d) in jumps for d in days_of(m))]
    assert found == {"used": len(rows), "jumped": len(jumped)}
    assert jumped
    counts = made.model_counts(view, SETTINGS)
    for name, inside, bad in (("crash", used, crashed), ("trapped", in_main, trapped)):
        for period in ("train", "tune"):
            part = [row for row in table if inside(row) and row["period"] == period]
            assert counts[name][f"{period}_jumps"] == len(part)
            assert counts[name][f"{period}_bad"] == sum(map(bad, part))
        line = counts[name]
        have = {period: line[f"{period}_bad"] for period in ("train", "tune")}
        for more, enough in ((0, True), (1, False)):
            for period in have:
                limits = {**have, period: have[period] + more}
                tight = SETTINGS.model_copy(update={"model_cases": limits})
                assert made.model_counts(view, tight)[name]["enough"] is enough
        assert line["enough"] == (line["train_bad"] >= 100 and line["tune_bad"] >= 30)


def test_quarters_half_years_and_months(view: made.View, table: list[Row]) -> None:
    for place, row in enumerate(table):
        year, month = row["date"].year, row["date"].month
        assert view.quarters[place] == f"{year}-Q{(month + 2) // 3}"
        assert view.halves[place] == f"{year}-{str(month > 6).lower()}"
        assert view.months[place] == f"{year}-{month:02}"


def test_fakes_are_drawn_once_per_day_and_only_from_the_pool() -> None:
    day = pl.date(2020, 1, 1)
    used_jumps = pl.DataFrame(
        {"stock_id": ["J1", "J2", "J3"], "day": [5, 5, 9], "period": ["train"] * 3}
    ).with_columns(date=day)
    pool = {5: ["A", "B", "C"], 9: ["D"], 7: ["X"]}
    fakes = draw_fakes(used_jumps, pool, 1)
    assert fakes["day"].to_list() == [5, 5, 9]
    assert fakes["stock_id"].n_unique() == 3
    assert fakes["stock_id"][2] == "D"
    assert set(fakes["stock_id"][:2]) < {"A", "B", "C"}
    assert fakes.equals(draw_fakes(used_jumps, pool, 1))
    seen = {tuple(draw_fakes(used_jumps, pool, seed)["stock_id"]) for seed in range(30)}
    assert len(seen) > 2
    assert draw_fakes(used_jumps, {5: ["A"], 9: []}, 1).height == 1


def test_the_main_range_draws_quarters(view: made.View) -> None:
    def ends(**groups: Any) -> Any:  # noqa: ANN401
        return view.compare(made.CRASH, **groups).difference_range

    assert ends() == ends(groups=view.quarters)
    assert ends() != ends(groups=view.months)


def test_a_choice_of_jumps_also_holds_in_each_period(view: made.View, table: list[Row]) -> None:
    keep = [row["heavy_3x"] is True for row in table]
    found = made.judged(view, made.CRASH, 30, keep)
    for name in ("train", "tune"):
        rows = [row for row in table if row["heavy_3x"] is True and row["period"] == name]
        check(found[name], rate(rows, used, crashed))


def test_few_means_few_jumps_or_few_bad_endings(view: made.View) -> None:
    found = made.judged(view, made.CRASH, 1)["together"]
    assert found["jumps"] > found["bad"] + 1
    bad = int(found["bad"])
    assert made.judged(view, made.CRASH, bad)["verdict"] != made.FEW
    assert made.judged(view, made.CRASH, bad + 1)["verdict"] == made.FEW
    crash = view.lists(made.CRASH)[0]
    lonely = [None if value is None else place > 9 for place, value in enumerate(crash)]
    assert made.split_rates(view, crash, lonely, 30)["verdict"] == made.FEW
    halves = [place % 2 == 0 for place in range(len(crash))]
    assert made.split_rates(view, crash, halves, 30)["verdict"] != made.FEW


def test_the_lower_edge_belongs_to_the_band() -> None:
    found = dict(made.bands([5.0, 10.0, 20.0, 99.0], [10.0, 20.0], "{:g}".format))
    assert found == {
        "under 10": [True, False, False, False],
        "10 to 20": [False, True, False, False],
        "20 and more": [False, False, True, True],
    }


@pytest.mark.parametrize(
    ("difference", "low", "high", "off", "biased"),
    [
        (0.009, -0.01, 0.02, 0, False),
        (0.011, -0.01, 0.02, 0, True),
        (-0.011, -0.02, 0.01, 0, True),
        (0.0, 0.001, 0.02, 4, False),
        (0.0, 0.001, 0.02, 5, True),
        (0.0, -0.02, -0.001, 5, True),
    ],
)
def test_the_line_for_bias(
    difference: float, low: float, high: float, off: int, biased: bool
) -> None:
    def line(span: list[float]) -> dict[str, Any]:
        one = {"difference": difference, "difference_range": span}
        return {"crash": one, "trapped": one}

    sets = [line([low, high])] * off + [line([-0.05, 0.05])] * (20 - off)
    found = made.bias_of(sets, SETTINGS)
    assert found["biased"] is biased
    assert found["ranges_off_crash"] == off
    assert found["average_crash"] == pytest.approx(difference)


def test_at_most_the_wanted_number_of_cases(study: Study) -> None:
    every = Counter(kind_of(item) for item in study.jumps.outcomes)
    for each in (1, 5):
        kinds = Counter(case.kind for case in pick_cases(study, each, 1))
        assert kinds == {kind: min(each, every[kind]) for kind in KINDS}
        for case in pick_cases(study, each, 1):
            assert kind_of(study.jumps.outcomes[case.place]) == case.kind


def test_the_comparison_of_both_methods_sees_every_difference(
    study: Study, data: OpenData, folder: Path
) -> None:
    source = read(folder, DEFINITIONS_PATH)
    place = next(
        n
        for n, item in enumerate(study.jumps.outcomes)
        if item.status == "complete" and item.exit is not None and item.exit.gap is not None
    )
    item = study.jumps.outcomes[place]
    gap = item.exit
    assert gap is not None
    assert gap.gap is not None
    for name, other in {
        "crashed": replace(item, crashed=not item.crashed),
        "trapped": replace(item, trapped=not item.trapped),
        "exit_gap": replace(item, exit=replace(gap, gap=gap.gap + 1e-6)),
        "stop_status": replace(item, stopped="came_back_later"),
        "mass_stop": replace(item, mass_stop=not item.mass_stop),
        "weekly": replace(item, weekly=not item.weekly),
        "result_group": replace(item, result_group="other"),
    }.items():
        outcomes = [*study.jumps.outcomes]
        outcomes[place] = other
        changed = replace(study.jumps, outcomes=outcomes)
        found = compare_windows(changed, data, source, {})
        assert found.differences[name] == 1, name
        assert found.total == 1, name
        assert len(found.examples) == 1


def test_swings_during_the_rise_use_days_t29_to_t() -> None:
    closes = [100.0] * 50 + [110.0] * 60
    days = pl.DataFrame({"stock_id": ["A"] * 110, "day": range(110), "adj_close": closes})
    found = added_later.rise_swings(days, RULES, 30)["rise_swing"].to_list()
    assert found[29] is None
    assert found[49] == 0
    assert found[50] > 0
    assert found[79] > 0
    assert found[80] == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize(
    ("closes", "lower", "since"),
    [
        ([100.0] * 80, (5, 6, 7), [7]),
        ([100.0] * 80, (5, 6, 9, 10, 11, 12), [11]),
        ([100.0] * 5 + [None] * 2 + [100.0] * 73, (7,), [7]),
        # The first run has no locked day, so nobody counts as trapped by it.
        ([100.0] * 5 + [None] * 3 + [100.0] * 72, (20, 21, 22), [22]),
        ([100.0] * 80, (5, 6, 7, 20, 21, 22, 23), [7, 22]),
        ([100.0] * 80, (), []),
        ([100.0] * 80, (59, 60, 61), [61]),
    ],
)
def test_the_day_on_which_a_holder_is_trapped(
    closes: list[float | None], lower: tuple[int, ...], since: list[int]
) -> None:
    item = outcome(closes, lower=lower)
    assert item.entry_day == 1
    assert bool(item.trapped) is bool(since)
    assert added_later.trap_days(path(closes, lower=lower), item, RULES) == since


def test_trapped_below_entry(view: made.View, data: OpenData, table: list[Row]) -> None:
    found = added_later.below_entry(view, data, RULES, 30)
    prices = {
        (stock, day): price
        for stock, day, price in data.table.select("stock_id", "day", "adj_close").iter_rows()
    }

    def traps_below(row: Row) -> list[bool]:
        """Look for the runs again, from the daily rows, and compare each with the entry price."""
        if not trapped(row):
            return []
        days = range(row["entry_day"] + 1, row["window_end"] + 1)
        place = data.market.paths[row["stock_id"]]
        states = "".join(
            "L" if place.is_lower_locked(d) else "-" if place.did_trade(d) else "n" for d in days
        )
        runs = [m.start() for m in re.finditer("[Ln]{3,}", states) if "L" in m.group()]
        last = [
            max(d for s, d in prices if s == row["stock_id"] and d <= days[start + 2])
            for start in runs
        ]
        return [bool(prices[row["stock_id"], day] < row["entry_price"]) for day in last]

    def below(row: Row) -> bool:
        return traps_below(row)[:1] == [True]

    check(found["compared"]["together"], rate(table, in_main, below))
    check(found["any_trap"]["together"], rate(table, in_main, lambda row: any(traps_below(row))))
    assert found["not_below_entry"] == sum(
        in_main(row) and trapped(row) and not below(row) for row in table
    )
    levels = added_later.locked_levels(view, data, RULES)
    assert sum(levels.values()) == found["trapped"] > 0


def test_only_the_first_jump_of_a_stock() -> None:
    assert added_later.first_jumps(["A", "B", "A", "C", "B"]) == [True, True, False, True, False]


def test_the_strongest_quarters(view: made.View, table: list[Row]) -> None:
    found = added_later.concentration(view, 2)
    names = {id(row): quarter for row, quarter in zip(table, view.quarters, strict=True)}
    gaps = Counter[str]()
    for row in table:
        line = rate([row], used, crashed)
        if line["jumps"]:
            gaps[names[id(row)]] += line["difference"]
    top = [name for name, _ in gaps.most_common(2)]
    assert found["quarters"] == top
    assert found["share"] == pytest.approx(sum(gaps[n] for n in top) / sum(gaps.values()))
    check(found["without"], rate([r for r in table if names[id(r)] not in top], used, crashed))
    tune = Counter(names[id(r)] for r in table if used(r) and crashed(r) and r["period"] == "tune")
    assert found["tune_bad"] == tune.total()
    assert found["tune_worst_bad"] == max(tune.values())
