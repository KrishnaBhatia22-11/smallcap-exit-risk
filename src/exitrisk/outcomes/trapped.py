"""Find runs of days on which holders could not sell."""

from collections.abc import Iterator
from dataclasses import dataclass

from exitrisk.config import Definitions
from exitrisk.outcomes.path import StockPath


@dataclass(frozen=True)
class TrappedResult:
    """What the runs of blocked days in one window say."""

    trapped: bool
    depends_on_silent_tail: bool
    no_trade_only_run: bool
    depends_on_low_confidence: bool


def blocked_runs(
    path: StockPath, start: int, end: int, trust_low_prices: bool = True
) -> Iterator[list[bool]]:
    """Yield each run of blocked days. True marks a lower-locked day, False a no-trade day.

    Without trust in low prices, a low-confidence locked day counts as a normal day.
    """
    run: list[bool] = []
    for day in range(start, end + 1):
        locked = path.is_lower_locked(day) and (trust_low_prices or not path.is_low_confidence(day))
        if locked or not path.did_trade(day):
            run.append(locked)
        elif run:
            yield run
            run = []
    if run:
        yield run


def find_trapped(path: StockPath, start: int, end: int, rules: Definitions) -> TrappedResult:
    """Check the days from start to end. Silent days after the last row count as no-trade."""
    need = rules.outcome.trapped_run_days
    long_runs = [run for run in blocked_runs(path, start, end) if len(run) >= need]
    trapped = any(any(run) for run in long_runs)
    before_tail = blocked_runs(path, start, min(end, path.last_row_day))
    without_tail = any(any(run) and len(run) >= need for run in before_tail)
    clear_runs = blocked_runs(path, start, end, trust_low_prices=False)
    without_low_prices = any(any(run) and len(run) >= need for run in clear_runs)
    return TrappedResult(
        trapped=trapped,
        depends_on_silent_tail=trapped and not without_tail,
        no_trade_only_run=any(not any(run) for run in long_runs),
        depends_on_low_confidence=trapped and not without_low_prices,
    )
