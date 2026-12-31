"""Counting the jumps that doubtful days and demergers keep out of the main results."""

from datetime import date, timedelta

import polars as pl
import pytest

from exitrisk.checks.affected import Affected, affected_jumps
from tests.helpers import RULES

JUMP = 100


def when(day: int) -> date:
    return date(2015, 1, 1) + timedelta(days=day)


def affected(
    doubtful: list[tuple[int, bool]], events: list[tuple[int, str]], stock: str = "A"
) -> Affected:
    """One jump of stock A on day 100. A doubtful day is also an event, as in the real files."""
    jumps = pl.DataFrame({"stock_id": ["A"], "symbol": ["AAA"], "date": [when(100)], "day": [JUMP]})
    both = {*events, *((day, "price_break") for day, _ in doubtful)}
    listed = pl.DataFrame(
        [(stock, when(day), day, "wrong ratio", already) for day, already in doubtful],
        schema={
            **{"stock_id": pl.String, "date": pl.Date, "day": pl.Int64},
            **{"type": pl.String, "already_a_break": pl.Boolean},
        },
        orient="row",
    )
    happened = pl.DataFrame(
        [(stock, when(day), day, kind) for day, kind in sorted(both)],
        schema={"stock_id": pl.String, "date": pl.Date, "day": pl.Int64, "kind": pl.String},
        orient="row",
    )
    return affected_jumps(jumps, happened, listed, RULES)


def counts(found: Affected) -> list[tuple[int, int]]:
    """Jumps with such a day, and jumps for which it is the only reason."""
    return [row[2:] for row in found.groups.iter_rows()]


@pytest.mark.parametrize(("day", "inside"), [(70, 0), (71, 1), (100, 1), (101, 0)])
def test_only_the_30_days_up_to_the_jump_are_looked_at(day: int, inside: int) -> None:
    found = affected([(day, False)], [])
    assert counts(found) == [(inside, inside), (0, 0), (0, 0), (0, 0)]
    assert found.either == found.jumps.height == inside
    found = affected([], [(day, "adjusted_demerger")])
    assert counts(found) == [(0, 0), (inside, inside), (0, 0), (inside, inside)]
    assert found.either == inside


def test_a_day_is_the_only_reason_only_without_another_problem() -> None:
    assert counts(affected([(90, True)], []))[0] == (1, 0)  # It was a break before the list.
    assert counts(affected([(90, False)], [(80, "rights")]))[0] == (1, 0)
    assert counts(affected([(90, False)], [(80, "price_break")]))[0] == (1, 0)
    assert counts(affected([(90, False)], [(80, "buyback")]))[0] == (1, 1)


def test_the_kinds_of_demerger_are_kept_apart_and_a_jump_counts_once() -> None:
    found = affected([(95, False)], [(80, "adjusted_demerger"), (81, "unclear_demerger")])
    assert counts(found) == [(1, 0), (1, 0), (1, 0), (1, 0)]
    assert (found.either, found.jumps.height) == (1, 3)
    only = affected([], [(80, "adjusted_demerger"), (81, "unadjusted_demerger")])
    assert counts(only) == [(0, 0), (1, 0), (1, 0), (1, 1)]


def test_a_day_of_another_stock_touches_nothing() -> None:
    assert affected([(90, False)], [(90, "adjusted_demerger")], stock="B").either == 0
