"""The steps behind the `rule` command: judge on train, freeze, look at tune, compare, explain.

The plan is in docs/rule_plan_phase6.md. Nothing here opens a file of jumps except `load_jumps`,
which asks for one open period through the guarded door.
"""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.provenance import git
from exitrisk.config import Definitions
from exitrisk.evaluate.resample import Resampling
from exitrisk.ingest.download import DataConfig, RuleSettings
from exitrisk.models.inputs import load_training
from exitrisk.models.rule import (
    BOXES,
    CANDIDATES,
    CARDS,
    CRASH_FACTS,
    NEEDS,
    PRICE,
    Jump,
    Learned,
    RuleNumbers,
    choose,
    from_dict,
    learn,
    learning_jumps,
)
from exitrisk.models.walk_forward import (
    Scored,
    Walk,
    held_up,
    ranges,
    score_all,
    summary,
    walk_forward,
)
from exitrisk.proofs import second_rule as second
from exitrisk.reporting.outcome_results import ends

VERSION = "rule-v1"
TRAPPED_CARD = "trapped"
ANSWERS = {"crash": "future_crashed", "trapped": "future_trapped"}
SMALLEST = 1e-9
# What is possible for a jump. Everything else is 0 or more.
POSSIBLE = {"own_return": (0.5, math.inf), "upper_locked_days": (0.0, 30.0)}
WORDS = {
    "raw_price": ("The price of one share is under Rs {cut:g}", "Rs {cut:g} or more"),
    "swing_before": ("", "Its usual daily swing before the rise was {cut:.1%} or more"),
    "turnover_vs_market": (
        "Its normal daily trading is under {cut:g} times that of the middle small stock",
        "",
    ),
    "own_return": ("", "It rose by {cut:.0%} or more in the 30 trading days"),
    "upper_locked_days": ("", "It was locked at its upper limit on {cut:g} day or more"),
}


class FrozenRuleError(RuntimeError):
    """The frozen rule is not in Git, or it is not what train gives."""


@dataclass(frozen=True)
class Setup:
    """Everything a run needs besides the jumps."""

    settings: RuleSettings
    numbers: RuleNumbers
    how: Resampling
    dates: dict[int, date]

    def walk(self, without: int | None = None) -> Walk:
        """The test years with their first trading days."""
        first: dict[int, int] = {}
        for day, when in sorted(self.dates.items()):
            if when.year in self.settings.test_years and when.year != without:
                first.setdefault(when.year, day)
        return Walk(first, self.numbers)


def make_setup(config: DataConfig, rules: Definitions, calendar: pl.DataFrame) -> Setup:
    """Collect the numbers of the plan."""
    settings, main = config.rule, config.outcomes
    window = settings.entry_days + rules.outcome.window_days
    return Setup(
        settings,
        RuleNumbers(window, settings.high_share, settings.low_share, settings.least_in_box),
        Resampling(main.resamples, main.tail, main.seed),
        dict(calendar.select("day", "date").iter_rows()),
    )


def load_jumps(
    folder: Path, outcome: str, period: str, setup: Setup, names: Sequence[str] = ()
) -> list[Jump]:
    """The jumps of one open period, through the guarded door. `names` are other facts to load."""
    names = names or (CRASH_FACTS if outcome == "crash" else NEEDS[TRAPPED_CARD])
    data = load_training(folder, ANSWERS[outcome], names, period)
    found = [
        Jump(key["stock_id"], key["day"], key["date"], facts, bool(bad))
        for key, facts, bad in zip(
            data.keys.iter_rows(named=True),
            data.inputs.iter_rows(named=True),
            data.answers,
            strict=True,
        )
    ]
    wrong = [jump for jump in found if setup.dates.get(jump.day) != jump.date]
    if wrong:
        raise ValueError(f"{len(wrong)} jumps have a day that does not fit the calendar")
    return found


def may_touch(jump: Jump, dates: Mapping[int, date], days: int, span_of: tuple[date, date]) -> bool:
    """True if one of the days after the jump, up to the longest window, lies in the span."""
    later = (dates.get(jump.day + step) for step in range(1, days + 1))
    return any(when is not None and span_of[0] <= when <= span_of[1] for when in later)


# --- Train ---


def study_train(crash: list[Jump], trapped: list[Jump], setup: Setup) -> dict[str, Any]:
    """Judge every candidate by walking forward, choose one, and learn it on all of train."""
    settings, walk = setup.settings, setup.walk()
    scored = {name: walk_forward(name, crash, walk) for name in CANDIDATES}
    found = {name: summary(rows, settings.top_share) for name, rows in scored.items()}
    chosen = choose({name: line["main"] for name, line in found.items()}, settings.within)
    _add_ranges(found, scored, chosen, setup)
    card = {TRAPPED_CARD: walk_forward(TRAPPED_CARD, trapped, walk)}
    card_found = {TRAPPED_CARD: summary(card[TRAPPED_CARD], settings.top_share)}
    _add_ranges(card_found, card, None, setup)
    low = found[chosen]["range"]
    return {
        "candidates": found,
        "chosen": chosen,
        "works": chosen != "R0" and low is not None and low[0] > settings.top_share,
        "trapped": card_found[TRAPPED_CARD],
        "learned": {name: learn(name, crash, setup.numbers).as_dict() for name in CANDIDATES},
        "learned_trapped": learn(TRAPPED_CARD, trapped, setup.numbers).as_dict(),
        "trapped_learned_from": _size(trapped),
        "trapped_first_year": _size(
            learning_jumps(
                trapped, min(walk.first_days), min(walk.first_days.values()), setup.numbers
            )
        ),
        "by_year_cuts": {
            str(year): _cuts_of_year(crash, chosen, year, first, setup)
            for year, first in walk.first_days.items()
        },
        "without_year": [
            leave_out(year, crash, setup)
            for year in range(min(j.date.year for j in crash), max(j.date.year for j in crash) + 1)
        ],
    }


def _size(jumps: Sequence[Jump]) -> list[int]:
    return [len(jumps), sum(jump.bad for jump in jumps)]


def _cuts_of_year(
    jumps: list[Jump], name: str, year: int, first: int, setup: Setup
) -> dict[str, Any]:
    known = learning_jumps(jumps, year, first, setup.numbers)
    return {"learned_from": len(known), **learn(name, known, setup.numbers).as_dict()}


def _add_ranges(
    found: dict[str, dict[str, Any]],
    scored: Mapping[str, Sequence[Scored]],
    chosen: str | None,
    setup: Setup,
) -> None:
    for name, line in ranges(scored, chosen, setup.settings.top_share, setup.how).items():
        found[name]["range"] = ends(line["main"])
        found[name]["against_chosen"] = ends(line["difference"])


def leave_out(year: int, jumps: list[Jump], setup: Setup) -> dict[str, Any]:
    """Main scores and choice if one year had never been there."""
    some = [jump for jump in jumps if jump.date.year != year]
    walk, share = setup.walk(without=year), setup.settings.top_share
    scores = {name: summary(walk_forward(name, some, walk), share)["main"] for name in CANDIDATES}
    return {"year": year, "scores": scores, "chosen": choose(scores, setup.settings.within)}


# --- The frozen rule ---


def frozen_text(train: dict[str, Any], rules_version: str) -> str:
    """The file of the frozen rule. It holds no time and no commit, so it can be made again."""
    content = {
        "version": VERSION,
        "rules_version": rules_version,
        "learned_on": "all main crash jumps of 2012 to 2019",
        "crash": train["learned"][train["chosen"]],
        "trapped": train["learned_trapped"],
        "note": "Risk for a buyer after a sharp rise. It does not show that anybody manipulated a "
        "stock. The trapped card rests on few cases.",
    }
    return json.dumps(content, indent=1) + "\n"


def frozen_commit(path: Path, version: str = VERSION) -> dict[str, str]:
    """Commit and time of a frozen file. The tag must hold exactly the same file."""
    name = path.as_posix()
    if git("status", "--porcelain", "--", name):
        raise FrozenRuleError(f"{name} has changes that are not committed")
    found = git("log", "-1", "--format=%H %cI", "--", name)
    if not found:
        raise FrozenRuleError(f"{name} is not in Git")
    if not git("tag", "--list", version):
        raise FrozenRuleError(f"the tag {version} is missing")
    if json.loads(git("show", f"{version}:{name}")) != json.loads(path.read_text("utf-8")):
        raise FrozenRuleError(f"{name} is not the file of the tag {version}")
    commit, when = found.split()
    return {"commit": commit, "committed": when}


def check_frozen(path: Path, text: str) -> None:
    """The frozen file must be exactly what train gives today."""
    if json.loads(path.read_text(encoding="utf-8")) != json.loads(text):
        raise FrozenRuleError(
            f"{path.as_posix()} is not what train gives today. Nothing was opened"
        )


def load_frozen(path: Path) -> dict[str, Learned]:
    """The frozen crash rule and trapped card."""
    saved = json.loads(path.read_text(encoding="utf-8"))
    return {name: from_dict(saved[name]) for name in ("crash", "trapped")}


# --- The one look at tune ---


def study_tune(
    crash: list[Jump], trapped: list[Jump], train: dict[str, Any], frozen: Path, setup: Setup
) -> dict[str, Any]:
    """Score tune with the frozen rules, with and without Covid windows."""
    rules = load_frozen(frozen)
    others = {name: from_dict(train["learned"][name]) for name in CANDIDATES}
    others[train["chosen"]] = rules["crash"]
    found: dict[str, Any] = {}
    for label, keep in (("all", False), ("without_covid", True)):
        some, stuck = (
            [j for j in jumps if not (keep and _covid(j, setup))] for jumps in (crash, trapped)
        )
        scored = {name: score_all(rule, some) for name, rule in others.items()}
        lines = {name: summary(rows, setup.settings.top_share) for name, rows in scored.items()}
        _add_ranges(lines, scored, train["chosen"], setup)
        card = {TRAPPED_CARD: score_all(rules["trapped"], stuck)}
        card_line = {TRAPPED_CARD: summary(card[TRAPPED_CARD], setup.settings.top_share)}
        _add_ranges(card_line, card, None, setup)
        found[label] = {"candidates": lines, "trapped": card_line[TRAPPED_CARD]}
    both = [found[label]["candidates"][train["chosen"]] for label in found]
    found["held_up"] = all(held_up(line, setup.settings.top_share) for line in both)
    found["few"] = any(line["bad"] < setup.settings.few for line in both)
    return found


def _covid(jump: Jump, setup: Setup) -> bool:
    return may_touch(jump, setup.dates, setup.numbers.window_days, setup.settings.covid)


def begin_look(path: Path, commit: str, frozen: dict[str, str]) -> dict[str, Any]:
    """Write down that tune is opened, before it is. An older record is never replaced.

    A look that broke off can only be finished by the same code.
    """
    if path.exists():
        record: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        if record["numbers"] is None and record["commit"] != commit:
            raise FrozenRuleError(
                f"{path.as_posix()}: the look broke off with commit {record['commit'][:7]}. Other "
                "code may not finish it. The owner must decide"
            )
        return record
    if git("log", "-1", "--format=%h", "--", path.as_posix()):
        raise FrozenRuleError(f"{path.as_posix()} is missing, but Git knows it. Tune was opened")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    record = {"commit": commit, "looked_utc": now, "frozen": frozen, "numbers": None}
    _write_look(path, record)
    return record


def end_look(path: Path, record: dict[str, Any], tune: dict[str, Any]) -> dict[str, Any]:
    """Keep the numbers of the first look. A later run only says whether it got the same."""
    plain = json.loads(json.dumps(tune))
    if record["numbers"] is None:
        record = {**record, "numbers": plain}
        _write_look(path, record)
    return {**record, "same_numbers": record["numbers"] == plain}


def _write_look(path: Path, record: dict[str, Any]) -> None:
    text = json.dumps(record, indent=1, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# --- The second implementation ---


def plain_rows(jumps: Sequence[Jump]) -> list[dict[str, Any]]:
    """The jumps as plain dictionaries, for the second implementation."""
    return [
        {"stock": j.stock, "day": j.day, "date": j.date, "bad": j.bad, **j.facts} for j in jumps
    ]


class Compare:
    """Counts the answers that were compared, and keeps the ones that differ."""

    def __init__(self) -> None:
        self.compared = 0
        self.wrong: list[str] = []

    def one(self, name: str, ours: Any, other: Any) -> None:  # noqa: ANN401
        """Equal, or for numbers closer than rounding."""
        self.compared += 1
        if isinstance(ours, float | int) and other is not None and not isinstance(other, str):
            same = abs(float(ours) - float(other)) <= SMALLEST
        else:
            same = ours == other
        if not same:
            self.wrong.append(f"{name}: {ours} against {other}")

    def learned(self, name: str, ours: dict[str, Any], other: dict[str, Any]) -> None:
        """Cut points, boxes and groups of one learned rule."""
        for fact, cuts in ours["cuts"].items():
            self.one(f"{name} {fact}", len(cuts), len(other["points"][fact]))
            for left, right in zip(cuts, other["points"][fact], strict=False):
                self.one(f"{name} {fact}", left, right)
        self.one(f"{name} facts", sorted(ours["cuts"]), sorted(other["points"]))
        self.one(f"{name} boxes", sorted(ours["boxes"]), sorted(other["boxes"]))
        for box, rate in ours["boxes"].items():
            self.one(f"{name} box {box}", rate, other["boxes"].get(box))
        self.one(f"{name} high", ours["high_from"], other["high"])
        self.one(f"{name} low", ours["low_to"], other["low"])

    def scored(self, name: str, ours: Sequence[Scored], other: list[dict[str, Any]]) -> None:
        """Level and group of each jump."""
        theirs = {(row["stock"], row["day"]): row for row in other}
        self.one(f"{name} jumps", len(ours), len(other))
        for one in ours:
            row = theirs.get((one.jump.stock, one.jump.day), {"level": None, "group": None})
            self.one(f"{name} {one.jump.stock} {one.jump.day}", one.level, row["level"])
            self.one(f"{name} {one.jump.stock} {one.jump.day}", one.group, row["group"])

    def measured(self, name: str, ours: dict[str, Any], other: dict[str, Any]) -> None:
        """Every measure of one rule."""
        for key in ("jumps", "bad", "main", "auc", "average_precision"):
            self.one(f"{name} {key}", ours[key], other[key])
        self.one(f"{name} groups", sorted(ours["groups"]), sorted(other["groups"]))
        for group, line in ours["groups"].items():
            for key in ("jumps", "bad"):
                self.one(f"{name} {group} {key}", line[key], other["groups"][group][key])


def compare_train(
    crash: list[Jump], trapped: list[Jump], train: dict[str, Any], setup: Setup, check: Compare
) -> None:
    """Everything on train again, by the second implementation."""
    walk, rows, scores = setup.walk(), plain_rows(crash), {}
    first = dict(sorted(walk.first_days.items()))
    for name in CANDIDATES:
        other = second.walk(name, rows, first)
        check.scored(name, walk_forward(name, crash, walk), other)
        check.measured(name, train["candidates"][name], second.measures(other))
        check.learned(name, train["learned"][name], second.learned(name, rows))
        scores[name] = second.main_score(other) or 0.0
    check.one("the choice", train["chosen"], second.choose(scores))
    stuck = plain_rows(trapped)
    other = second.walk(TRAPPED_CARD, stuck, first)
    check.scored(TRAPPED_CARD, walk_forward(TRAPPED_CARD, trapped, walk), other)
    check.measured(TRAPPED_CARD, train["trapped"], second.measures(other))
    check.learned(TRAPPED_CARD, train["learned_trapped"], second.learned(TRAPPED_CARD, stuck))
    for line in train["without_year"]:
        some = [row for row in rows if row["date"].year != line["year"]]
        days = {year: day for year, day in first.items() if year != line["year"]}
        again = {n: second.main_score(second.walk(n, some, days)) or 0.0 for n in CANDIDATES}
        for name in CANDIDATES:
            check.one(f"without {line['year']} {name}", line["scores"][name], again[name])
        check.one(f"without {line['year']}", line["chosen"], second.choose(again))


def compare_ranges(crash: list[Jump], train: dict[str, Any], setup: Setup) -> list[dict[str, Any]]:
    """The ranges again with other draws. They can only be close, not equal."""
    first = dict(sorted(setup.walk().first_days.items()))
    lines = []
    for name in CANDIDATES:
        rows = second.walk(name, plain_rows(crash), first)
        again = second.rough_range(rows, setup.settings.second_draws, setup.how.seed + 1)
        ours = train["candidates"][name]["range"]
        gap = None if ours is None else max(abs(a - b) for a, b in zip(ours, again, strict=True))
        lines.append({"name": name, "ours": ours, "again": list(again), "gap": gap})
    return lines


def compare_tune(
    data: dict[str, dict[str, list[Jump]]], tune: dict[str, Any], setup: Setup, check: Compare
) -> None:
    """Everything on tune again. The second implementation learns on train by itself."""
    low, high = setup.settings.covid
    for outcome, names in (("crash", CANDIDATES), ("trapped", (TRAPPED_CARD,))):
        known, rows = (plain_rows(data[period][outcome]) for period in ("train", "tune"))
        inside = {day for day, when in setup.dates.items() if low <= when <= high}
        window = second.WINDOW
        calm = [r for r in rows if not inside & set(range(r["day"] + 1, r["day"] + window + 1))]
        for name in names:
            part = second.learned(name, known)
            for label, some in (("all", rows), ("without_covid", calm)):
                line = tune[label]
                ours = line["candidates"][name] if outcome == "crash" else line["trapped"]
                check.measured(
                    f"tune {name}", ours, second.measures(second.apply(name, part, some))
                )


# --- In words ---


def in_words(rule: Learned) -> list[str]:
    """What a person has to do, as short lines."""
    if rule.name in CARDS:
        lines = []
        for fact in CARDS[rule.name]:
            text = WORDS[fact.name][0 if fact.low else 1].format(cut=rule.cuts[fact.name][0])
            lines.append(f"{text}: 1 point")
        return lines
    if rule.name == "R1":
        cuts = rule.cuts[PRICE]
        edges = [f"under Rs {cuts[0]:g}"]
        edges += [f"Rs {a:g} to under Rs {b:g}" for a, b in pairwise(cuts)]
        edges.append(f"Rs {cuts[-1]:g} or more")
        levels = [float(len(cuts) - place) for place in range(len(cuts) + 1)]
        return [
            f"Share price {edge}: {rule.group(level)} risk"
            for edge, level in zip(edges, levels, strict=True)
        ]
    if rule.name == "R2":
        return [
            f"Box {box} ({BOXES[0]} group, {BOXES[1]} group): {rate:.1%}, {rule.group(rate)} risk"
            for box, rate in rule.boxes.items()
        ]
    return ["Everybody has the same risk"]


def group_lines(rule: Learned) -> list[str]:
    """Which number of points means which group."""
    if rule.name not in CARDS:
        return []
    most = len(CARDS[rule.name])
    found = []
    for group in ("low", "medium", "high"):
        levels = [str(n) for n in range(most + 1) if rule.group(float(n)) == group]
        if levels:
            found.append(f"{' or '.join(levels)} points: **{group}** risk")
    return found


def same_alone(jumps: Sequence[Jump], outcome: str, path: Path) -> bool:
    """Each jump, scored alone from its facts as text, gets the group that it has in the list."""
    rule = load_frozen(path)[outcome]
    for one in score_all(rule, jumps):
        words = [f"{name}={one.jump.facts[name]!r}" for name in NEEDS[rule.name]]
        line = next(x for x in score_one(read_facts(words), path) if x.startswith(outcome))
        if not line.startswith(f"{outcome}: {one.group} risk"):
            return False
    return True


def score_one(facts: Mapping[str, float], path: Path) -> list[str]:
    """Score one new jump from its facts, with the frozen rule. No data is opened."""
    rules = load_frozen(path)
    lines = []
    for name, rule in rules.items():
        if all(fact in facts for fact in NEEDS[rule.name]):
            level = rule.level(facts)
            lines.append(f"{name}: {rule.group(level)} risk (rule {rule.name}, level {level:g})")
            if rule.name in CARDS:
                for fact, yes in rule.answers(facts).items():
                    lines.append(f"  {fact} = {facts[fact]:g}: {'1 point' if yes else '0 points'}")
        else:
            needed = ", ".join(NEEDS[rule.name])
            lines.append(f"{name}: not scored. It needs {needed}")
    lines.append(
        "Only for a less traded Indian stock that rose by 50% or more in 30 trading days, and 50 "
        "points more than the market, with the facts of the evening of that day. own_return=0.6 "
        "means +60%."
    )
    lines.append(
        "This is a risk for a buyer, seen in old data. It is not a forecast, not advice, and it "
        "does not show that anybody manipulated a stock."
    )
    return lines


def read_facts(words: Sequence[str]) -> dict[str, float]:
    """Read facts such as raw_price=12.5, and refuse what cannot be true."""
    known = {*CRASH_FACTS, *NEEDS[TRAPPED_CARD]}
    facts: dict[str, float] = {}
    for word in words:
        name, sign, text = word.partition("=")
        if name not in known or not sign:
            raise typer.BadParameter(f"{word}: write one of {', '.join(sorted(known))} as name=5")
        if name in facts:
            raise typer.BadParameter(f"{name} is given twice")
        try:
            value = float(text)
        except ValueError as error:
            raise typer.BadParameter(f"{word}: {text} is not a number") from error
        low, high = POSSIBLE.get(name, (0.0, math.inf))
        whole = name != "upper_locked_days" or value.is_integer()
        fits = math.isfinite(value) and low <= value <= high and whole
        if not fits or (name == PRICE and value == 0):
            raise typer.BadParameter(f"{word}: {name} cannot have this value for a jump")
        facts[name] = value
    return facts
