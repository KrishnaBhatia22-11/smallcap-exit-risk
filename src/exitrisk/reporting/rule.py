"""The `rule` command: learn, compare and freeze a simple rule, and look at tune once.

The first run uses train only and writes the frozen rule. Once that file is in Git, the next run may
open tune. The plan is in docs/rule_plan_phase6.md.
"""

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.provenance import committed_version, first_run
from exitrisk.config import load_definitions
from exitrisk.ingest.download import DataConfig, RuleSettings, load_data_config
from exitrisk.jumps.build import test_start
from exitrisk.models.inputs import checksums
from exitrisk.models.rule import CANDIDATES, Jump, Learned, from_dict
from exitrisk.models.walk_forward import shuffle_test
from exitrisk.reporting.features import COPY, FOLDER
from exitrisk.reporting.outcomes import (
    pct,
    plan_came_first,
    plan_commit,
    rows_table,
    span,
)
from exitrisk.reporting.rule_study import (
    ANSWERS,
    TRAPPED_CARD,
    VERSION,
    Compare,
    Setup,
    check_frozen,
    compare_ranges,
    compare_train,
    compare_tune,
    frozen_commit,
    frozen_text,
    group_lines,
    in_words,
    load_jumps,
    look_once,
    make_setup,
    read_facts,
    score_one,
    study_train,
    study_tune,
)

CONFIG_PATH = Path("config/data.yaml")
PLAN = Path("docs/rule_plan_phase6.md")
FROZEN = Path("config/rule_v1.json")
REPORT = Path("reports/phase6_rule.md")
NUMBERS = Path("reports/phase6_rule.json")
FIRST_RUN = Path("reports/phase6_first_run.json")
LOOK = Path("reports/phase6_tune_look.json")
OUTCOMES = Path("reports/phase4_results.json")
RULE_NAMES = {
    "R0": "R0 everybody the same",
    "R1": "R1 share price",
    "R2": "R2 nine boxes",
    "R3": "R3 points card",
    TRAPPED_CARD: "trapped card",
}


def gate_lines(f: dict[str, Any], settings: RuleSettings) -> list[tuple[bool, str]]:
    """What must be true. A weak rule passes too."""
    proof, low, high = f["proof"], *settings.shuffle_range
    averages = [line["average"] or 0.0 for line in proof["shuffles"].values()]
    gaps = [line["gap"] for line in proof["second_ranges"]]
    lines = [
        (
            plan_came_first(proof["plan"], proof["first"]),
            f"the plan (commit `{proof['plan']['commit'][:7]}`) came before the first run "
            "and was not changed since",
        ),
        (
            all(low <= average <= high for average in averages),
            f"{settings.shuffles:,} shuffles of the endings give between "
            f"{pct(min(averages))} and {pct(max(averages))} on average. Luck is 20%",
        ),
        (
            proof["second"]["compared"] > 0 and proof["second"]["differences"] == 0,
            f"the second implementation agrees: {proof['second']['compared']:,} answers, "
            f"{proof['second']['differences']:,} differences",
        ),
        (
            all(gap is not None and gap <= settings.second_range_gap for gap in gaps),
            "the ranges of the second implementation, with other draws, differ by at most "
            f"{max(gap or 0.0 for gap in gaps) * 100:.1f} points",
        ),
        (proof["twice_same"], "working everything out twice gives the same numbers"),
        (proof["counts_same"], "the jumps and endings are those of Phases 4 and 5"),
        (
            proof["last_date"] < proof["sealed_from"],
            f"the last jump is from {proof['last_date']}, and the calendar ends before "
            f"{proof['sealed_from']}, where the sealed part starts",
        ),
    ]
    if f["tune"] is not None:
        look = proof["look"]
        frozen = datetime.fromisoformat(look["frozen"]["committed"])
        before = frozen <= datetime.fromisoformat(look["looked_utc"])
        lines += [
            (
                before and look["frozen"] == proof["frozen"],
                f"{VERSION} was in Git (commit `{proof['frozen']['commit'][:7]}`) before tune was "
                "opened, and it was not changed since",
            ),
            (look["same_numbers"], "tune gives the same numbers as in the one look"),
        ]
    return lines


def score_table(lines: dict[str, dict[str, Any]], chosen: str | None) -> str:
    """All rules below each other."""
    return rows_table(
        [
            {
                "rule": RULE_NAMES[name] + (" **(chosen)**" if name == chosen else ""),
                "jumps": line["jumps"],
                "bad endings": line["bad"],
                "found in the riskiest 20%": pct(line["main"]),
                "95% range": span(line["range"]),
                "against the chosen rule": ""
                if name == chosen
                else span(line["against_chosen"], signed=True),
                "AUC": _plain(line["auc"]),
                "average precision": _plain(line["average_precision"]),
            }
            for name, line in lines.items()
        ]
    )


def _plain(value: float | None) -> str:
    return "[X]" if value is None else f"{value:.3f}"


def group_table(rows: Sequence[tuple[str, dict[str, Any]]]) -> str:
    """Rates of the low, medium and high group."""
    found = []
    for name, line in rows:
        for group, numbers in line["groups"].items():
            found.append(
                {
                    "": name,
                    "group": group,
                    "jumps": numbers["jumps"],
                    "bad endings": numbers["bad"],
                    "rate": pct(numbers["rate"]),
                }
            )
    return rows_table(found)


def year_table(line: dict[str, Any]) -> str:
    """The main score of each test year."""
    return rows_table(
        [
            {"year": y, "jumps": n["jumps"], "crashes": n["bad"], "found": pct(n["main"])}
            for y, n in line["by_year"].items()
        ]
    )


def rule_text(rule: Learned) -> str:
    """The rule as a list that a person can follow."""
    return "\n".join(f"- {line}" for line in [*in_words(rule), *group_lines(rule)])


def train_part(f: dict[str, Any], settings: RuleSettings) -> list[str]:
    """Everything that train says."""
    train = f["train"]
    chosen = train["chosen"]
    best = train["candidates"][chosen]
    works = (
        "Its range stays above 20%, so on train it does better than luck"
        if train["works"]
        else "**No rule works** in the sense of the plan: R0 was chosen, or the range of the "
        "chosen rule reaches down to 20%"
    )
    without = [
        {
            "without": line["year"],
            **{name: pct(line["scores"][name]) for name in CANDIDATES},
            "chosen": line["chosen"],
        }
        for line in train["without_year"]
    ]
    cuts = [
        {
            "test year": year,
            "learned from": line["learned_from"],
            "cut points": "; ".join(
                f"{name} {', '.join(f'{cut:g}' for cut in values)}"
                for name, values in line["cuts"].items()
            ),
            "high from": line["high_from"],
            "low to": line["low_to"],
        }
        for year, line in train["by_year_cuts"].items()
    ]
    return [
        "## 3. The candidates on train",
        "Learned on all earlier years, tested on the next one, 2015 to 2019. Luck finds 20%.",
        score_table(train["candidates"], chosen),
        f"Chosen: **{RULE_NAMES[chosen]}**, the simplest one within "
        f"{settings.within * 100:.0f} points of the best. {works}.",
        "### Groups of risk, on the test years",
        group_table([(RULE_NAMES[chosen], best)]),
        "### Year by year",
        year_table(best),
        "### What the chosen rule had learned before each test year",
        rows_table(cuts),
        "### Without one whole year",
        rows_table(without),
    ]


def tune_part(f: dict[str, Any], settings: RuleSettings) -> list[str]:
    """The one look at tune."""
    title = "## 4. The one look at tune"
    tune = f["tune"]
    if tune is None:
        return [title, "[X] Tune was not opened. The frozen rule must be in Git first."]
    chosen, look = f["train"]["chosen"], f["proof"]["look"]
    rows = [(label, tune[key]["candidates"][chosen]) for key, label in TUNE_LABELS.items()]
    words = "It held up" if tune["held_up"] else "It did not hold up"
    few = f" There are fewer than {settings.few} crashes, too few to judge." if tune["few"] else ""
    return [
        title,
        f"Opened on {look['looked_utc']} with commit `{look['commit'][:7]}`, after {VERSION} was "
        "committed. Nothing was changed afterwards. Tune has 7 quarters, so the ranges are rough. "
        "The rules that were not chosen are here for information only.",
        *(
            part
            for key, label in TUNE_LABELS.items()
            for part in (f"### {label}", score_table(tune[key]["candidates"], chosen))
        ),
        "### Groups of risk on tune",
        group_table(rows),
        f"**{words}**: the plan asks for a main score above 20% and a higher crash rate in the "
        f"high group than in the low one, with and without Covid windows.{few}",
    ]


TUNE_LABELS = {"all": "All of tune", "without_covid": "Without Covid windows"}


def trapped_part(f: dict[str, Any]) -> list[str]:
    """The rough card for being trapped."""
    rows = [("train, 2015 to 2019", f["train"]["trapped"])]
    if f["tune"] is not None:
        rows += [
            (f"tune: {label}", f["tune"][key]["trapped"]) for key, label in TUNE_LABELS.items()
        ]
    table = rows_table(
        [
            {
                "": name,
                "jumps": line["jumps"],
                "trapped": line["bad"],
                "found in the riskiest 20%": pct(line["main"]),
                "95% range": span(line["range"]),
                "AUC": _plain(line["auc"]),
                "average precision": _plain(line["average_precision"]),
            }
            for name, line in rows
        ]
    )
    return [
        "## 5. The rough card for being trapped",
        "**Warning: it rests on about 100 trapped cases in train.**",
        rule_text(from_dict(f["train"]["learned_trapped"])),
        table,
        group_table(rows),
    ]


def proof_part(f: dict[str, Any], settings: RuleSettings) -> list[str]:
    """Shuffles and ranges."""
    proof = f["proof"]
    return [
        "## 6. Proofs",
        "### Shuffled endings",
        rows_table(
            [
                {
                    "rule": RULE_NAMES[name],
                    "average": pct(line["average"]),
                    "shuffles as good as the real endings": f"{line['as_good']} of {line['tries']}",
                }
                for name, line in proof["shuffles"].items()
            ]
        ),
        "### The ranges again, with other draws",
        rows_table(
            [
                {"rule": RULE_NAMES[x["name"]], "ours": span(x["ours"]), "again": span(x["again"])}
                for x in proof["second_ranges"]
            ]
        ),
        "## 7. Our guesses",
        guess_table(f, settings),
    ]


def guess_table(f: dict[str, Any], settings: RuleSettings) -> str:
    """Our guesses next to what came out."""
    train, tune, chosen = f["train"], f["tune"], f["train"]["chosen"]
    found = {
        "r1_train": ("main score of R1 on train", train["candidates"]["R1"]["main"]),
        "r2_train": ("main score of R2 on train", train["candidates"]["R2"]["main"]),
        "r3_train": ("main score of R3 on train", train["candidates"]["R3"]["main"]),
        "tune": (
            f"main score of {VERSION} on tune",
            None if tune is None else tune["all"]["candidates"][chosen]["main"],
        ),
        "high_group": (
            "crash rate of the high group on train",
            train["candidates"][chosen]["groups"].get("high", {}).get("rate"),
        ),
        "trapped": ("main score of the trapped card on train", train["trapped"]["main"]),
    }
    rows = []
    for key, (name, value) in found.items():
        low, high = settings.guesses[key]
        right = "[X]" if value is None else "right" if low <= value <= high else "wrong"
        guess = f"{pct(low, 0)} to {pct(high, 0)}"
        rows.append({"question": name, "guess": guess, "found": pct(value), "our guess was": right})
    right = "right" if chosen in ("R1", "R3") else "wrong"
    rows.append(
        {
            "question": "the chosen rule",
            "guess": "R1 or R3",
            "found": chosen,
            "our guess was": right,
        }
    )
    return rows_table(rows)


def build_report(f: dict[str, Any], config: DataConfig) -> str:
    """Put the report together."""
    settings, proof, gate = config.rule, f["proof"], gate_lines(f, config.rule)
    passed = all(ok for ok, _ in gate)
    stage = "" if f["tune"] is not None else " **Tune was not opened yet.**"
    parts = [
        "# Phase 6: a simple rule",
        "It says how risky it was for a **buyer after a sharp rise**. It does not find scams, and "
        "it never shows that anybody manipulated a stock. Made by `uv run exitrisk rule` with "
        f"rules version {proof['rules_version']}, code commit `{proof['commit']}`. The first "
        f"real run used commit `{proof['first']['commit']}`. The plan is "
        f"`docs/rule_plan_phase6.md`.{stage}",
        f"## 1. The rule ({VERSION})",
        rule_text(from_dict(f["train"]["learned"][f["train"]["chosen"]])),
        "Learned on all main crash jumps of 2012 to 2019. Saved in `config/rule_v1.json`.",
        "## 2. Gate",
        f"Gate: **{'PASSED' if passed else 'NOT PASSED'}**. It is about correctness, not about a "
        "good score.",
        "\n".join(f"- {'yes' if ok else '**NO**'}: {text}" for ok, text in gate),
        *train_part(f, settings),
        *tune_part(f, settings),
        *trapped_part(f),
        *proof_part(f, settings),
    ]
    return "\n\n".join(parts) + "\n"


def counts_fit(data: dict[str, dict[str, list[Jump]]], path: Path) -> bool:
    """Every opened period has as many jumps and bad endings as Phase 4 had found."""
    saved = json.loads(path.read_text(encoding="utf-8"))["model"]
    return all(
        (len(jumps), sum(jump.bad for jump in jumps))
        == (saved[outcome][f"{period}_jumps"], saved[outcome][f"{period}_bad"])
        for period, parts in data.items()
        for outcome, jumps in parts.items()
    )


def _open(folder: Path, period: str, setup: Setup) -> dict[str, list[Jump]]:
    return {outcome: load_jumps(folder, outcome, period, setup) for outcome in ANSWERS}


def print_score(words: Sequence[str]) -> None:
    """Score one new jump from facts such as raw_price=12.5. No data is opened."""
    for line in score_one(read_facts(words), FROZEN):
        typer.echo(line)


def run_rule(data_dir: Path) -> None:
    """Judge on train, freeze the rule, and open tune only if the frozen rule is in Git."""
    commit, plan = committed_version(), plan_commit(PLAN)
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    first = first_run(FIRST_RUN, commit, rules.version)
    folder = data_dir / FOLDER
    setup = make_setup(config, rules, pl.read_parquet(data_dir / COPY / "calendar.parquet"))
    data = {"train": _open(folder, "train", setup)}
    crash, trapped = data["train"]["crash"], data["train"]["trapped"]
    train = study_train(crash, trapped, setup)
    typer.echo(f"train: {train['chosen']} was chosen")
    twice = json.dumps(study_train(crash, trapped, setup)) == json.dumps(train)
    text, settings = frozen_text(train, rules.version), config.rule
    look = tune = frozen = None
    check = Compare()
    compare_train(crash, trapped, train, setup, check)
    if FROZEN.exists():
        frozen = frozen_commit(FROZEN)
        check_frozen(FROZEN, text)
        data["tune"] = _open(folder, "tune", setup)
        ours = (data["tune"]["crash"], data["tune"]["trapped"])
        tune = study_tune(*ours, train, FROZEN, setup)
        look = look_once(LOOK, tune, commit, frozen)
        again = study_tune(*ours, train, FROZEN, setup)
        twice = twice and json.dumps(again) == json.dumps(tune)
        compare_tune(data, tune, setup, check)
    else:
        FROZEN.write_text(text, encoding="utf-8", newline="\n")
        typer.echo(f"wrote {FROZEN.as_posix()}. Commit it, and run again to open tune once")
    typer.echo(f"second implementation: {len(check.wrong)} differences in {check.compared:,}")
    walk, share = setup.walk(), settings.top_share
    shuffles = {
        **shuffle_test(CANDIDATES, crash, walk, share, settings.shuffles, setup.how.seed),
        **shuffle_test([TRAPPED_CARD], trapped, walk, share, settings.shuffles, setup.how.seed),
    }
    last = max(jump.date for parts in data.values() for jumps in parts.values() for jump in jumps)
    found = {
        "train": train,
        "tune": tune,
        "proof": {
            "commit": commit,
            "rules_version": rules.version,
            "plan": plan,
            "first": first,
            "frozen": frozen,
            "look": look,
            "twice_same": twice,
            "second": {
                "compared": check.compared,
                "differences": len(check.wrong),
                "examples": check.wrong[:20],
            },
            "second_ranges": compare_ranges(crash, train, setup),
            "shuffles": shuffles,
            "counts_same": counts_fit(data, OUTCOMES),
            "files": checksums(folder),
            "last_date": str(max(last, max(setup.dates.values()))),
            "sealed_from": str(test_start(rules)),
        },
    }
    numbers = json.dumps(found, indent=1, sort_keys=True) + "\n"
    NUMBERS.write_text(numbers, encoding="utf-8", newline="\n")
    REPORT.write_text(build_report(found, config), encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()}")
    if not all(ok for ok, _ in gate_lines(found, settings)):
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
