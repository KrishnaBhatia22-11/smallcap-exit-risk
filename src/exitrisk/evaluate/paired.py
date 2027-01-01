"""Put each jump next to the average of its own matches, and compare the two with a range."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import mean

from exitrisk.evaluate.comparison import result_of
from exitrisk.evaluate.resample import Interval, Resampling, interval_of_sums
from exitrisk.outcomes.jump import JumpOutcome

Value = Callable[[JumpOutcome], float | None]
MAIN = "main"


@dataclass(frozen=True)
class Pair:
    """One jump that is in a rate. `others` is None if it has no usable match."""

    place: int
    own: float
    others: float | None
    matches: int


@dataclass(frozen=True)
class Comparison:
    """Jumps against their matches. The rates and the ranges are None if nothing can be divided.

    `all_jumps` and `all_bad` count every jump in the rate. The rest covers only the jumps that
    still have a usable match.
    """

    all_jumps: int
    all_bad: float
    jumps: int
    bad: float
    matches: int
    all_rate: float | None
    rate: float | None
    match_rate: float | None
    difference: float | None
    all_range: Interval | None
    rate_range: Interval | None
    match_range: Interval | None
    difference_range: Interval | None


def outcome_value(outcome: str, version: str = MAIN) -> Value:
    """The plain results: a crash, or trapped in one of the three groups."""
    return lambda item: result_of(item, True, version, outcome)


def crash_or_stopped(without_mass_stops: bool) -> Value:
    """A crash, or a stock that stopped. Mass stops can be left out completely."""

    def value(item: JumpOutcome) -> float | None:
        crashed = result_of(item, True, MAIN, "crash")
        if crashed is None or (without_mass_stops and item.mass_stop):
            return None
        return float(crashed or item.stopped == "stopped")

    return value


def stopped(without_mass_stops: bool) -> Value:
    """A stock that stopped trading inside the window."""

    def value(item: JumpOutcome) -> float | None:
        in_rates = result_of(item, True, MAIN, "crash") is not None
        if not in_rates or (without_mass_stops and item.mass_stop):
            return None
        return float(item.stopped == "stopped")

    return value


def trapped_other_windows(keep_weekly: bool) -> Value:
    """Trapped in the main group, with weekly windows, or also without completely silent ones."""

    def value(item: JumpOutcome) -> float | None:
        in_rates = result_of(item, True, MAIN, "crash") is not None
        if not in_rates or not item.trapped_in_main:
            return None
        if not keep_weekly and item.weekly_or_silent:
            return None
        return float(bool(item.trapped))

    return value


def make_pairs(own: Sequence[float | None], others: Sequence[Sequence[float | None]]) -> list[Pair]:
    """Average the matches of each jump. A jump that is not in the rate has no pair."""
    pairs = []
    for place, (value, group) in enumerate(zip(own, others, strict=True)):
        if value is None:
            continue
        known = [float(match) for match in group if match is not None]
        pairs.append(Pair(place, float(value), mean(known) if known else None, len(known)))
    return pairs


def compare_pairs(pairs: Sequence[Pair], groups: Sequence[str], how: Resampling) -> Comparison:
    """Compare jumps with matches. `groups` names the quarter, month or stock of every jump."""
    both = [(pair, pair.others) for pair in pairs if pair.others is not None]
    rows = [(groups[pair.place], (pair.own, others, 1.0)) for pair, others in both]
    every = [(groups[pair.place], (pair.own, 1.0)) for pair in pairs]
    bad = sum(pair.own for pair, _ in both)
    all_bad = sum(pair.own for pair in pairs)
    match_sum = sum(others for _, others in both)
    count = len(both)
    return Comparison(
        all_jumps=len(pairs),
        all_bad=all_bad,
        jumps=count,
        bad=bad,
        matches=sum(pair.matches for pair, _ in both),
        all_rate=all_bad / len(pairs) if pairs else None,
        rate=bad / count if count else None,
        match_rate=match_sum / count if count else None,
        difference=(bad - match_sum) / count if count else None,
        all_range=interval_of_sums(every, lambda s: s[0] / s[1], how),
        rate_range=interval_of_sums(rows, lambda s: s[0] / s[-1], how),
        match_range=interval_of_sums(rows, lambda s: s[1] / s[-1], how),
        difference_range=interval_of_sums(rows, lambda s: (s[0] - s[1]) / s[-1], how),
    )


def verdict(whole: Comparison, parts: Sequence[Comparison]) -> str:
    """The words of the plan: the range must be on one side of zero, and every period must agree."""
    span, differences = whole.difference_range, [part.difference for part in parts]
    if span is None or not parts or any(value is None for value in differences):
        return "no clear difference"
    if span.low > 0 and all(value is not None and value > 0 for value in differences):
        return "higher after jumps"
    if span.high < 0 and all(value is not None and value < 0 for value in differences):
        return "lower after jumps"
    return "no clear difference"
