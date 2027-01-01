"""The `model` command: train, compare with the share price, freeze, and look at tune once.

A normal run uses train only and writes the frozen model. Tune is opened only with `--open-tune`,
and only if the frozen model is in Git and tagged. Later runs show the numbers of that one look. The
plan is in docs/model_plan_phase7.md.
"""

import json
import shutil
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.provenance import committed_version, first_run, git
from exitrisk.config import load_definitions
from exitrisk.features.catalog import CRASH_SET, TRAPPED_SET
from exitrisk.ingest.download import DataConfig, load_data_config
from exitrisk.jumps.build import test_start
from exitrisk.models.inputs import (
    CHECKSUMS,
    FEATURE_FILE,
    LABEL_FILE,
    InputError,
    checksums,
    load_training,
    write_checksums,
)
from exitrisk.models.rule import GROUPS, Jump
from exitrisk.reporting.features import COPY, FOLDER
from exitrisk.reporting.model_charts import FILES, draw_charts
from exitrisk.reporting.model_questions import (
    PLAIN_PRICE,
    question_a,
    question_b,
    question_c,
    question_d,
    question_e,
    question_f,
    shuffle_tests,
)
from exitrisk.reporting.model_second import Check, check_train, check_tune
from exitrisk.reporting.model_study import (
    BASE,
    MODELS,
    ROUGH,
    RULES,
    TUNE,
    VERSION,
    FrozenModelError,
    Trained,
    Work,
    adds_value,
    check_model,
    frozen_model,
    frozen_models,
    nearly_same,
    study_train,
    study_tune,
    verdict,
    write_frozen,
)
from exitrisk.reporting.model_words import (
    NEEDS_ALL,
    in_words,
    read_model_facts,
    score_lines,
)
from exitrisk.reporting.outcomes import (
    pct,
    plan_came_first,
    plan_commit,
    points,
    rows_table,
    span,
)
from exitrisk.reporting.rule import counts_fit, rules_unchanged
from exitrisk.reporting.rule_study import (
    ANSWERS,
    TRAPPED_CARD,
    begin_look,
    end_look,
    frozen_commit,
    load_frozen,
    load_jumps,
    make_setup,
)

CONFIG_PATH = Path("config/data.yaml")
PLAN = Path("docs/model_plan_phase7.md")
FROZEN = Path("config/model_v1.json")
RULE_FILE = Path("config/rule_v1.json")
REPORT = Path("reports/phase7_models.md")
NUMBERS = Path("reports/phase7_models.json")
CHARTS = Path("reports/phase7_charts")
FIRST_RUN = Path("reports/phase7_first_run.json")
LOOK = Path("reports/phase7_tune_look.json")
OUTCOMES = Path("reports/phase4_results.json")
PHASE6 = Path("reports/phase6_rule.json")
FACTS = tuple(dict.fromkeys([*CRASH_SET, *TRAPPED_SET]))
NAMES = {
    "R0": "R0 everybody the same",
    "R1": "R1 share price",
    "R3": "R3 points card",
    "M1": "M1 logistic regression",
    "M2": "M2 LightGBM",
    TRAPPED_CARD: "rough card of Phase 6",
    ROUGH: "rough logistic regression",
    PLAIN_PRICE: "plain price, no groups",
}
LUCK = 0.2
TUNE_LABELS = {"all": "All of tune", "without_covid": "Without Covid windows"}


def in_order(lines: Mapping[str, Any], order: Iterable[str] = ()) -> list[tuple[str, Any]]:
    """Always the same order of rows, whether the numbers were just made or read from a file."""
    return [(name, lines[name]) for name in order or NAMES if name in lines]


def _both(line: Mapping[str, Any], one: str, two: str, signed: bool = False) -> str:
    return (
        f"{span(line[one], signed=signed)} from whole quarters, {span(line[two], signed=signed)} "
        "from quarters and stocks"
    )


def _plain(value: float | None, digits: int = 3) -> str:
    return "[X]" if value is None else f"{value:.{digits}f}"


# --- The gate ---


def gate_lines(f: dict[str, Any], config: DataConfig) -> list[tuple[bool, str]]:
    """What must be true. A weak model passes too."""
    proof, settings = f["proof"], config.model
    low, high = settings.shuffle_range
    lines = [
        (
            plan_came_first(proof["plan"], proof["first"]),
            f"the plan (commit `{proof['plan']['commit'][:7]}`) came before the first run "
            "and was not changed since",
        )
    ]
    for name, line in in_order(proof["shuffles"]):
        quarter, year = line["quarter"]["average"], line["year"]["average"]
        fine = low <= year <= high and quarter >= low
        words = ""
        if quarter > high:
            words = (
                ". **Inside quarters it is above 23%:** the shuffle keeps how bad each quarter "
                "was, and the model can tell the quarters apart. The real score is "
                f"{points(line['real'] - quarter)} points above that average"
            )
        lines.append(
            (
                fine,
                f"{NAMES[name]}: shuffled endings give {pct(quarter)} on average inside quarters "
                f"and {pct(year)} inside years. Luck is 20%{words}",
            )
        )
    lines += [
        (
            all(proof["planted"].values()) and bool(proof["planted"]),
            "a planted future column was refused: " + ", ".join(proof["planted"]),
        ),
        (
            proof["second"]["compared"] > 0 and proof["second"]["differences"] == 0,
            f"the second implementation agrees: {proof['second']['compared']:,} answers, "
            f"{proof['second']['differences']:,} differences. It covers M1 and the rough model "
            "from the facts on, all scores and ranges, and questions A, B, C and D for M1. For M2 "
            "it adds up the finished trees by hand, but it does not train them",
        ),
        (proof["twice_same"], "everything on train comes out the same twice, LightGBM bit by bit"),
        (
            proof["alone_same"],
            "each opened jump, scored alone from the frozen file, gets the same group as in the "
            f"list. Only the {proof['refused_alone']} jumps with a missing fact are refused",
        ),
        (proof["phase6_same"], "R0, R1 and R3 get the scores and ranges of Phase 6"),
        (
            proof["counts_same"],
            "the files of features and labels are those checked in Phase 5, with the jumps and "
            "endings of Phase 4",
        ),
        (proof["rules_same"], "the locked rules equal the tag `definitions-v1.1.0`"),
        (proof["rule_v1_same"], "rule-v1 equals its tag"),
        (
            max(proof["last_jump"], proof["calendar_end"]) < proof["sealed_from"],
            f"the last jump that was opened is from {proof['last_jump']}. The calendar ends on "
            f"{proof['calendar_end']}, and the sealed part starts on {proof['sealed_from']}",
        ),
    ]
    if f["tune"] is not None:
        look = proof["look"]
        frozen = datetime.fromisoformat(look["frozen"]["committed"])
        lines += [
            (
                frozen <= datetime.fromisoformat(look["looked_utc"])
                and look["frozen"] == proof["frozen"],
                f"{VERSION} was in Git (commit `{proof['frozen']['commit'][:7]}`) before tune was "
                "opened, and it was not changed since",
            ),
            (look["same_numbers"], "tune gives the same numbers as in the one look"),
        ]
    return lines


# --- Tables ---


def score_table(lines: Mapping[str, Mapping[str, Any]], chosen: str | None) -> str:
    """All rules and models below each other."""
    return rows_table(
        [
            {
                "": NAMES[name] + (" **(chosen)**" if name == chosen else ""),
                "jumps": line["jumps"],
                "bad endings": line["bad"],
                "found in the riskiest 20%": pct(line["main"]),
                "95% range": span(line["range"]),
                "AUC": _plain(line["auc"]),
                "average precision": _plain(line["average_precision"]),
                "Brier score": _plain(line["calibration"]["brier"], 4),
            }
            for name, line in in_order(lines)
        ]
    )


def gain_table(lines: Mapping[str, Mapping[str, Any]], base: str) -> str:
    """Differences to the share price, or to the rough card."""
    return rows_table(
        [
            {
                f"minus {NAMES[base]}": NAMES[name],
                "difference, points": points(line["gain"]),
                "95% range, quarters": span(line["gain_range"], signed=True),
                "95% range, quarters and stocks": span(line["gain_both"], signed=True),
                "both above zero": "yes" if adds_value(line) else "no",
            }
            for name, line in in_order(lines)
            if name not in (base, "R0")
        ]
    )


def group_table(rows: Sequence[tuple[str, Mapping[str, Any]]]) -> str:
    """Rates of the low, medium and high group."""
    found = []
    for name, line in rows:
        for group in GROUPS:
            n = line["groups"][group]
            found.append(
                {"": name, "group": group, "jumps": n["jumps"], "bad endings": n["bad"],
                 "rate": pct(n["rate"])}
            )  # fmt: skip
    return rows_table(found)


def train_part(f: dict[str, Any]) -> list[str]:
    """The comparison on train."""
    train, chosen = f["train"], f["train"]["chosen"]
    lines, best = train["lines"], train["lines"][f["train"]["chosen"]]
    words = (
        "adds value on train" if train["adds_value"]
        else "not shown to be better than the share price"
    )  # fmt: skip
    size = train["learned_from"]
    above = all(best[key] is not None and best[key][0] > LUCK for key in ("range", "range_both"))
    price, gone = train["A"][chosen]["against_plain_price"], train["left_out"]
    return [
        "## 3. Train: 2015 to 2019, walking forward",
        "All of them on exactly the same jumps. Luck finds 20%. **These scores are flattering:** "
        "we had seen in Phases 4 to 6 how price, rise and swings go with crashes in these same "
        "years. For 2015 the models learned from only "
        f"{size['crash_first_year'][1]} crashes among {size['crash_first_year'][0]} jumps.",
        score_table(lines, chosen),
        gain_table(lines, BASE),
        f"Chosen: **{NAMES[chosen]}**. Within 2 points of each other the logistic regression is "
        f"taken. Verdict on train: **{words}**. "
        + f"Its own range is {_both(best, 'range', 'range_both')}. "
        + ("Both stay above 20%, so it is better than luck in these years." if above
           else "**They do not both stay above 20%, so it is not even shown to beat luck.**"),
        "**Part of the difference comes from R1 itself,** which knows only five price groups. "
        f"Against the plain price without groups the difference is {points(price['main'])} points "
        f"({_both(price, 'main_range', 'main_both', True)}). This line was added after the first "
        "run and decides nothing.",
        f"{gone['crash']} of {gone['every']:,} main jumps of train have no crash answer, "
        f"{gone['crash_test_years']} of them in the test years. Nobody is judged on them. Why, for "
        "example because the stock could not be bought, is counted in "
        "`reports/phase4_outcomes.md`.",
        "![Crashes found](phase7_charts/1_found.png)",
        "![Better than the share price?](phase7_charts/2_against_price.png)",
        "### Groups of risk",
        group_table([(NAMES[BASE], lines[BASE]), (NAMES[chosen], best)]),
        "### Year by year",
        rows_table(
            [
                {"year": year, "jumps": n["jumps"], "crashes": n["bad"],
                 **{NAMES[name]: pct(lines[name]["by_year"][year]["main"])
                    for name in (BASE, *MODELS)}}
                for year, n in best["by_year"].items()
            ]
        ),
        "### The settings that were chosen",
        setting_table(train["choices"]),
        "Chosen again for every test year, only from jumps whose window had closed before it.",
    ]  # fmt: skip


def setting_table(choices: Mapping[str, Any]) -> str:
    """Which setting each year got."""
    years = list(dict.fromkeys(year for lines in choices.values() for year in lines))
    years.sort(key=lambda year: (year == "frozen", year))
    return rows_table(
        [
            {"test year": "the frozen model" if year == "frozen" else year,
             **{NAMES[name]: (lines[year]["setting"]
                              + ("" if lines[year]["years"] else " (too few, fixed)"))
                if year in lines else "-" for name, lines in in_order(choices)}}
            for year in years
        ]
    )  # fmt: skip


def tune_part(f: dict[str, Any]) -> list[str]:
    """The one look at tune."""
    title, tune = "## 4. The one look at tune", f["tune"]
    if tune is None:
        return [title, "[X] Tune was not opened. The frozen model must be in Git first."]
    chosen, look = f["train"]["chosen"], f["proof"]["look"]
    after = (
        "Nothing was changed afterwards." if look["same_numbers"]
        else "**Today's run gave other numbers. These are the ones of the one look.**"
    )  # fmt: skip
    found = [
        title,
        f"Opened on {look['looked_utc']} with commit `{look['commit'][:7]}`, after {VERSION} was "
        f"committed and tagged. {after} Tune has 7 quarters, so the ranges are rough. It is not "
        "new: we had seen R1 and R3 on it. Only the chosen model counts, the other is shown for "
        "information.",
    ]
    for key, label in TUNE_LABELS.items():
        lines = tune[key]["lines"]
        found += [f"### {label}", score_table(lines, chosen), gain_table(lines, BASE)]
    few = " There are fewer than 30 crashes, too few to judge." if tune["few"] else ""
    rows = [
        (f"{NAMES[name]}: {label}", tune[key]["lines"][name])
        for key, label in TUNE_LABELS.items()
        for name in (BASE, chosen)
    ]
    return [
        *found,
        "### Groups of risk on tune",
        group_table(rows),
        f"**The verdict in the end: {f['verdict']}.**{few}",
    ]


def percent_part(f: dict[str, Any], config: DataConfig) -> list[str]:
    """Are the percentages right?"""
    rows = []
    parts = [("train", f["train"])] + ([("tune", f["tune"]["all"])] if f["tune"] else [])
    for name in MODELS:
        for period, part in parts:
            line = part["lines"][name]
            cal, fine = line["calibration"], line["conditions"]
            ratios = [x for x in cal["ratio_by_year"].values() if x is not None]
            gap = max(abs(g["found"] - g["expected"]) for g in cal["groups"])
            rows.append(
                {
                    "": f"{NAMES[name]}, {period}",
                    "found / expected": _mark(_plain(cal["ratio"], 2), fine["all years together"]),
                    "single years": _mark(
                        f"{min(ratios):.2f} to {max(ratios):.2f}", fine["each year"]
                    ),
                    "slope": _mark(_plain(cal["slope"], 2), fine["slope"]),
                    "largest gap of 5 groups, points": _mark(
                        f"{100 * gap:.1f}", fine["five groups"]
                    ),
                }
            )
    allowed = f["tune"]["percentages"] if f["tune"] else f["train"]["percentages"]
    words = (
        "**It may show a percentage.** All four conditions hold on train and on tune."
        if allowed and f["tune"]
        else "**It may only say low, medium or high.** At least one condition of the plan fails."
        if not allowed
        else "On train all four conditions hold. Tune decides."
    )
    chosen = f["train"]["chosen"]
    by_year = [
        {"year": year, "found / expected": _plain(ratio, 2)}
        for _, part in parts
        for year, ratio in part["lines"][chosen]["calibration"]["ratio_by_year"].items()
    ]
    s = config.model
    return [
        "## 6. Are the percentages right?",
        f"All four must hold: found divided by expected {s.ratio_all[0]} to {s.ratio_all[1]}, in "
        f"each year {s.ratio_year[0]} to {s.ratio_year[1]}, slope {s.slope[0]} to {s.slope[1]}, "
        "and at most 5 points in each of five groups. Above 1 means that more crashed than the "
        "model had said.",
        rows_table(rows),
        words,
        f"{NAMES[chosen]}, year by year:",
        rows_table(by_year),
        "![Are the percentages right?](phase7_charts/3_percentages.png)",
    ]


def _mark(text: str, fine: bool) -> str:
    return text if fine else f"{text}, **fails**"


def question_part(f: dict[str, Any]) -> list[str]:
    """Questions A to F."""
    train, chosen = f["train"], f["train"]["chosen"]
    return [
        "## 5. Questions",
        *_part_a(train["A"], chosen),
        *_part_b(train["B"]),
        *_part_c(train),
        *_part_d(train["D"]),
        *_part_e(train["E"]),
        *_part_f(train["F"], chosen),
    ]


def _part_a(a: dict[str, Any], chosen: str) -> list[str]:
    rows = [
        {
            "": NAMES[name],
            "price groups": "all five together" if group == "all" else f"{group} risk by price",
            "jumps": n["jumps"],
            "crashes": n["bad"],
            "AUC inside": _plain(n["auc"]),
            "95% range, quarters": _ends(n["range"]),
            "95% range, quarters and stocks": _ends(n["range_both"]),
        }
        for name, line in in_order(a)
        for group, n in in_order(line["inside"], ("all", *GROUPS))
    ]
    price = a[PLAIN_PRICE]
    more = a[chosen]["against_plain_price"]
    words = (
        "passes the test of the plan: both ranges lie above 0.5, so **it orders jumps better than "
        "luck inside the price groups**"
        if a[chosen]["beats_luck"]
        else "fails the test of the plan: the ranges do not both lie above 0.5, so **it is not "
        "shown to know more than the price**"
    )
    shown = all(
        more[key] is not None and more[key][0] > 0 for key in ("inside_range", "inside_both")
    )
    extra = "**this is shown too**" if shown else "**this is not shown**"
    follows = ", ".join(f"{NAMES[n]} {_plain(a[n]['follows_price'], 2)}" for n in MODELS)
    return [
        "### A. Does it help inside each price group, or only copy the price?",
        "Only pairs of the same test year and the same price group are compared. 0.5 is luck.",
        rows_table(rows),
        f"The chosen model {words}. How closely the order follows the price (1 is a copy): "
        f"{follows}.",
        "**But that test is weak.** The price groups are wide, so the plain price alone still "
        f"orders a little inside them ({_plain(price['inside']['all']['auc'])}). Is the model "
        f"better than that? The difference in AUC is {more['inside']:+.3f}, "
        f"{_ends(more['inside_range'], True)} from whole quarters and "
        f"{_ends(more['inside_both'], True)} from quarters and stocks: {extra}. The reviewer asked "
        "for this after the first run. It decides nothing.",
        f"A check of R1: the plain price without groups finds {pct(price['main'])}, "
        f"{points(price['gain'])} points against R1 ({span(price['gain_range'], signed=True)}).",
    ]


def _ends(ends: list[float] | None, signed: bool = False) -> str:
    if ends is None:
        return "[X]"
    return f"{ends[0]:+.3f} to {ends[1]:+.3f}" if signed else f"{ends[0]:.3f} to {ends[1]:.3f}"


def _part_b(b: dict[str, Any]) -> list[str]:
    rows = [
        {
            "without": group,
            **{
                f"{name} {key}": text
                for name, line in lines.items()
                for key, text in (
                    ("found", pct(line["main"])),
                    ("change, points", points(line["change"])),
                    ("95% range", span(line["range"], signed=True)),
                )
            },
        }
        for group, lines in b.items()
    ]
    needed = [f"{g} ({n})" for g, lines in b.items() for n, x in lines.items() if x["needed"]]
    words = ", ".join(needed) if needed else "none"
    return [
        "### B. Without the price, and without each group of facts",
        "Everything learned again. These models are only a check and can never be chosen.",
        rows_table(rows),
        f"Needed, which means that the whole range lies under zero: **{words}**. Not needed does "
        "not mean useless: several facts say similar things and can stand in for each other. And "
        f"among {sum(map(len, b.values()))} comparisons one can stand out by luck alone.",
    ]


def _part_c(train: dict[str, Any]) -> list[str]:
    c, base = train["C"], train["lines"][BASE]["main"]
    seeds = sorted(c["seeds"])
    place = sum(score > c["seeds"][0] for score in seeds) + 1
    above = sum(score > base for score in seeds)
    middle = (seeds[len(seeds) // 2] + seeds[(len(seeds) - 1) // 2]) / 2
    rows = [
        {
            "without": str(line["year"]),
            **{NAMES[name]: pct(line["scores"][name]) for name in (BASE, *MODELS)},
            "chosen": line["chosen"],
        }
        for line in c["without_year"]
    ]
    return [
        "### C. Other seeds, and without each year",
        f"M2 with {len(seeds)} seeds: lowest {pct(seeds[0])}, middle {pct(middle)}, highest "
        f"{pct(seeds[-1])}. The seed of the plan, {pct(c['seeds'][0])}, is number {place} from the "
        f"top. {above} of {len(seeds)} are above the share price ({pct(base)}). M1 "
        "has no chance in it: with its rows in other orders no estimate changes by more than "
        f"{c['order_changes']:.0e}. All seeds are judged on the same crashes, so this is no proof "
        "against luck.",
        rows_table(rows),
    ]


def _part_d(d: dict[str, Any]) -> list[str]:
    rows = [
        {
            "learned from": "all years before" if line["years"] is None
            else f"the latest {line['years']}",
            "crashes to learn from": ", ".join(str(bad) for _, bad in line["learned_from"]),
            **{NAMES[name]: pct(x["main"]) for name, x in in_order(line["scores"])},
        }
        for line in d["lines"]
    ]  # fmt: skip
    words = "; ".join(f"{NAMES[name]}: **{text}**" for name, text in in_order(d["words"]))
    bad = d["lines"][0]["scores"][BASE]["bad"]
    return [
        "### D. More training years",
        f"Test years 2017, 2018 and 2019 only, {bad} crashes, so this is rough: one crash is "
        f"{100 / bad:.1f} points. Nobody may pick a number of years from this table.",
        rows_table(rows),
        f"In the words of the plan, 5 years against 3: {words}.",
        "![More years](phase7_charts/4_more_years.png)",
    ]


def _part_e(e: dict[str, Any]) -> list[str]:
    rows = [
        {
            "fact": f"`{name}`",
            "M1: higher values go with": ("a higher" if x["weight"] > 0 else "a lower")
            + " estimate",
            "M1 weight": f"{x['weight']:+.3f}",
            "same sign in all years": "yes" if x["same_sign"] else "**no**",
            "M2: average share": f"{x['share']:.3f}",
            "M2 direction": "[X]" if x["direction"] is None else f"{x['direction']:+.2f}",
        }
        for name, x in sorted(e.items(), key=lambda item: -abs(item[1]["weight"]))
    ]
    return [
        "### E. Which facts go with a higher estimate?",
        "Goes with, **never causes**. Weights are for facts of the same size (one standard "
        "deviation). Facts that say similar things share their weight, so one weight alone can "
        "mislead. Direction: +1 means that a higher value always raises the estimate of M2.",
        rows_table(rows),
    ]


def _part_f(x: dict[str, Any], chosen: str) -> list[str]:
    def table(rows: Sequence[Mapping[str, Any]]) -> str:
        return rows_table(
            [
                {
                    "stock": r["stock"],
                    "day": r["date"],
                    "place in its year": pct(r["place"], 0),
                    "model": r["group"],
                    "share price": r["rule"],
                    "facts": "; ".join(
                        in_words(name, r["facts"][name])
                        for name in ("raw_price", "own_return", "turnover_vs_market")
                    ),
                }
                for r in rows
            ]
        )

    return [
        "### F. Whom does it miss?",
        f"{NAMES[chosen]}, test years of train. Place in its year: 0% is the safest jump of that "
        "year, 100% the riskiest. This says nothing about the companies, only about prices.",
        "**The 10 worst misses:** they crashed, and the model had put them near the bottom.",
        table(x["misses"]),
        "**The 10 worst false alarms:** they did not crash, and the model had put them at the top.",
        table(x["alarms"]),
    ]


def trapped_part(f: dict[str, Any]) -> list[str]:
    """The rough trapped model."""
    train, size = f["train"], f["train"]["learned_from"]
    found = [
        "## 7. The rough model for being trapped",
        "**Warning: rough.** It rests on "
        f"{size['trapped'][1]} trapped among {size['trapped'][0]:,} learning jumps, and for 2015 "
        f"on {size['trapped_first_year'][1]} among {size['trapped_first_year'][0]}. 97% of the "
        "trapped jumps were first locked at a price limit of 2% or 5% (Phase 5B). So it may "
        "only find stocks with narrow limits. It may never show a percentage.",
    ]
    parts = [("train, 2015 to 2019", train["trapped"])]
    if f["tune"] is not None:
        parts += [(f"tune: {label}", f["tune"][k]["trapped"]) for k, label in TUNE_LABELS.items()]
    for label, lines in parts:
        gain = lines[ROUGH]
        words = "better than the rough card" if adds_value(gain) else (
            "not shown to be better than the rough card"
        )  # fmt: skip
        found += [
            f"### {label}",
            score_table(lines, None),
            f"Difference to the card: {points(gain['gain'])} points, quarters "
            f"{span(gain['gain_range'], signed=True)}, quarters and stocks "
            f"{span(gain['gain_both'], signed=True)}: **{words}**.",
        ]
    rows = [(f"rough model, {label}", lines[ROUGH]) for label, lines in parts]
    return [*found, group_table(rows)]


def proof_part(f: dict[str, Any]) -> list[str]:
    """Shuffles and guesses."""
    rows = [
        {
            "": NAMES[name],
            "mixed inside": inside,
            "average": pct(line[inside]["average"]),
            "as good as the real endings": f"{line[inside]['as_good']} of {line[inside]['tries']}",
            "real": pct(line["real"]),
        }
        for name, line in in_order(f["proof"]["shuffles"])
        for inside in ("quarter", "year")
    ]
    return ["## 8. Shuffled endings", rows_table(rows)]


def guess_part(f: dict[str, Any], config: DataConfig) -> list[str]:
    """Our guesses next to what came out."""
    train, tune, chosen = f["train"], f["tune"], f["train"]["chosen"]
    best = train["lines"][chosen]
    found: dict[str, tuple[str, float | None, Callable[[float | None], str]]] = {
        "m1_train": ("main score of M1 on train", train["lines"]["M1"]["main"], pct),
        "m2_train": ("main score of M2 on train", train["lines"]["M2"]["main"], pct),
        "gain_train": ("chosen model minus R1 on train, points", best["gain"], points),
        "tune": (
            "main score of the chosen model on tune",
            None if tune is None else tune["all"]["lines"][chosen]["main"],
            pct,
        ),
        "inside_price": ("AUC inside the price groups", train["A"][chosen]["inside"]["all"]["auc"],
                         _plain),
        "trapped": ("main score of the rough trapped model", train["trapped"][ROUGH]["main"], pct),
    }  # fmt: skip
    rows = []
    for key, (name, value, show) in found.items():
        low, high = config.model.guesses[key]
        right = "[X]" if value is None else "right" if low <= value <= high else "wrong"
        rows.append({"question": name, "guess": f"{show(low)} to {show(high)}",
                     "found": show(value), "our guess was": right})  # fmt: skip
    percentages = f["tune"]["percentages"] if f["tune"] else train["percentages"]
    guess = "not shown to be better than the share price"
    for name, said, came in (
        ("the chosen model", "M1", chosen),
        ("verdict", guess, f["verdict"]),
        ("may it show percentages?", "no", "yes" if percentages else "no"),
    ):
        rows.append({"question": name, "guess": said, "found": came,
                     "our guess was": "right" if said == came else "wrong"})  # fmt: skip
    return ["## 9. Our guesses", rows_table(rows)]


def percent_words(f: dict[str, Any]) -> str:
    """May it show a percentage? Only after train and tune."""
    if not f["train"]["percentages"] or (f["tune"] and not f["tune"]["percentages"]):
        return (
            "Its percentages were not right in later years, so it may only say low, medium or high"
        )
    return (
        "Its percentages were right enough to be shown" if f["tune"]
        else "Its percentages held on train. Tune decides if they may be shown"
    )  # fmt: skip


def answer(f: dict[str, Any]) -> str:
    """The first page, in five lines."""
    train, chosen = f["train"], f["train"]["chosen"]
    best, price = train["lines"][chosen], train["lines"][BASE]
    tune = f["tune"]
    lines = [
        f"**{f['verdict'][0].upper()}{f['verdict'][1:]}.** That is the verdict for the chosen "
        f"model, {NAMES[chosen]}, in the words fixed before the first run",
        f"2015 to 2019: the riskiest 20% by the model held {pct(best['main'])} of the crashes, by "
        f"the share price {pct(price['main'])}. Luck gives 20%. Difference "
        f"{points(best['gain'])} points, range {_both(best, 'gain_range', 'gain_both', True)}. We "
        "had seen these years before, so they flatter",
        "2020 and 2021: [X], not opened yet"
        if tune is None
        else f"2020 and 2021, one look: {pct(tune['all']['lines'][chosen]['main'])} against "
        f"{pct(tune['all']['lines'][BASE]['main'])}. Without Covid windows "
        f"{pct(tune['without_covid']['lines'][chosen]['main'])} against "
        f"{pct(tune['without_covid']['lines'][BASE]['main'])}",
        percent_words(f),
        "Only the sealed years from 2022 on are a real test. Nothing here is a cause or a forecast",
    ]
    return "\n".join(f"{number}. {line}" for number, line in enumerate(lines, 1))


FINAL_TEST = "\n".join(
    (
        "## 10. What goes into the final test",
        "",
        "- `rule-v1` as it is, and `model-v1` as it is, both learned on 2012 to 2019. **model-v1 "
        "is not trained again** for the main comparison",
        "- For information only: the same model with the same settings, trained again on 2012 to "
        "2021, made and tagged before the seal is opened",
        '- "Better than the share price" needs both ranges of the difference above zero, on all '
        "jumps from 2022 on with a complete outcome",
        "- Shown as a whole, and apart before 5 June 2023 and from that day on. The whole decides. "
        "One look",
    )
)


def build_report(f: dict[str, Any], config: DataConfig) -> str:
    """Put the report together."""
    proof, gate = f["proof"], gate_lines(f, config)
    passed = all(ok for ok, _ in gate)
    stage = "" if f["tune"] is not None else " **Tune was not opened yet.**"
    parts = [
        "# Phase 7: does machine learning beat the share price?",
        "It is about the risk for a **buyer after a sharp rise**. It does not find scams, and it "
        "never shows that anybody manipulated a stock. Made by `uv run exitrisk model` with rules "
        f"version {proof['rules_version']}, code commit `{proof['commit']}`. The first real run "
        f"used commit `{proof['first']['commit']}`. The plan is `{PLAN.as_posix()}`.{stage}",
        "## 1. The answer",
        answer(f),
        "## 2. Gate",
        f"Gate: **{'PASSED' if passed else 'NOT PASSED'}**. It is about correctness, not about a "
        "good score.",
        "\n".join(f"- {'yes' if ok else '**NO**'}: {text}" for ok, text in gate),
        *train_part(f),
        *tune_part(f),
        *question_part(f),
        *percent_part(f, config),
        *trapped_part(f),
        *proof_part(f),
        *guess_part(f, config),
        FINAL_TEST,
    ]
    return "\n\n".join(parts) + "\n"


# --- Proofs ---


def planted_columns(folder: Path) -> dict[str, bool]:
    """Try to bring the future in through the door, in three ways. True means refused."""

    def refused(where: Path, names: Sequence[str]) -> bool:
        try:
            load_training(where, ANSWERS["crash"], names, "train")
        except InputError:
            return True
        return False

    found = {"asked for by name": refused(folder, [*CRASH_SET, ANSWERS["crash"]])}
    with tempfile.TemporaryDirectory() as name:
        copy = Path(name)
        for file in (FEATURE_FILE, LABEL_FILE, CHECKSUMS):
            shutil.copy(folder / file, copy / file)
        rows = pl.read_parquet(copy / FEATURE_FILE)
        rows.with_columns(pl.lit(1.0).alias("future_return")).write_parquet(copy / FEATURE_FILE)
        write_checksums(copy)
        found["added to the file"] = refused(copy, CRASH_SET)
        shutil.copy(folder / CHECKSUMS, copy / CHECKSUMS)
        rows.with_columns(pl.col("raw_price") + 1).write_parquet(copy / FEATURE_FILE)
        found["hidden in an honest column"] = refused(copy, CRASH_SET)
    return found


def fact_words(jump: Jump) -> list[str]:
    """The known facts of a jump as a person would type them."""
    return [f"{name}={float(v)!r}" for name in FACTS if (v := jump.facts[name]) is not None]


def scored_alone(
    jumps: Mapping[str, Sequence[Jump]], frozen: Path, config: DataConfig
) -> tuple[bool, int]:
    """Each jump, scored alone from its facts as text, gets the group that it has in the list.

    A jump may only be refused for a missing fact. Also gives how many jumps that were.
    """
    models, same, refused = frozen_models(frozen), True, set()
    starts = {"crash": "crash: ", "trapped": "trapped, rough model: "}
    for outcome, rows in jumps.items():
        for one in models[outcome].score(rows):
            complete = all(one.jump.facts[name] is not None for name in CRASH_SET)
            try:
                lines = score_lines(
                    read_model_facts(fact_words(one.jump), config), frozen, RULE_FILE, LOOK
                )
            except typer.BadParameter as error:
                refused.add((one.jump.stock, one.jump.day))
                same = same and not complete and error.message.startswith(NEEDS_ALL)
                continue
            said = next(line for line in lines if line.startswith(starts[outcome]))
            same = same and complete and said.startswith(f"{starts[outcome]}{one.group} risk")
    return same, len(refused)


def same_as_phase6(f: dict[str, Any], path: Path) -> bool:
    """R0, R1 and R3 on train, and on tune if it is open, equal the report of Phase 6."""
    old = json.loads(path.read_text(encoding="utf-8"))
    pairs = [(f["train"]["lines"], old["train"]["candidates"])]
    if f["tune"] is not None:
        pairs += [(f["tune"][key]["lines"], old["tune"][key]["candidates"]) for key in TUNE]

    return all(
        all(nearly_same(ours[n][key], theirs[n][key])
            for key in ("jumps", "bad", "main", "auc", "average_precision"))
        and nearly_same(ours[n]["range"], theirs[n]["range"])
        for ours, theirs in pairs
        for n in RULES
    )  # fmt: skip


def fingerprint(trained: Trained) -> str:
    """One text for everything that was trained, bit by bit."""
    models = [trained.models[name].as_dict() for name in sorted(trained.models)]
    yearly = [
        model.as_dict()
        for walk in (*trained.walked.values(), trained.rough_walked)
        for _, model in sorted(walk.models.items())
    ]
    text = json.dumps([trained.found, models, yearly], sort_keys=True)
    return sha256(text.encode()).hexdigest()


def rule_v1_unchanged() -> bool:
    """The frozen rule equals its tag."""
    return not git("diff", "--name-only", "rule-v1", "--", RULE_FILE.as_posix())


def stock_names(path: Path) -> dict[tuple[str, int], str]:
    """The symbol of each jump on its day, only to name the rows of question F."""
    rows = pl.read_parquet(path, columns=["stock_id", "day", "symbol"])
    return {(stock, day): symbol for stock, day, symbol in rows.iter_rows()}


def print_model_score(words: Sequence[str]) -> None:
    """Score one new jump from its facts. No data is opened."""
    facts = read_model_facts(words, load_data_config(CONFIG_PATH))
    for line in score_lines(facts, FROZEN, RULE_FILE, LOOK):
        typer.echo(line)


def _open(folder: Path, period: str, work: Work) -> dict[str, list[Jump]]:
    return {
        outcome: sorted(
            load_jumps(folder, outcome, period, work.setup, FACTS),
            key=lambda jump: (jump.day, jump.stock),
        )
        for outcome in ANSWERS
    }


def left_out(folder: Path, jumps: Mapping[str, Sequence[Jump]], work: Work) -> dict[str, Any]:
    """Main jumps of train without an answer. Nobody can be judged on them, so they are counted."""
    every = pl.read_parquet(folder / FEATURE_FILE, columns=["period", "date"])
    dates = every.filter(pl.col("period") == "train")["date"].to_list()
    first = min(work.test_years)
    return {
        "every": len(dates),
        **{name: len(dates) - len(rows) for name, rows in jumps.items()},
        "crash_test_years": sum(day.year >= first for day in dates)
        - sum(jump.date.year >= first for jump in jumps["crash"]),
    }


def shuffled(
    crash: list[Jump], trapped: list[Jump], train: Mapping[str, Any], work: Work
) -> dict[str, Any]:
    """The shuffles for all three models."""
    both = {
        name: (crash, work.spec(kind, CRASH_SET), train["lines"][name]["main"])
        for name, kind in MODELS.items()
    }
    rough = (trapped, work.spec(MODELS["M1"], TRAPPED_SET), train["trapped"][ROUGH]["main"])
    return shuffle_tests({**both, ROUGH: rough}, work)


def open_proofs(
    found: dict[str, Any], data: dict[str, dict[str, list[Jump]]], check: Check,
    config: DataConfig,
) -> dict[str, Any]:  # fmt: skip
    """The proofs that look at every opened jump. Made for train, and again with tune."""
    opened = {name: [j for part in data.values() for j in part[name]] for name in ANSWERS}
    alone, refused = scored_alone(opened, FROZEN, config)
    return {
        "second": {
            "compared": check.compared,
            "differences": len(check.wrong),
            "largest": check.largest,
            "examples": check.wrong[:20],
        },
        "alone_same": alone,
        "refused_alone": refused,
        "phase6_same": same_as_phase6(found, PHASE6),
        "counts_same": counts_fit(data, OUTCOMES),
        "last_jump": str(max(jump.date for rows in opened.values() for jump in rows)),
    }


def stop_if_failed(found: dict[str, Any], config: DataConfig) -> None:
    """Tune may only be opened if everything on train is right."""
    wrong = [text for ok, text in gate_lines(found, config) if not ok]
    if wrong:
        raise FrozenModelError("tune stays closed, because this failed: " + "; ".join(wrong))


def run_model(data_dir: Path, open_tune: bool = False) -> None:
    """Judge on train and freeze the model. Open tune only if asked, or if it was opened before."""
    commit, plan = committed_version(), plan_commit(PLAN)
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    first = first_run(FIRST_RUN, commit, rules.version)
    folder = data_dir / FOLDER
    setup = make_setup(config, rules, pl.read_parquet(data_dir / COPY / "calendar.parquet"))
    work = Work(setup, config.model)
    data = {"train": _open(folder, "train", work)}
    crash, trapped = data["train"]["crash"], data["train"]["trapped"]
    trained = study_train(crash, trapped, work)
    train, chosen = trained.found, trained.found["chosen"]
    typer.echo(f"train: {chosen} was chosen")
    twice = fingerprint(study_train(crash, trapped, work)) == fingerprint(trained)
    content = frozen_model(chosen, trained.models, train, rules.version)
    if not FROZEN.exists():
        write_frozen(FROZEN, content)
        typer.echo(f"wrote {FROZEN.as_posix()}. Commit and tag it. Then --open-tune may open tune")
    check_model(FROZEN, content)
    wanted = open_tune or LOOK.exists()
    frozen = frozen_commit(FROZEN, VERSION) if wanted else None
    names = stock_names(data_dir / COPY / "jumps" / "jumps.parquet")
    train["left_out"] = left_out(folder, data["train"], work)
    train["A"] = question_a(trained.judged, work)
    train["B"] = question_b(crash, trained.judged, work)
    train["C"] = question_c(crash, trained, work)
    train["D"] = question_d(crash, trained, work)
    train["E"] = question_e(crash, trained)
    train["F"] = question_f(trained.judged, chosen, names, work)
    typer.echo("questions A to F are done")
    check = Check()
    check_train(check, crash, trapped, trained, work)
    typer.echo(f"second implementation: {len(check.wrong)} differences in {check.compared:,}")
    found: dict[str, Any] = {"train": train, "tune": None, "verdict": verdict(train, None)}
    found["proof"] = {
        "commit": commit,
        "rules_version": rules.version,
        "plan": plan,
        "first": first,
        "frozen": frozen,
        "look": None,
        "twice_same": twice,
        "fingerprint": fingerprint(trained),
        "shuffles": shuffled(crash, trapped, train, work),
        "planted": planted_columns(folder),
        "files": checksums(folder),
        "rules_same": rules_unchanged(rules.version),
        "rule_v1_same": rule_v1_unchanged(),
        "calendar_end": str(max(setup.dates.values())),
        "sealed_from": str(test_start(rules)),
    }
    found["proof"] |= open_proofs(found, data, check, config)
    if wanted:
        stop_if_failed(found, config)
        record = begin_look(LOOK, commit, frozen or {})
        data["tune"] = _open(folder, "tune", work)
        today = study_tune(data["train"], data["tune"], trained, FROZEN, RULE_FILE, work)
        look = end_look(LOOK, record, today)
        typer.echo("the one look at tune is written down")
        found["tune"] = look.pop("numbers")
        found["verdict"], found["proof"]["look"] = verdict(train, found["tune"]), look
        check_tune(check, data, today, trained, load_frozen(RULE_FILE), work)
        found["proof"] |= open_proofs(found, data, check, config)
    found = json.loads(json.dumps(found, sort_keys=True))
    NUMBERS.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    draw_charts(found, CHARTS, commit)
    REPORT.write_text(build_report(found, config), encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()} and {len(FILES)} charts")
    if not all(ok for ok, _ in gate_lines(found, config)):
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
