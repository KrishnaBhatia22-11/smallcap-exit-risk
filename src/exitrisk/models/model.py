"""A trained model with everything that one new jump needs, and the walk forward through time."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from exitrisk.evaluate.resample import point
from exitrisk.ingest.download import ModelSettings
from exitrisk.models.learners import (
    Endings,
    Fitted,
    Setting,
    best_setting,
    fit,
    log_loss,
    read_fitted,
    settings_of,
)
from exitrisk.models.prepare import (
    Numbers,
    Preparation,
    learn_preparation,
    read_preparation,
)
from exitrisk.models.rule import Facts, Jump
from exitrisk.models.walk_forward import Scored

Places = NDArray[np.intp]


@dataclass(frozen=True)
class Spec:
    """Which model is trained, on which facts, and with which numbers of the plan."""

    kind: str
    names: tuple[str, ...]
    settings: ModelSettings
    window_days: int
    seed: int | None = None


@dataclass(frozen=True)
class Model:
    """A trained model: preparation, weights or trees, and the edges of low and high."""

    kind: str
    setting: dict[str, float]
    preparation: Preparation
    fitted: Fitted
    low_under: float
    high_from: float

    def estimates(self, rows: Sequence[Facts]) -> Numbers:
        """The estimated chance of a bad ending of each jump."""
        return self.fitted.estimate(self.preparation.table(rows))

    def group(self, estimate: float) -> str:
        """Low, medium or high."""
        if estimate >= self.high_from:
            return "high"
        return "low" if estimate < self.low_under else "medium"

    def score(self, jumps: Sequence[Jump]) -> list[Scored]:
        """Estimate and group of each jump."""
        if not jumps:
            return []
        found = self.estimates([jump.facts for jump in jumps])
        return [
            Scored(jump, float(one), self.group(float(one)))
            for jump, one in zip(jumps, found, strict=True)
        ]

    def as_dict(self) -> dict[str, Any]:
        """For the saved file."""
        return {
            "kind": self.kind,
            "setting": self.setting,
            "facts": list(self.preparation.names),
            "preparation": self.preparation.as_list(),
            **self.fitted.as_dict(),
            "low_under": self.low_under,
            "high_from": self.high_from,
        }


def read_model(saved: Mapping[str, Any]) -> Model:
    """Read a saved model."""
    return Model(
        kind=saved["kind"],
        setting=dict(saved["setting"]),
        preparation=read_preparation(saved["preparation"]),
        fitted=read_fitted(saved),
        low_under=saved["low_under"],
        high_from=saved["high_from"],
    )


def ordered(jumps: Sequence[Jump]) -> list[Jump]:
    """By day and stock. The draw of jumps in LightGBM depends on the order."""
    return sorted(jumps, key=lambda jump: (jump.day, jump.stock))


def endings_of(jumps: Sequence[Jump]) -> Endings:
    """How each jump ended."""
    return np.array([jump.bad for jump in jumps], dtype=np.bool_)


def learn_model(spec: Spec, setting: Setting, jumps: Sequence[Jump]) -> Model:
    """Train on exactly these jumps. Nothing else is looked at."""
    known = ordered(jumps)
    rows = [jump.facts for jump in known]
    preparation = learn_preparation(spec.names, rows, spec.settings.cut_tail)
    table = preparation.table(rows)
    fitted = fit(spec.kind, setting, table, endings_of(known), spec.settings, spec.seed)
    own = sorted(float(one) for one in fitted.estimate(table))
    return Model(
        kind=spec.kind,
        setting=dict(setting),
        preparation=preparation,
        fitted=fitted,
        low_under=point(own, spec.settings.low_under),
        high_from=point(own, spec.settings.high_from),
    )


@dataclass(frozen=True)
class Fold:
    """One year with the jumps that may teach before it. Prepared once, because no ending counts."""

    year: int
    known: Places
    test: Places
    known_table: Numbers
    test_table: Numbers


@dataclass(frozen=True)
class Ground:
    """All jumps in order, and a fold for each year. `open_to` are the learning jumps of a year."""

    jumps: list[Jump]
    folds: dict[int, Fold]
    open_to: dict[int, Places]


def lay_ground(jumps: Sequence[Jump], first_days: Mapping[int, int], spec: Spec) -> Ground:
    """Prepare every fold. `first_days` are the first trading days of all years with a fold."""
    rows = ordered(jumps)
    folds, open_to = {}, {}
    for year, first_day in sorted(first_days.items()):
        known = [
            place
            for place, jump in enumerate(rows)
            if jump.date.year < year and jump.day + spec.window_days < first_day
        ]
        open_to[year] = np.array(known, dtype=np.intp)
        test = [place for place, jump in enumerate(rows) if jump.date.year == year]
        if known and test:
            facts = [rows[place].facts for place in known]
            preparation = learn_preparation(spec.names, facts, spec.settings.cut_tail)
            folds[year] = Fold(
                year,
                open_to[year],
                np.array(test, dtype=np.intp),
                preparation.table(facts),
                preparation.table([rows[place].facts for place in test]),
            )
    return Ground(rows, folds, open_to)


@dataclass(frozen=True)
class Choice:
    """Which setting a test year got, and from which years inside its learning years."""

    place: int
    years: tuple[int, ...]
    losses: tuple[float, ...]


class Search:
    """Every setting on every fold. Each fit is made once and used for choosing and for testing."""

    def __init__(self, ground: Ground, endings: Endings, spec: Spec) -> None:
        self.ground, self.endings, self.spec = ground, endings, spec
        self.settings = settings_of(spec.kind, spec.settings)
        self._made: dict[tuple[int, int], Numbers] = {}

    def estimates(self, year: int, place: int) -> Numbers:
        """The estimates for one year, from the jumps before it, with one setting."""
        if (year, place) not in self._made:
            fold, spec = self.ground.folds[year], self.spec
            known = self.endings[fold.known]
            fitted = fit(
                spec.kind, self.settings[place], fold.known_table, known, spec.settings, spec.seed
            )
            self._made[year, place] = fitted.estimate(fold.test_table)
        return self._made[year, place]

    def choose(self, before: int | None) -> Choice:
        """The setting with the lowest log loss inside the learning years of one test year.

        A jump counts only if it is a learning jump of that test year, so its window is closed.
        Without a year every jump counts, which is used once, for the frozen model.
        """
        least, counted = self.spec.settings.least_bad, []
        for year, fold in self.ground.folds.items():
            if before is not None and year >= before:
                continue
            closed = (
                np.ones(len(fold.test), dtype=np.bool_)
                if before is None
                else np.isin(fold.test, self.ground.open_to[before])
            )
            bad_before = int(self.endings[fold.known].sum())
            bad_in_it = int(self.endings[fold.test][closed].sum())
            if bad_before >= least and bad_in_it >= least:
                counted.append((year, closed))
        if not counted:
            return Choice(self.spec.settings.fallback, (), ())
        losses = [
            sum(
                log_loss(
                    self.estimates(year, place)[closed],
                    self.endings[self.ground.folds[year].test][closed],
                )
                for year, closed in counted
            )
            for place in range(len(self.settings))
        ]
        return Choice(best_setting(losses), tuple(year for year, _ in counted), tuple(losses))


@dataclass(frozen=True)
class Walked:
    """The test years of one model."""

    scored: list[Scored]
    choices: dict[int, Choice]
    models: dict[int, Model]


def walk_model(
    jumps: Sequence[Jump], spec: Spec, first_days: Mapping[int, int], test_years: Sequence[int]
) -> Walked:
    """Choose, train and estimate each test year from earlier years only."""
    ground = lay_ground(jumps, first_days, spec)
    search = Search(ground, endings_of(ground.jumps), spec)
    scored, choices, models = [], {}, {}
    for year in test_years:
        if year not in ground.folds:
            continue
        fold, choice = ground.folds[year], search.choose(year)
        model = learn_model(
            spec, search.settings[choice.place], [ground.jumps[p] for p in fold.known]
        )
        scored += model.score([ground.jumps[place] for place in fold.test])
        choices[year], models[year] = choice, model
    return Walked(scored, choices, models)


def quick_scores(
    ground: Ground, endings: Endings, spec: Spec, test_years: Sequence[int]
) -> list[tuple[int, float, bool]]:
    """Year, estimate and ending of every test jump. For shuffles, where no group is needed."""
    search, found = Search(ground, endings, spec), []
    for year in test_years:
        if year in ground.folds:
            estimates = search.estimates(year, search.choose(year).place)
            bad = endings[ground.folds[year].test]
            found += [(year, float(p), bool(b)) for p, b in zip(estimates, bad, strict=True)]
    return found


def final_model(
    jumps: Sequence[Jump], spec: Spec, first_days: Mapping[int, int]
) -> tuple[Model, Choice]:
    """Choose a setting with all of these jumps, and train on all of them."""
    ground = lay_ground(jumps, first_days, spec)
    search = Search(ground, endings_of(ground.jumps), spec)
    choice = search.choose(None)
    return learn_model(spec, search.settings[choice.place], jumps), choice
