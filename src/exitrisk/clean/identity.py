"""Follow one stock through symbol and ISIN changes without merging two companies."""

from dataclasses import dataclass
from datetime import date

import polars as pl

from exitrisk.clean.security import issuer_code, security_type
from exitrisk.config import Definitions

ID_SCHEMA = {"symbol": pl.String, "isin": pl.String, "stock_id": pl.String}
CHANGE_SCHEMA = {
    "reason": pl.String,
    "old_symbol": pl.String,
    "old_isin": pl.String,
    "old_last": pl.Date,
    "new_symbol": pl.String,
    "new_isin": pl.String,
    "new_first": pl.Date,
    "gap_calendar_days": pl.Int64,
}


@dataclass(frozen=True)
class IdentityLinks:
    """The stock_id of each (symbol, ISIN), the links made, and the links that look doubtful."""

    ids: pl.DataFrame
    linked: pl.DataFrame
    doubtful: pl.DataFrame


@dataclass(frozen=True)
class Segment:
    """One symbol and ISIN pair, with its first and last day."""

    symbol: str
    isin: str
    first: date
    last: date
    issuer: str
    kind: str


def identity_segments(rows: pl.DataFrame) -> pl.DataFrame:
    """Summarise source rows into one line per symbol and ISIN pair."""
    return (
        rows.group_by("symbol", "isin")
        .agg(pl.col("date").min().alias("first"), pl.col("date").max().alias("last"))
        .sort("first", "symbol", "isin")
    )


def describe_change(reason: str, old: Segment, new: Segment) -> tuple[object, ...]:
    """Write one identity change as a table row."""
    gap = (new.first - old.last).days
    return (reason, old.symbol, old.isin, old.last, new.symbol, new.isin, new.first, gap)


class Groups:
    """ISINs grouped into stocks, with the days on which each group traded."""

    def __init__(self, segments: list[Segment]) -> None:
        self.owner = {segment.isin: segment.isin for segment in segments}
        self.spans: dict[str, tuple[date, date]] = {}
        for segment in segments:
            first, last = self.spans.get(segment.isin, (segment.first, segment.last))
            self.spans[segment.isin] = (min(first, segment.first), max(last, segment.last))

    def find(self, isin: str) -> str:
        """The first ISIN of the group. It is the stock_id."""
        while self.owner[isin] != isin:
            isin = self.owner[isin]
        return isin

    def join(self, old: str, new: str) -> bool:
        """Join two groups if one ended before the other began. Say whether they are one now."""
        first, second = self.find(old), self.find(new)
        if first == second:
            return True
        if self.spans[first][1] >= self.spans[second][0]:
            return False
        self.owner[second] = first
        self.spans[first] = (self.spans[first][0], self.spans[second][1])
        return True


def changes_under_one_symbol(segments: list[Segment]) -> list[tuple[Segment, Segment]]:
    """List each time a symbol moved to another ISIN, in date order."""
    latest: dict[str, Segment] = {}
    changes: list[tuple[Segment, Segment]] = []
    for segment in sorted(segments, key=lambda item: (item.first, item.last, item.isin)):
        old = latest.get(segment.symbol)
        if old is not None and old.isin != segment.isin:
            changes.append((old, segment))
        latest[segment.symbol] = segment
    return sorted(changes, key=lambda change: (change[1].first, change[1].isin))


def link_identities(table: pl.DataFrame, rules: Definitions) -> IdentityLinks:
    """Give every (symbol, ISIN) pair a stock_id. Doubtful links are listed, not made.

    The same ISIN is always the same stock. A new ISIN under the same symbol is the same stock only
    if it starts within the allowed gap, has the same company code and kind of security, and the
    two histories do not overlap.
    """
    described = table.with_columns(
        issuer_code(rules.security).alias("issuer"), security_type(rules.security)
    )
    segments = [
        Segment(*row)
        for row in described.select(
            "symbol", "isin", "first", "last", "issuer", "security_type"
        ).iter_rows()
    ]
    limit = rules.identity.max_gap_calendar_days
    groups = Groups(segments)
    linked: list[tuple[object, ...]] = []
    doubtful: list[tuple[object, ...]] = []
    for old, new in changes_under_one_symbol(segments):
        gap = (new.first - old.last).days
        if old.issuer != new.issuer:
            reason = "same symbol, different company code"
        elif old.kind != new.kind:
            reason = "same symbol, different kind of security"
        elif gap > limit:
            reason = "same symbol and company code, gap too long"
        elif not groups.join(old.isin, new.isin):
            reason = "histories overlap"
        else:
            linked.append(describe_change("new ISIN, same symbol", old, new))
            continue
        doubtful.append(describe_change(reason, old, new))
    doubtful += changed_together(segments, groups, limit)
    ids = [(item.symbol, item.isin, groups.find(item.isin)) for item in segments]
    return IdentityLinks(
        ids=pl.DataFrame(ids, schema=ID_SCHEMA, orient="row").unique().sort("stock_id", "symbol"),
        linked=pl.DataFrame(linked, schema=CHANGE_SCHEMA, orient="row"),
        doubtful=pl.DataFrame(doubtful, schema=CHANGE_SCHEMA, orient="row"),
    )


def changed_together(
    segments: list[Segment], groups: Groups, limit: int
) -> list[tuple[object, ...]]:
    """List cases where one company's symbol and ISIN seem to have changed on the same day."""
    by_issuer: dict[tuple[str, str], list[Segment]] = {}
    for segment in segments:
        by_issuer.setdefault((segment.issuer, segment.kind), []).append(segment)
    found: list[tuple[object, ...]] = []
    for family in by_issuer.values():
        for old in family:
            for new in family:
                close = 0 < (new.first - old.last).days <= limit
                apart = groups.find(old.isin) != groups.find(new.isin)
                if close and apart and old.symbol != new.symbol:
                    found.append(describe_change("symbol and ISIN changed together", old, new))
    return found
