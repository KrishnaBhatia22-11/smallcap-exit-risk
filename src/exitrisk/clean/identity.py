"""Follow one stock through symbol and ISIN changes without merging two companies."""

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date
from itertools import groupby

import polars as pl

from exitrisk.clean.security import issuer_code, security_type
from exitrisk.config import Definitions

COMPANY = "company"
JOINED = "same company code, new symbol and ISIN"
LONG_GAP = "same company code, new symbol and ISIN, gap too long"
TOGETHER = "symbol and ISIN changed together"
TWO_OLD = "more than one old stock fits"
TWO_NEW = "more than one new stock fits"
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


def isins_of(change: tuple[object, ...]) -> tuple[str, str]:
    """The old and the new ISIN of a row made by `describe_change`."""
    row = dict(zip(CHANGE_SCHEMA, change, strict=True))
    return str(row["old_isin"]), str(row["new_isin"])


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


class LastTrades:
    """Finds the last trade of an ISIN up to a day, without looking at later days."""

    def __init__(self, segments: list[Segment], trades: pl.DataFrame | None) -> None:
        self.spans: dict[str, list[Segment]] = {}
        for segment in segments:
            self.spans.setdefault(segment.isin, []).append(segment)
        families: dict[str, set[str]] = {}
        for segment in segments:
            if segment.kind == COMPANY:
                families.setdefault(segment.issuer, set()).add(segment.isin)
        shared = [isin for family in families.values() if len(family) > 1 for isin in family]
        self.dates: dict[str, list[date]] = {}
        if trades is not None:
            table = trades.filter(pl.col("isin").is_in(shared)).unique().sort("isin", "date")
            for isin, day in table.select("isin", "date").iter_rows():
                self.dates.setdefault(isin, []).append(day)

    def up_to(self, isin: str, day: date) -> date:
        """The last trade on or before a day. The ISIN must have traded by then."""
        begun = [segment for segment in self.spans[isin] if segment.first <= day]
        if all(segment.last <= day for segment in begun):
            return max(segment.last for segment in begun)
        known = self.dates.get(isin)
        if known is None:
            raise ValueError(f"{isin} traded before and after {day}, so its trade dates are needed")
        return known[bisect_right(known, day) - 1]


def fitting_old_stocks(
    new: Segment, families: dict[str, list[Segment]], groups: Groups, last: LastTrades, limit: int
) -> list[Segment]:
    """List the stocks of one company whose last trade was 1 to `limit` days before `new` began.

    Each stock is returned once, as its latest stretch, cut off at the last trade known that day.
    """
    latest: dict[str, Segment] = {}
    for segment in families[new.issuer]:
        if segment.isin == new.isin or segment.first > new.first:
            continue
        traded = last.up_to(segment.isin, new.first)
        stock = groups.find(segment.isin)
        known = replace(segment, last=min(segment.last, traded))
        if stock not in latest or known.last > latest[stock].last:
            latest[stock] = known
    return [old for old in latest.values() if 0 < (new.first - old.last).days <= limit]


def previous_holder(symbol: str, day: date, segments: list[Segment]) -> Segment | None:
    """The last of these stretches that used a symbol before a day."""
    earlier = [item for item in segments if item.symbol == symbol and item.first < day]
    return max(earlier, key=lambda item: item.first, default=None)


def new_company_starts(segments: list[Segment], groups: Groups) -> Iterator[list[Segment]]:
    """Give the company ISINs that are still unlinked and trade for the first time, day by day."""
    starts = sorted(
        (item for item in segments if item.kind == COMPANY),
        key=lambda item: (item.first, item.isin, item.symbol),
    )
    for _, same_day in groupby(starts, key=lambda item: item.first):
        first_stretch: dict[str, Segment] = {}
        for item in same_day:
            if groups.is_new(item):
                first_stretch.setdefault(item.isin, item)
        yield list(first_stretch.values())


def join_new_names(
    segments: list[Segment], groups: Groups, last: LastTrades, limit: int
) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    """Join companies that came back with a new symbol and a new ISIN, if only one pair fits.

    Returns the joins made and the doubtful pairs. A new ISIN is skipped if the last holder of its
    symbol was the same company: then the symbol is not new, and the same-symbol rule has decided.
    """
    families: dict[str, list[Segment]] = {}
    for segment in segments:
        if segment.kind == COMPANY:
            families.setdefault(segment.issuer, []).append(segment)
    joined: list[tuple[object, ...]] = []
    unsure: list[tuple[object, ...]] = []
    for starts in new_company_starts(segments, groups):
        pairs: list[tuple[Segment, Segment]] = []
        for new in starts:
            holder = previous_holder(new.symbol, new.first, families[new.issuer])
            if holder is None:
                fitting = fitting_old_stocks(new, families, groups, last, limit)
                pairs += [(old, new) for old in fitting]
        for old, new in pairs:
            old_count = sum(other.isin == new.isin for _, other in pairs)
            new_count = sum(other.isin == old.isin for other, _ in pairs)
            if old_count > 1:
                unsure.append(describe_change(TWO_OLD, old, new))
            elif new_count > 1:
                unsure.append(describe_change(TWO_NEW, old, new))
            else:
                groups.owner[new.isin] = groups.find(old.isin)
                joined.append(describe_change(JOINED, old, new))
    return joined, unsure


def link_identities(
    table: pl.DataFrame, rules: Definitions, trades: pl.DataFrame | None = None
) -> IdentityLinks:
    """Give every (symbol, ISIN) pair a stock_id. Doubtful links are listed, not made.

    The same ISIN is always the same stock. A brand-new ISIN continues an old stock if it starts
    within the allowed gap, with the same company code and kind of security, and either

    - the symbol stayed the same, or
    - the symbol is new too, it is a company, and exactly one old stock fits.

    Everything is decided on the new ISIN's first day, in date order, from trades up to that day.
    `trades` holds the isin and date of real trades. It is needed only if an old ISIN trades both
    before and after a new ISIN of the same company begins.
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
    # Same-symbol links come first. That is safe: an ISIN is linked only on its own first day, so a
    # link made for a later ISIN cannot change how ISINs seen before it are grouped.
    for old, new in changes_under_one_symbol(segments):
        if groups.find(old.isin) == groups.find(new.isin):
            continue
        reason = why_not(old, new, groups, limit)
        if reason is None:
            groups.owner[new.isin] = groups.find(old.isin)
            linked.append(describe_change("new ISIN, same symbol", old, new))
        else:
            doubtful.append(describe_change(reason, old, new))
    joined, unsure = join_new_names(segments, groups, LastTrades(segments, trades), limit)
    linked += joined
    still_apart = [row for row in doubtful if len(set(map(groups.find, isins_of(row)))) > 1]
    doubtful = [*still_apart, *unsure, *changed_together(segments, groups, limit, unsure)]
    ids = [(item.symbol, item.isin, groups.find(item.isin)) for item in segments]
    return IdentityLinks(
        ids=pl.DataFrame(ids, schema=ID_SCHEMA, orient="row").unique().sort(list(ID_SCHEMA)),
        linked=pl.DataFrame(linked, schema=CHANGE_SCHEMA, orient="row"),
        doubtful=pl.DataFrame(doubtful, schema=CHANGE_SCHEMA, orient="row"),
    )


def changed_together(
    segments: list[Segment], groups: Groups, limit: int, listed: list[tuple[object, ...]]
) -> list[tuple[object, ...]]:
    """List the other cases where a stock seems to have come back with a new symbol and ISIN."""
    known = {isins_of(row) for row in listed}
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
                if (old.isin, new.isin) in known:
                    continue
                if old.kind == COMPANY and old.last != last_day[groups.find(old.isin)]:
                    continue
                if gap <= limit:
                    found.append(describe_change(TOGETHER, old, new))
                elif old.kind == COMPANY:
                    found.append(describe_change(LONG_GAP, old, new))
    return found


def later_stocks(stocks: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """For each company, find the next stock with the same company code that starts after it ends.

    This looks into the future. It is for reports only, never for a rule or a model.
    """
    companies = stocks.filter(pl.col("security_type") == COMPANY).select(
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
