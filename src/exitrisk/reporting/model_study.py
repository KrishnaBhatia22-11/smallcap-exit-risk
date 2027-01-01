"""The steps behind the `model` command: judge on train, choose, freeze, and look at tune.

The plan is in docs/model_plan_phase7.md. Jumps come only from `rule_study.load_jumps`, which asks
for one open period through the guarded door.
"""

import json
import math
import platform
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cached_property
from hashlib import sha256
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any

from exitrisk.evaluate.drawn import (
    Draws,
    Measure,
    Numbers,
    found_at_the_top,
    interval,
    make_draws,
    once,
    over_draws,
    split,
)
from exitrisk.evaluate.resample import Resampling
from exitrisk.features.catalog import CRASH_SET, TRAPPED_SET
from exitrisk.ingest.download import ModelSettings
from exitrisk.models.calibration import Pair, allowed, calibration, conditions
from exitrisk.models.learners import LOGISTIC, TREES, setting_text, settings_of
from exitrisk.models.model import (
    Choice,
    Model,
    Spec,
    Walked,
    final_model,
    read_model,
    walk_model,
)
from exitrisk.models.rule import Jump, Learned, learn, learning_jumps
from exitrisk.models.walk_forward import Scored, score_all, summary
from exitrisk.reporting.outcome_results import ends
from exitrisk.reporting.rule_study import TRAPPED_CARD, Setup, load_frozen, may_touch

VERSION = "model-v1"
RULES = ("R0", "R1", "R3")
MODELS = {"M1": LOGISTIC, "M2": TREES}
BASE = "R1"
ROUGH = "rough model"
PACKAGES = ("scikit-learn", "lightgbm", "numpy", "scipy", "polars")
NUMBER_GAP = 1e-9


class FrozenModelError(RuntimeError):
    """The frozen model is damaged, or it is not what train gives."""


@dataclass(frozen=True)
class Work:
    """Everything a run needs besides the jumps."""

    setup: Setup
    settings: ModelSettings

    @property
    def share(self) -> float:
        """The main score looks at the riskiest 20%."""
        return self.setup.settings.top_share

    @property
    def test_years(self) -> list[int]:
        """2015 to 2019."""
        return self.setup.settings.test_years

    def first_days(self, without: int | None = None) -> dict[int, int]:
        """The first trading day of every year that gets a fold."""
        years = range(self.settings.first_inner_year, max(self.test_years) + 1)
        first: dict[int, int] = {}
        for day, when in sorted(self.setup.dates.items()):
            if when.year in years and when.year != without:
                first.setdefault(when.year, day)
        return first

    def spec(self, kind: str, names: Sequence[str], seed: int | None = None) -> Spec:
        """One model on these facts."""
        return Spec(kind, tuple(names), self.settings, self.setup.numbers.window_days, seed)


@dataclass(frozen=True)
class Judged:
    """What one rule or model said about the test jumps: an order of risk and a percentage."""

    scored: list[Scored]
    chances: list[float]

    @property
    def jumps(self) -> list[Jump]:
        """The jumps, in the same order for every rule and model."""
        return [one.jump for one in self.scored]

    @property
    def levels(self) -> list[float]:
        """The order of risk."""
        return [one.level for one in self.scored]

    def pairs_by_year(self) -> dict[int, list[Pair]]:
        """Percentage and ending, by year."""
        found: dict[int, list[Pair]] = {}
        for one, chance in zip(self.scored, self.chances, strict=True):
            found.setdefault(one.jump.date.year, []).append((chance, one.jump.bad))
        return found


def of_model(scored: list[Scored]) -> Judged:
    """A model orders by its own percentage."""
    return Judged(scored, [one.level for one in scored])


def of_rule(rule: Learned, known: Sequence[Jump], jumps: Sequence[Jump]) -> Judged:
    """A rule says the crash rate of the learning jumps on the same level."""
    levels = [rule.level(jump.facts) for jump in known]
    count = Counter(levels)
    bad = Counter(level for level, jump in zip(levels, known, strict=True) if jump.bad)
    every = sum(jump.bad for jump in known) / len(known)
    scored = score_all(rule, jumps)
    chances = [bad[x.level] / count[x.level] if count[x.level] else every for x in scored]
    return Judged(scored, chances)


def walk_rule(name: str, jumps: Sequence[Jump], work: Work, without: int | None = None) -> Judged:
    """A rule of Phase 6 over the test years."""
    walk, scored, chances = work.setup.walk(without), list[Scored](), list[float]()
    for year, first_day in sorted(walk.first_days.items()):
        test = [jump for jump in jumps if jump.date.year == year]
        known = learning_jumps(jumps, year, first_day, walk.numbers)
        if test and known:
            part = of_rule(learn(name, known, walk.numbers), known, test)
            scored += part.scored
            chances += part.chances
    return Judged(scored, chances)


class Arena:
    """Ranges for everything that is judged on the same jumps, always with the same draws."""

    def __init__(self, jumps: Sequence[Jump], how: Resampling) -> None:
        self.jumps, self.how = list(jumps), how
        self.names = [(jump.stock, jump.day) for jump in jumps]

    def _draws(self, two_ways: bool) -> Draws | None:
        quarters = [jump.quarter for jump in self.jumps]
        return make_draws(quarters, [jump.stock for jump in self.jumps], self.how, two_ways)

    @cached_property
    def by_quarter(self) -> Draws | None:
        """Whole quarters."""
        return self._draws(False)

    @cached_property
    def both(self) -> Draws | None:
        """Quarters and stocks."""
        return self._draws(True)

    def score(
        self, judged: Judged, measure: Measure, strata: Sequence[Any] | None = None
    ) -> tuple[float | None, Numbers | None, Numbers | None]:
        """The score, and the score in every draw of both kinds."""
        if [(jump.stock, jump.day) for jump in judged.jumps] != self.names:
            raise ValueError("these are not the same jumps, so they cannot be compared")
        groups = strata if strata is not None else [jump.date.year for jump in self.jumps]
        parts = split(groups, judged.levels, [jump.bad for jump in self.jumps])
        draws = (self.by_quarter, self.both)
        one, two = (None if d is None else over_draws(parts, d, measure) for d in draws)
        return once(parts, len(self.jumps), measure), one, two

    def ends(self, values: Numbers | None) -> list[float] | None:
        """The 95% range of these draws."""
        return None if values is None else ends(interval(values, self.how))


def minus(left: Numbers | None, right: Numbers | None) -> Numbers | None:
    """The difference in every draw."""
    return None if left is None or right is None else left - right


def compare(lines: Mapping[str, Judged], base: str, work: Work) -> dict[str, dict[str, Any]]:
    """Every score of every line, and its difference to one of them, on the same jumps."""
    arena = Arena(lines[base].jumps, work.setup.how)
    measure = found_at_the_top(work.share)
    drawn = {name: arena.score(line, measure) for name, line in lines.items()}
    main, one, two = drawn[base]
    found = {}
    for name, line in lines.items():
        value, by_quarter, both = drawn[name]
        cal = calibration(line.pairs_by_year(), work.settings)
        found[name] = {
            **summary(line.scored, work.share),
            "range": arena.ends(by_quarter),
            "range_both": arena.ends(both),
            "gain": None if value is None or main is None else value - main,
            "gain_range": None if name == base else arena.ends(minus(by_quarter, one)),
            "gain_both": None if name == base else arena.ends(minus(both, two)),
            "calibration": cal,
            "conditions": conditions(cal, work.settings),
        }
    return found


def adds_value(line: Mapping[str, Any]) -> bool:
    """Both ranges of the difference lie above zero."""
    return all(line[key] is not None and line[key][0] > 0 for key in ("gain_range", "gain_both"))


def choose_model(lines: Mapping[str, Mapping[str, Any]], within: float) -> str:
    """The better main score. Within 2 points the logistic regression."""
    first, second = (lines[name]["main"] for name in MODELS)
    return "M2" if second > first + within + NUMBER_GAP else "M1"


def verdict(train: Mapping[str, Any], tune: Mapping[str, Any] | None) -> str:
    """The fixed words of the plan."""
    if not adds_value(train["lines"][train["chosen"]]):
        return "not shown to be better than the share price"
    if tune is None:
        return "adds value on train"
    gains = [tune[label]["lines"][train["chosen"]]["gain"] for label in TUNE]
    if all(gain is not None and gain > 0 for gain in gains):
        return "adds value"
    return "added value on train, and it did not hold up on tune"


TUNE = ("all", "without_covid")


def choice_line(choice: Choice, settings: Sequence[Mapping[str, float]]) -> dict[str, Any]:
    """A chosen setting for the report."""
    return {
        "place": choice.place,
        "setting": setting_text(settings[choice.place]),
        "years": list(choice.years),
        "losses": list(choice.losses),
    }


def walk_models(
    jumps: Sequence[Jump],
    work: Work,
    names: Sequence[str] = CRASH_SET,
    without: int | None = None,
    seed: int | None = None,
) -> dict[str, Walked]:
    """M1 and M2 over the test years."""
    first = work.first_days(without)
    years = [year for year in work.test_years if year != without]
    return {
        name: walk_model(jumps, work.spec(kind, names, seed), first, years)
        for name, kind in MODELS.items()
    }


def run_all[Task, Answer](
    function: Callable[[Task], Answer], tasks: Iterable[Task], workers: int
) -> list[Answer]:
    """Work through independent tasks, side by side if there is more than one worker."""
    if workers == 1:
        return [function(task) for task in tasks]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(function, tasks))


# --- The frozen model ---


def checksum(content: Mapping[str, Any]) -> str:
    """The SHA-256 of everything in the file apart from the checksum itself."""
    plain = {key: value for key, value in content.items() if key != "checksum"}
    return sha256(json.dumps(plain, sort_keys=True).encode()).hexdigest()


def frozen_model(
    chosen: str, models: Mapping[str, Model], train: Mapping[str, Any], rules_version: str
) -> dict[str, Any]:
    """Everything that is frozen. It holds no time and no commit, so it can be made again."""
    content = {
        "version": VERSION,
        "rules_version": rules_version,
        "chosen": chosen,
        "learning_years": "2012 to 2019, all main jumps of train",
        "learned_from": {name: list(sizes) for name, sizes in train["learned_from"].items()},
        "percentages_on_train": train["percentages"],
        "packages": {
            "python": platform.python_version(),
            **{name: package_version(name) for name in PACKAGES},
        },
        "crash": models[chosen].as_dict(),
        "trapped": models[ROUGH].as_dict(),
        "note": "Risk for a buyer after a sharp rise. It does not show that anybody manipulated a "
        "stock. The trapped model is rough: it rests on few cases, nearly all at narrow limits.",
    }
    return {**content, "checksum": checksum(content)}


def write_frozen(path: Path, content: Mapping[str, Any]) -> None:
    """Save it as text that a person can read."""
    path.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8", newline="\n")


def read_frozen(path: Path) -> dict[str, Any]:
    """Read the file, and refuse it if anything in it was changed."""
    content: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if content.get("checksum") != checksum(content):
        raise FrozenModelError(f"{path.as_posix()} does not fit its checksum")
    return content


def frozen_models(path: Path) -> dict[str, Model]:
    """The frozen crash model and the rough trapped model."""
    content = read_frozen(path)
    return {name: read_model(content[name]) for name in ("crash", "trapped")}


def nearly_same(left: object, right: object) -> bool:
    """Equal, or for numbers closer than one part in a billion."""
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(nearly_same(left[k], right[k]) for k in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(map(nearly_same, left, right))
    if isinstance(left, float) or isinstance(right, float):
        return (
            isinstance(left, int | float)
            and isinstance(right, int | float)
            and math.isclose(left, right, rel_tol=NUMBER_GAP, abs_tol=NUMBER_GAP)
        )
    return left == right


def check_model(path: Path, content: Mapping[str, Any]) -> None:
    """The frozen file must be what train gives today."""
    saved = read_frozen(path)
    skip = ("checksum",)
    ours = {key: value for key, value in content.items() if key not in skip}
    theirs = {key: value for key, value in saved.items() if key not in skip}
    if not nearly_same(json.loads(json.dumps(ours)), theirs):
        raise FrozenModelError(
            f"{path.as_posix()} is not what train gives today. Nothing was opened"
        )


# --- Train and tune ---


@dataclass(frozen=True)
class Trained:
    """What came out of train, with the objects that later steps need."""

    found: dict[str, Any]
    judged: dict[str, Judged]
    walked: dict[str, Walked]
    rough: dict[str, Judged]
    rough_walked: Walked
    models: dict[str, Model]


def study_train(crash: list[Jump], trapped: list[Jump], work: Work) -> Trained:
    """Judge on 2015 to 2019, choose, and train once more on all of train."""
    first, walked = work.first_days(), walk_models(crash, work)
    judged = {name: walk_rule(name, crash, work) for name in RULES}
    judged |= {name: of_model(walk.scored) for name, walk in walked.items()}
    lines = compare(judged, BASE, work)
    chosen = choose_model(lines, work.setup.settings.within)
    spec = work.spec(LOGISTIC, TRAPPED_SET)
    rough_walked = walk_model(trapped, spec, first, work.test_years)
    rough = {
        TRAPPED_CARD: walk_rule(TRAPPED_CARD, trapped, work),
        ROUGH: of_model(rough_walked.scored),
    }
    models, choices = {}, {}
    for name, kind in MODELS.items():
        models[name], choices[name] = final_model(crash, work.spec(kind, CRASH_SET), first)
    models[ROUGH], choices[ROUGH] = final_model(trapped, spec, first)
    every = {**walked, ROUGH: rough_walked}
    found = {
        "lines": lines,
        "chosen": chosen,
        "adds_value": adds_value(lines[chosen]),
        "percentages": allowed(lines[chosen]["calibration"], work.settings),
        "trapped": compare(rough, TRAPPED_CARD, work),
        "learned_from": {
            "crash": _size(crash),
            "crash_first_year": _size(_known(crash, work)),
            "trapped": _size(trapped),
            "trapped_first_year": _size(_known(trapped, work)),
        },
        "choices": {
            name: {
                **{
                    str(year): choice_line(choice, _settings(name, work))
                    for year, choice in walk.choices.items()
                },
                "frozen": choice_line(choices[name], _settings(name, work)),
            }
            for name, walk in every.items()
        },
    }
    return Trained(found, judged, walked, rough, rough_walked, models)


def _settings(name: str, work: Work) -> list[dict[str, float]]:
    return settings_of(MODELS.get(name, LOGISTIC), work.settings)


def _size(jumps: Sequence[Jump]) -> list[int]:
    return [len(jumps), sum(jump.bad for jump in jumps)]


def _known(jumps: Sequence[Jump], work: Work) -> list[Jump]:
    first = work.setup.walk().first_days
    return learning_jumps(jumps, min(first), min(first.values()), work.setup.numbers)


def calm(jumps: Sequence[Jump], work: Work) -> list[Jump]:
    """Without jumps whose longest window touches the Covid months."""
    setup = work.setup
    days, covid = setup.numbers.window_days, setup.settings.covid
    return [jump for jump in jumps if not may_touch(jump, setup.dates, days, covid)]


def judge_tune(
    train: Mapping[str, list[Jump]],
    jumps: Mapping[str, list[Jump]],
    models: Mapping[str, Model],
    frozen: Mapping[str, Model],
    rules: Mapping[str, Learned],
    work: Work,
) -> tuple[dict[str, Judged], dict[str, Judged]]:
    """Score these jumps with everything that was learned on all of train."""
    numbers, known, new = work.setup.numbers, train["crash"], jumps["crash"]
    learned = {name: learn(name, known, numbers) for name in RULES} | {BASE: rules["crash"]}
    lines = {name: of_rule(rule, known, new) for name, rule in learned.items()}
    lines |= {name: of_model(models[name].score(new)) for name in MODELS}
    rough = {
        TRAPPED_CARD: of_rule(rules["trapped"], train["trapped"], jumps["trapped"]),
        ROUGH: of_model(frozen["trapped"].score(jumps["trapped"])),
    }
    return lines, rough


def study_tune(
    train: Mapping[str, list[Jump]],
    tune: Mapping[str, list[Jump]],
    trained: Trained,
    frozen: Path,
    rule_file: Path,
    work: Work,
) -> dict[str, Any]:
    """Tune with and without Covid windows. The chosen model comes from the frozen file."""
    saved = frozen_models(frozen)
    models = {**trained.models, trained.found["chosen"]: saved["crash"]}
    rules, found = load_frozen(rule_file), dict[str, Any]()
    for label in TUNE:
        some = {
            name: calm(jumps, work) if label == "without_covid" else jumps
            for name, jumps in tune.items()
        }
        lines, rough = judge_tune(train, some, models, saved, rules, work)
        found[label] = {
            "lines": compare(lines, BASE, work),
            "trapped": compare(rough, TRAPPED_CARD, work),
        }
    chosen = [found[label]["lines"][trained.found["chosen"]] for label in TUNE]
    found["few"] = any(line["bad"] < work.setup.settings.few for line in chosen)
    found["percentages"] = trained.found["percentages"] and allowed(
        chosen[0]["calibration"], work.settings
    )
    return found
