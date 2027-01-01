"""The two kinds of model: a logistic regression and a small LightGBM. Settings are in the plan."""

import math
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Any, Protocol

import lightgbm as lgb
import numpy as np
from numpy.typing import NDArray
from sklearn.linear_model import LogisticRegression

from exitrisk.ingest.download import ModelSettings
from exitrisk.models.prepare import Numbers

LOGISTIC, TREES = "logistic regression", "LightGBM"
Setting = Mapping[str, float]
Endings = NDArray[np.bool_]
SURE = 1e-6  # If every learning jump ended alike, the estimate stays this far from 0 and 1.
TIGHT, STEPS = 1e-10, 1000


class Fitted(Protocol):
    """A trained model that works on prepared numbers."""

    def estimate(self, table: Numbers) -> Numbers:
        """The estimated chance of a bad ending of each row."""
        ...

    def shares(self, table: Numbers) -> Numbers:
        """How much each fact moves the estimate of each row, on the scale of ln(p / (1 - p))."""
        ...

    def as_dict(self) -> dict[str, Any]:
        """For the saved file."""
        ...


def chance(scores: Numbers) -> Numbers:
    """From ln(p / (1 - p)) to p."""
    found: Numbers = 1.0 / (1.0 + np.exp(-scores))
    return found


@dataclass(frozen=True)
class Weights:
    """A logistic regression: a constant and one weight for each fact."""

    constant: float
    weights: tuple[float, ...]

    def estimate(self, table: Numbers) -> Numbers:
        """The estimated chance of each row."""
        return chance(self.constant + table @ np.array(self.weights))

    def shares(self, table: Numbers) -> Numbers:
        """Weight times number. An average learning jump has 0 everywhere."""
        found: Numbers = table * np.array(self.weights)
        return found

    def as_dict(self) -> dict[str, Any]:
        """For the saved file."""
        return {"constant": self.constant, "weights": list(self.weights)}


@dataclass(frozen=True)
class Forest:
    """A trained LightGBM, kept as its own text."""

    text: str

    def booster(self) -> lgb.Booster:
        """The model in LightGBM's own form."""
        return lgb.Booster(model_str=self.text)

    def estimate(self, table: Numbers) -> Numbers:
        """The estimated chance of each row."""
        found = self.booster().predict(table, num_threads=1)
        return np.asarray(found, dtype=np.float64)

    def shares(self, table: Numbers) -> Numbers:
        """SHAP values from LightGBM, without the last column, which is the same for all rows."""
        found = self.booster().predict(table, pred_contrib=True, num_threads=1)
        return np.asarray(found, dtype=np.float64)[:, :-1]

    def as_dict(self) -> dict[str, Any]:
        """For the saved file."""
        return {"trees": self.text}


def read_fitted(saved: Mapping[str, Any]) -> Fitted:
    """Read a saved model."""
    if "trees" in saved:
        return Forest(saved["trees"])
    return Weights(saved["constant"], tuple(saved["weights"]))


def settings_of(kind: str, settings: ModelSettings) -> list[dict[str, float]]:
    """The settings of the plan, from simple to free."""
    if kind == LOGISTIC:
        return [{"alpha": alpha} for alpha in settings.alphas]
    return [
        {"num_leaves": leaves, "trees": trees, "min_data_in_leaf": least}
        for leaves, trees, least in product(settings.leaves, settings.trees, settings.least_in_leaf)
    ]


def setting_text(setting: Setting) -> str:
    """A setting in words."""
    if "alpha" in setting:
        return f"alpha {setting['alpha']:g}"
    return (
        f"{setting['num_leaves']:g} leaves, {setting['trees']:g} trees, at least "
        f"{setting['min_data_in_leaf']:g} jumps in a leaf"
    )


def same_for_all(endings: Endings, facts: int) -> Weights:
    """If every learning jump ended alike there is nothing to learn from the facts."""
    rate = min(max(float(endings.mean()), SURE), 1 - SURE)
    return Weights(math.log(rate / (1 - rate)), (0.0,) * facts)


def fit(
    kind: str,
    setting: Setting,
    table: Numbers,
    endings: Endings,
    settings: ModelSettings,
    seed: int | None = None,
) -> Fitted:
    """Train one model."""
    if endings.all() or not endings.any():
        return same_for_all(endings, table.shape[1])
    if kind == LOGISTIC:
        return _fit_logistic(setting["alpha"], table, endings)
    return _fit_trees(setting, table, endings, settings, settings.seed if seed is None else seed)


def _fit_logistic(alpha: float, table: Numbers, endings: Endings) -> Weights:
    model = LogisticRegression(alpha=alpha, solver="newton-cholesky", tol=TIGHT, max_iter=STEPS)
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # A fit that did not finish must never pass in silence.
        model.fit(table, endings)
    return Weights(float(model.intercept_[0]), tuple(float(w) for w in model.coef_[0]))


def _fit_trees(
    setting: Setting, table: Numbers, endings: Endings, settings: ModelSettings, seed: int
) -> Forest:
    params: dict[str, Any] = {
        **settings.tree_params,
        "objective": "binary",
        "num_leaves": int(setting["num_leaves"]),
        "min_data_in_leaf": int(setting["min_data_in_leaf"]),
        "seed": seed,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": 1,
        "verbosity": -1,
    }
    data = lgb.Dataset(table, label=endings.astype(np.float64), params=params)
    booster = lgb.train(params, data, num_boost_round=int(setting["trees"]))
    return Forest(booster.model_to_string())


def log_loss(chances: Numbers, endings: Endings) -> float:
    """The sum over all jumps. Lower is better."""
    bounded = np.clip(chances, 1e-15, 1 - 1e-15)
    return float(-np.where(endings, np.log(bounded), np.log(1 - bounded)).sum())


def best_setting(losses: Sequence[float]) -> int:
    """The place of the lowest loss. A tie within one part in a billion goes to the first."""
    lowest = min(losses)
    return next(place for place, loss in enumerate(losses) if loss <= lowest * (1 + 1e-9))
