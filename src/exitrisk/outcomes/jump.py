"""Put all outcome rules together for one jump."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from exitrisk.config import Definitions
from exitrisk.jumps.periods import result_group
from exitrisk.outcomes.crash import crash_day
from exitrisk.outcomes.entry import find_entry
from exitrisk.outcomes.exclusions import Exclusions, StockEvent, find_exclusions
from exitrisk.outcomes.exit_gap import ExitGap, exit_gap
from exitrisk.outcomes.path import StockPath
from exitrisk.outcomes.stopped import stop_status
from exitrisk.outcomes.trapped import find_trapped
from exitrisk.outcomes.weekly import find_weekly

MARKS = frozenset({"late", "cheap_locks"})


@dataclass(frozen=True)
class JumpOutcome:
    """Everything known about one jump.

    Outcomes are None unless the status is 'complete'. The one exception is `stopped`, which is
    also given for a jump that could not be entered, so that vanished stocks are never lost.

    `result_group` is `main`, `cheap` or `earlier`. Crashes count in every group, but trapped, exit
    gap and pattern results are shown for each group separately.

    `marks` holds the marks of rule 26, known on the jump day: `late` and `cheap_locks`. Results are
    shown with and without the jumps that carry them. A comparison stock has none.
    """

    jump_day: int
    status: str
    exclusions: Exclusions
    result_group: str
    marks: frozenset[str]
    entry_day: int | None = None
    window_end: int | None = None
    crashed: bool | None = None
    crash_day: int | None = None
    trapped: bool | None = None
    trapped_depends_on_silent_tail: bool | None = None
    trapped_depends_on_low_confidence: bool | None = None
    no_trade_only_run: bool | None = None
    stopped: str | None = None
    mass_stop: bool = False
    silent_days_at_end: int | None = None
    exit: ExitGap | None = None
    weekly: bool | None = None
    weekly_or_silent: bool | None = None

    @property
    def trapped_in_main(self) -> bool:
        """True if the trapped, exit gap and pattern results belong to the main results."""
        return self.result_group == "main"


def evaluate_jump(
    path: StockPath,
    jump_day: int,
    dates: Sequence[date],
    events: Iterable[StockEvent],
    rules: Definitions,
    *,
    raw_close: float,
    window_days: int,
    crash_fall: float,
    marks: Collection[str],
) -> JumpOutcome:
    """Apply entry, window, crash, trapped, exit gap, stopped, weekly and exclusion rules.

    `raw_close` is the raw close on the jump day.
    """
    carried = frozenset(marks)
    if not carried <= MARKS:
        raise ValueError(f"Unknown marks {sorted(carried - MARKS)}, expected {sorted(MARKS)}")
    events = list(events)
    group = result_group(dates[jump_day], raw_close, rules)
    status, entry = find_entry(path, jump_day, rules)
    if entry is None:
        last_try = jump_day + rules.entry.max_wait_days
        exclusions = find_exclusions(jump_day, last_try, events, rules)
        if status == "incomplete":
            return JumpOutcome(jump_day, status, exclusions, group, carried)
        stopped, silent_days = stop_status(path, jump_day + 1, last_try, rules)
        return JumpOutcome(
            jump_day,
            status,
            exclusions,
            group,
            carried,
            stopped=stopped,
            mass_stop=path.mass_stop and stopped == "stopped",
            silent_days_at_end=silent_days,
        )
    start, end = entry + 1, entry + window_days
    exclusions = find_exclusions(jump_day, end, events, rules)
    if end > path.last_market_day:
        return JumpOutcome(jump_day, "incomplete", exclusions, group, carried, entry, end)
    crashed_on = crash_day(path, entry, end, crash_fall, rules)
    trapped = find_trapped(path, start, end, rules)
    stopped, silent_days = stop_status(path, start, end, rules)
    weekly = find_weekly(path, dates, start, end, rules)
    return JumpOutcome(
        jump_day=jump_day,
        status="complete",
        exclusions=exclusions,
        result_group=group,
        marks=carried,
        entry_day=entry,
        window_end=end,
        crashed=crashed_on is not None,
        crash_day=crashed_on,
        trapped=trapped.trapped,
        trapped_depends_on_silent_tail=trapped.depends_on_silent_tail,
        trapped_depends_on_low_confidence=trapped.depends_on_low_confidence,
        no_trade_only_run=trapped.no_trade_only_run,
        stopped=stopped,
        mass_stop=path.mass_stop and stopped == "stopped",
        silent_days_at_end=silent_days,
        exit=exit_gap(path, entry, end, rules),
        # A stock that stops for good stays in the main trapped rate.
        weekly=weekly.weekly and stopped == "trading",
        weekly_or_silent=weekly.weekly_or_silent,
    )


def overlapping(windows: Sequence[tuple[int, int] | None]) -> list[bool]:
    """Flag each of one stock's windows that starts before an earlier one has ended."""
    flags: list[bool] = []
    latest_end: int | None = None
    for window in windows:
        if window is None:
            flags.append(False)
            continue
        flags.append(latest_end is not None and window[0] <= latest_end)
        latest_end = window[1] if latest_end is None else max(latest_end, window[1])
    return flags
