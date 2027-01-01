"""Score one new jump with the frozen model, and say why in simple words. No data is opened."""

import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import typer

from exitrisk.ingest.download import DataConfig
from exitrisk.models.model import Model, read_model
from exitrisk.models.prepare import back
from exitrisk.models.rule import NEEDS, Facts
from exitrisk.reporting.model_study import read_frozen
from exitrisk.reporting.rule_study import load_frozen

MOST_REASONS = 3
SMALL_SHARE = 0.01  # On the scale of ln(p / (1 - p)). Less than this is no reason.
LEAST_RISE = 0.5  # Rule 7 and 8: 50% itself, and 50 points more than the market.
NEEDS_ALL = "the model needs every fact. Missing:"
WHOLE = ("upper_locked_days", "lower_locked_days", "trade_to_trade")
NEARLY = 1e-9  # A rise of exactly 50% can be stored as 0.4999999999999998.


def _way(value: float) -> str:
    return f"{abs(value):.0%} {'below' if value < 0 else 'above'}"


def in_words(name: str, value: float) -> str:
    """One fact as a short sentence."""
    sentences = {
        "own_return": f"it rose {value:.0%} in 30 trading days",
        "market_return": f"the middle small stock moved {value:+.0%} in the same days",
        "largest_day_share": f"{value:.0%} of the rise came on its best day",
        "fall_from_high": f"it stands {abs(value):.0%} below its highest close of the rise",
        "swing_before": f"its daily moves before the rise were uneven by {value:.1%}",
        "swing_during": f"its daily moves during the rise were uneven by {value:.1%}",
        "turnover_multiple": f"trading in the rise was {value:.2g} times normal",
        "turnover_vs_market": f"its normal trading is {value:.2g} times that of the middle small "
        "stock",
        "upper_locked_days": f"locked at the upper limit on {value:.0f} days of the rise",
        "lower_locked_days": f"locked at the lower limit on {value:.0f} days of the rise",
        "raw_price": f"one share costs Rs {value:,.2f}",
        "price_vs_past_high": f"it stands {_way(value)} its high before the rise",
        "market_jump_share": f"{value:.1%} of all small stocks jumped lately",
        "trade_to_trade": "the exchange allows no same-day selling"
        if value
        else "same-day selling is allowed",
    }
    return sentences[name]


def reasons(model: Model, facts: Facts) -> dict[str, list[str]]:
    """The facts that move the estimate most, up and down, against the middle learning jump.

    A fact counts by how much the estimate would change if it had its middle value.
    """
    lines = model.preparation.lines
    middle: Facts = {line.name: None for line in lines}  # A missing fact gets the middle value.
    own, usual = np.asarray(model.fitted.shares(model.preparation.table([facts, middle])))
    shares = own - usual
    order = sorted(range(len(lines)), key=lambda place: -abs(shares[place]))
    found: dict[str, list[str]] = {"higher": [], "lower": []}
    for place in order:
        line, share, value = lines[place], float(shares[place]), facts[lines[place].name]
        side = found["higher" if share > 0 else "lower"]
        if abs(share) < SMALL_SHARE or value is None or len(side) >= MOST_REASONS:
            continue
        said, other = (in_words(line.name, one) for one in (value, back(line.name, line.fill)))
        if said != other:
            side.append(f"{said} (middle jump: {other})")
    return found


def read_model_facts(words: Sequence[str], config: DataConfig) -> dict[str, float]:
    """Read facts such as raw_price=12.5, and refuse what cannot be true for a jump."""
    possible = config.features.possible
    facts: dict[str, float] = {}
    for word in words:
        name, sign, text = word.partition("=")
        if name not in possible or not sign:
            raise typer.BadParameter(f"{word}: write a feature of the plan as name=5")
        if name in facts:
            raise typer.BadParameter(f"{name} is given twice")
        try:
            value = float(text)
        except ValueError as error:
            raise typer.BadParameter(f"{word}: {text} is not a number") from error
        low, high = config.model.sensible.get(name, possible[name])
        fits = math.isfinite(value) and (low is None or value >= low - NEARLY)
        fits = fits and (high is None or value <= high + NEARLY)
        if not fits or (name in WHOLE and not value.is_integer()):
            raise typer.BadParameter(f"{word}: {name} cannot have this value for a jump")
        facts[name] = value
    check_jump(facts)
    most = possible["upper_locked_days"][1]
    locked = facts.get("upper_locked_days", 0) + facts.get("lower_locked_days", 0)
    if most is not None and locked > most:
        raise typer.BadParameter(f"more than {most:.0f} locked days do not fit into the rise")
    return facts


def check_jump(facts: Mapping[str, float]) -> None:
    """A jump rose by 50% or more, and by 50 points more than the market."""
    own, market = facts.get("own_return"), facts.get("market_return")
    if own is not None and market is not None and own - market < LEAST_RISE - NEARLY:
        raise typer.BadParameter(
            "own_return must be at least 0.5 above market_return. Otherwise this is no jump, and "
            "the model knows nothing about it"
        )


def needed(model: Model, facts: Mapping[str, float]) -> list[str]:
    """Facts of the model that were not given."""
    return [name for name in model.preparation.names if name not in facts]


def strange(model: Model, facts: Mapping[str, float]) -> list[str]:
    """Facts unlike nearly everything that the model learned from."""
    return [
        f"  careful: {line.name} lies outside nearly all jumps it learned from"
        for line in model.preparation.lines
        if line.outside(facts[line.name])
    ]


def may_show_percentages(content: Mapping[str, object], look: Path) -> bool:
    """Only if train **and** the one look at tune allowed it."""
    if content["percentages_on_train"] is not True or not look.exists():
        return False
    numbers = json.loads(look.read_text(encoding="utf-8"))["numbers"]
    return numbers is not None and numbers["percentages"] is True


def score_lines(facts: Mapping[str, float], frozen: Path, rule_file: Path, look: Path) -> list[str]:
    """Everything that is said about one new jump."""
    content = read_frozen(frozen)
    crash, trapped = (read_model(content[name]) for name in ("crash", "trapped"))
    missing = needed(crash, facts)
    if missing:
        raise typer.BadParameter(f"{NEEDS_ALL} {', '.join(missing)}")
    estimate = float(crash.estimates([facts])[0])
    lines = [f"crash: {crash.group(estimate)} risk ({content['version']}, {crash.kind})"]
    if may_show_percentages(content, look):
        lines.append(f"  estimated chance of a crash: {estimate:.0%}")
    else:
        lines.append("  no percentage: its percentages are not shown to be right in later years")
    for side, sentences in reasons(crash, facts).items():
        lines += [f"  goes with a {side} estimate: {sentence}" for sentence in sentences]
    lines += strange(crash, facts)
    rule = load_frozen(rule_file)["crash"]
    if all(name in facts for name in NEEDS[rule.name]):
        lines.append(f"the share price alone (rule-v1) says: {rule.group(rule.level(facts))} risk")
    missing = needed(trapped, facts)
    if missing:
        lines.append(f"trapped, rough model: not scored. It needs {', '.join(missing)}")
    else:
        group = trapped.group(float(trapped.estimates([facts])[0]))
        lines.append(f"trapped, rough model: {group} risk. It rests on few cases, nearly all at "
                     "narrow price limits")  # fmt: skip
        lines += strange(trapped, facts)
    return [*lines, ONLY, NOT_A_FORECAST]


ONLY = (
    "Only for a less traded Indian stock that rose by 50% or more in 30 trading days, and 50 "
    "points more than the market, with the facts of the evening of that day. own_return=0.6 "
    "means +60%."
)
NOT_A_FORECAST = (
    "This is a risk for a buyer, seen in old data. It is not a forecast, not advice, no cause, and "
    "it does not show that anybody manipulated a stock."
)
