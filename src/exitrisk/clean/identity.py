"""Follow one stock through symbol and ISIN changes without merging two companies."""

from dataclasses import dataclass
from datetime import date

import polars as pl

from exitrisk.clean.security import issuer_code, security_type
from exitrisk.config import Definitions

LONG_GAP = "same company code, new symbol and ISIN, gap too long"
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
    """Summarise source rows into unbroken stretches: one symbol, one ISIN, first and last day."""
    changed = (pl.col("isin") != pl.col("isin").shift(1)).fill_null(True)
    return (
        rows.select("symbol", "isin", "date")
        .sort("symbol", "date")
        .with_columns(stretch=changed.cast(pl.Int64).cum_sum().over("symbol"))
        .group_by("symbol", "isin", "stretch")
        .agg(pl.col("date").min().alias("first"), pl.col("date").max().alias("last"))
        .select("symbol", "isin", "first", "last")
        .sort("first", "symbol", "isin")
    )


def join_segments(parts: list[pl.DataFrame]) -> pl.DataFrame:
    """Join stretches that were cut only because the rows were read in parts, such as by year."""
    ends = [
        part.select("symbol", "isin", date=edge) for part in parts for edge in ("first", "last")
    ]
    return identity_segments(pl.concat(ends).unique())


def describe_change(reason: str, old: Segment, new: Segment) -> tuple[object, ...]:
    """Write one identity change as a table row."""
    gap = (new.first - old.last).days
    return (reason, old.symbol, old.isin, old.last, new.symbol, new.isin, new.first, gap)


class Groups:
    """ISINs grouped into stocks. The stock_id is the group's first ISIN."""

    def __init__(self, segments: list[Segment]) -> None:
        self.owner = {segment.isin: segment.isin for segment in segments}
        self.first_seen: dict[str, date] = {}
        for segment in segments:
            earlier = self.first_seen.get(segment.isin, segment.first)
            self.first_seen[segment.isin] = min(earlier, segment.first)

    def find(self, isin: str) -> str:
        """The stock_id of an ISIN."""
        while self.owner[isin] != isin:
            isin = self.owner[isin]
        return isin

    def is_new(self, segment: Segment) -> bool:
        """Say whether this stretch is the first time its ISIN was ever seen."""
        unlinked = self.owner[segment.isin] == segment.isin
        return unlinked and self.first_seen[segment.isin] == segment.first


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


def why_not(old: Segment, new: Segment, groups: Groups, limit: int) -> str | None:
    """Give the reason two ISINs under one symbol are not linked, or None if they are.

    Only facts known on the first day of the new ISIN are used, so later rows cannot change it.
    """
    if old.issuer != new.issuer:
        return "same symbol, different company code"
    if old.kind != new.kind:
        return "same symbol, different kind of security"
    if (new.first - old.last).days > limit:
        return "same symbol and company code, gap too long"
    if not groups.is_new(new):
        return "new ISIN already traded before"
    return None


def link_identities(table: pl.DataFrame, rules: Definitions) -> IdentityLinks:
    """Give every (symbol, ISIN) pair a stock_id. Doubtful links are listed, not made.

    The same ISIN is always the same stock. A brand-new ISIN under the same symbol is the same stock
    if it starts within the allowed gap and has the same company code and kind of security.
    """
    if table.filter(pl.col("isin").is_null() | (pl.col("isin") == "")).height:
        raise ValueError("some rows have no ISIN; count and remove them before linking")
    described = table.with_columns(
        issuer_code(rules.security).alias("issuer"), security_type(rules.security)
    )
    columns = ("symbol", "isin", "first", "last", "issuer", "security_type")
    segments = [Segment(*row) for row in described.select(columns).iter_rows()]
    limit = rules.identity.max_gap_calendar_days
    groups = Groups(segments)
    linked: list[tuple[object, ...]] = []
    doubtful: list[tuple[object, ...]] = []
    for old, new in changes_under_one_symbol(segments):
        if groups.find(old.isin) == groups.find(new.isin):
            continue
        reason = why_not(old, new, groups, limit)
        if reason is None:
            groups.owner[new.isin] = groups.find(old.isin)
            linked.append(describe_change("new ISIN, same symbol", old, new))
        else:
            doubtful.append(describe_change(reason, old, new))
    doubtful += changed_together(segments, groups, limit)
    ids = [(item.symbol, item.isin, groups.find(item.isin)) for item in segments]
    return IdentityLinks(
        ids=pl.DataFrame(ids, schema=ID_SCHEMA, orient="row").unique().sort(list(ID_SCHEMA)),
        linked=pl.DataFrame(linked, schema=CHANGE_SCHEMA, orient="row"),
        doubtful=pl.DataFrame(doubtful, schema=CHANGE_SCHEMA, orient="row"),
    )


def changed_together(
    segments: list[Segment], groups: Groups, limit: int
) -> list[tuple[object, ...]]:
    """List cases where one company seems to have come back with a new symbol and a new ISIN."""
    by_issuer: dict[tuple[str, str], list[Segment]] = {}
    for segment in segments:
        by_issuer.setdefault((segment.issuer, segment.kind), []).append(segment)
    last_day: dict[str, date] = {}
    for segment in segments:
        stock = groups.find(segment.isin)
        last_day[stock] = max(segment.last, last_day.get(stock, segment.last))
    found: list[tuple[object, ...]] = []
    for family in by_issuer.values():
        for old in family:
            for new in family:
                gap = (new.first - old.last).days
                apart = groups.find(old.isin) != groups.find(new.isin)
                if gap <= 0 or not apart or old.symbol == new.symbol or not groups.is_new(new):
                    continue
                if gap <= limit:
                    found.append(describe_change("symbol and ISIN changed together", old, new))
                elif old.kind == "company" and old.last == last_day[groups.find(old.isin)]:
                    found.append(describe_change(LONG_GAP, old, new))
    return found


def later_stocks(stocks: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """For each company, find the next stock with the same company code that starts after it ends.

    This looks into the future. It is for reports only, never for a rule or a model.
    """
    companies = stocks.filter(pl.col("security_type") == "company").select(
        "stock_id",
        "first_traded_date",
        "last_traded_date",
        issuer_code(rules.security, "stock_id").alias("issuer"),
    )
    later = companies.select("issuer", later_stock_id="stock_id", later_first="first_traded_date")
    return (
        companies.join(later, on="issuer")
        .filter(pl.col("later_first") > pl.col("last_traded_date"))
        .sort("stock_id", "later_first", "later_stock_id")
        .group_by("stock_id", maintain_order=True)
        .agg(pl.col("later_stock_id").first())
    )
