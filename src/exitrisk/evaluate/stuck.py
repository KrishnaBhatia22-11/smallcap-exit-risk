"""How much a holder lost during a run of blocked days, however long the run was."""

from collections.abc import Iterator

from exitrisk.outcomes.path import StockPath


def is_blocked(path: StockPath, day: int) -> bool:
    """Nobody could sell: locked at the lower limit, or no trade at all."""
    return path.is_lower_locked(day) or not path.did_trade(day)


def blocked_spans(path: StockPath, start: int, end: int) -> Iterator[tuple[int, int]]:
    """Yield the first and last day of each run of blocked days from `start` to `end`."""
    first: int | None = None
    for day in range(start, end + 1):
        if is_blocked(path, day):
            first = day if first is None else first
        elif first is not None:
            yield first, day - 1
            first = None
    if first is not None:
        yield first, end


def worst_stuck_loss(path: StockPath, start: int, end: int, *, until_sale: bool) -> float:
    """The worst loss of one run, as a number of 0 or below.

    It compares the last close of the run with the last close before the run. With `until_sale` it
    goes on to the first close at which a sale was possible, or to the last day of the window.
    """
    losses = [0.0]
    for first, last in blocked_spans(path, start, end):
        stop = min(last + 1, end) if until_sale else last
        losses.append(path.price(stop) / path.price(first - 1) - 1)
    return min(losses)
