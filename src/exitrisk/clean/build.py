"""Build the clean dataset, one year at a time.

It writes the panel (one file per year), calendar, stocks, actions, events and doubtful days.
It never works out a jump, a locked day or any outcome.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from exitrisk.clean.actions import effective_days, limit_unknown_days
from exitrisk.clean.breaks import leftover_breaks, price_steps
from exitrisk.clean.build_mark import KEY, rules_mark
from exitrisk.clean.calendar import fill_no_trade_days, on_trading_days, trading_calendar
from exitrisk.clean.corporate import action_status, add_demerger_decisions, match_actions
from exitrisk.clean.doubtful import place_doubtful_days
from exitrisk.clean.identity import (
    JOINED,
    IdentityLinks,
    identity_segments,
    join_segments,
    later_stocks,
    link_identities,
)
from exitrisk.clean.security import security_type
from exitrisk.clean.sessions import describe_sessions
from exitrisk.clean.stops import stop_labels
from exitrisk.config import Definitions
from exitrisk.ingest.download import DataConfig

PANEL_COLUMNS = [
    "stock_id",
    "date",
    "day",
    "traded",
    "symbol",
    "isin",
    "series",
    "security_type",
    "is_company",
    "open",
    "high",
    "low",
    "close",
    "last",
    "prev_close",
    "volume",
    "turnover",
    "trades",
    "adj_factor_cumulative",
    "adj_close",
    "last_raw_close",
    "in_top_list",
    "top_list_rank",
    "delivery_qty",
    "delivery_pct",
    "last_traded_date",
    "open_step",
    "price_break",
    "limit_known",
]
EVENT_COLUMNS = ["stock_id", "date", "day", "kind", "ex_date"]


@dataclass
class Overview:
    """What a first look at every year gives: identities, calendar and spans.

    `left_out` lists the sessions that are not trading days, because no company traded.
    """

    links: IdentityLinks
    segments: pl.DataFrame
    calendar: pl.DataFrame
    left_out: pl.DataFrame
    spans: pl.DataFrame


@dataclass
class YearState:
    """What one year hands to the next."""

    last_rows: pl.DataFrame | None = None
    waiting: pl.DataFrame | None = None
    resolved: list[pl.DataFrame] = field(default_factory=list)
    changes: list[pl.DataFrame] = field(default_factory=list)
    breaks: list[pl.DataFrame] = field(default_factory=list)


def years_of(config: DataConfig) -> range:
    """The years to build."""
    return range(config.panel.first_year, config.panel.last_year + 1)


def read_yearly(config: DataConfig, raw_dir: Path, name: str, year: int) -> pl.DataFrame:
    """Read one yearly source file."""
    return pl.read_parquet(raw_dir / config.yearly[name].format(year=year), hive_partitioning=False)


def read_prices(
    config: DataConfig, rules: Definitions, raw_dir: Path
) -> Iterator[tuple[int, pl.DataFrame]]:
    """Yield the source prices on trading days, one year at a time."""
    for year in years_of(config):
        yield year, on_trading_days(read_yearly(config, raw_dir, "prices_adjusted", year), rules)


def first_look(config: DataConfig, rules: Definitions, raw_dir: Path) -> Overview:
    """Read every year once, keeping only small summaries."""
    segments, sessions, trades = [], [], []
    is_company = security_type(rules.security) == "company"
    for year, rows in read_prices(config, rules, raw_dir):
        segments.append(identity_segments(rows))
        trades.append(rows.filter(is_company).select("isin", "date"))
        every_session = read_yearly(config, raw_dir, "prices_adjusted", year)
        sessions.append(
            every_session.group_by("date").agg(
                pl.len().cast(pl.Int64).alias("instruments"),
                is_company.sum().cast(pl.Int64).alias("companies"),
                pl.col("turnover").sum(),
            )
        )
    all_segments = join_segments(segments)
    links = link_identities(all_segments, rules, pl.concat(trades))
    with_ids = all_segments.join(links.ids, on=["symbol", "isin"])
    marked = describe_sessions(pl.concat(sessions), config.panel)
    days = marked.filter(pl.col("company_session"))
    spans = with_ids.group_by("stock_id").agg(pl.col("first").min(), pl.col("last").max())
    return Overview(
        links=links,
        segments=with_ids,
        calendar=trading_calendar(days).join(days, on="date", maintain_order="left"),
        left_out=marked.filter(~pl.col("company_session")),
        spans=spans.sort("stock_id"),
    )


def load_actions(config: DataConfig, raw_dir: Path, overview: Overview) -> pl.DataFrame:
    """Read all actions, find their stock, and add the publisher's demerger decisions."""
    actions = pl.concat(
        [read_yearly(config, raw_dir, "actions", year) for year in years_of(config)]
    ).unique(maintain_order=True)
    start = overview.calendar["date"][0]
    factors = pl.read_parquet(raw_dir / config.single["demerger_factors"]).filter(
        pl.col("ex_date") >= start
    )
    matched = match_actions(actions, overview.segments)
    return add_demerger_decisions(matched, match_actions(factors, overview.segments))


def top_lists(config: DataConfig, raw_dir: Path, overview: Overview) -> pl.DataFrame:
    """Read the monthly top-500 lists with stock_ids."""
    by_isin = overview.segments.group_by("isin").agg(pl.col("stock_id").first())
    return (
        pl.read_parquet(raw_dir / config.single["universe"])
        .join(by_isin, on="isin", how="left")
        .select("rebalance_date", "valid_to", "rank", "symbol", "isin", "stock_id")
    )


def add_top_list(panel: pl.DataFrame, days: pl.DataFrame, lists: pl.DataFrame) -> pl.DataFrame:
    """Mark list members on each day. Without a valid list the answer is empty, not False."""
    periods = lists.select("rebalance_date", "valid_to").unique().sort("rebalance_date")
    valid = (
        days.select("date")
        .sort("date")
        .join_asof(periods, left_on="date", right_on="rebalance_date", strategy="backward")
        .filter(pl.col("date") <= pl.col("valid_to"))
        .select("date", "rebalance_date")
    )
    members = (
        lists.filter(pl.col("stock_id").is_not_null())
        .group_by("rebalance_date", "stock_id")
        .agg(pl.col("rank").min().alias("top_list_rank"))
    )
    return (
        panel.join(valid, on="date", how="left", maintain_order="left")
        .join(members, on=["rebalance_date", "stock_id"], how="left", maintain_order="left")
        .with_columns(
            in_top_list=pl.when(pl.col("rebalance_date").is_not_null()).then(
                pl.col("top_list_rank").is_not_null()
            )
        )
    )


def resolve_actions(state: YearState, rows: pl.DataFrame) -> pl.DataFrame:
    """Find which waiting actions reach the price this year. The others keep waiting."""
    assert state.waiting is not None
    tried = effective_days(state.waiting, rows)
    done = tried.filter(pl.col("effective_date").is_not_null())
    state.waiting = tried.filter(pl.col("effective_date").is_null()).drop("effective_date")
    state.resolved.append(done)
    return done


def build_year(
    rows: pl.DataFrame,
    delivery: pl.DataFrame,
    overview: Overview,
    lists: pl.DataFrame,
    state: YearState,
    rules: Definitions,
) -> pl.DataFrame:
    """Turn one year of source rows into panel rows, and update the state."""
    start, end = rows["date"].min(), rows["date"].max()
    rows = rows.join(overview.links.ids, on=["symbol", "isin"], how="left")
    earlier = rows.clear() if state.last_rows is None else state.last_rows
    stepped = price_steps(pl.concat([earlier, rows]), rules).with_columns(
        factor_change=pl.col("adj_factor_cumulative").shift(1).over("stock_id")
        / pl.col("adj_factor_cumulative"),
        close_before=pl.col("close").shift(1).over("stock_id"),
    )
    stepped = stepped.filter(pl.col("date") >= start)
    done = resolve_actions(state, rows)
    keys = done.select("stock_id", date="effective_date").unique()
    state.changes.append(
        stepped.join(keys, on=["stock_id", "date"], how="semi").select(
            "stock_id",
            "factor_change",
            effective_date="date",
            last_raw_close="close_before",
            step_left="open_step",
        )
    )
    state.breaks.append(
        stepped.filter(pl.col("price_break")).select(
            "stock_id",
            "date",
            "symbol",
            "last_traded_date",
            "close_before",
            "open",
            "open_step",
            "factor_change",
        )
    )
    state.last_rows = (
        pl.concat([earlier, rows]).sort("stock_id", "date").group_by("stock_id").last()
    ).select(rows.columns)
    days = overview.calendar.filter(pl.col("date").is_between(start, end)).select("day", "date")
    dated = done.join(
        state.changes[-1].select("stock_id", "effective_date", "last_raw_close"),
        on=["stock_id", "effective_date"],
        how="left",
    )
    unknown = limit_unknown_days(dated, rules).with_columns(limit_known=pl.lit(False))
    panel = (
        fill_no_trade_days(stepped, days, overview.spans, earlier)
        .with_columns(security_type(rules.security))
        .with_columns(is_company=pl.col("security_type") == "company")
        .join(
            delivery.select("date", "symbol", "series", "delivery_qty", "delivery_pct"),
            on=["date", "symbol", "series"],
            how="left",
            maintain_order="left",
        )
        .join(unknown, on=["stock_id", "date"], how="left", maintain_order="left")
        .with_columns(pl.col("limit_known").fill_null(True), pl.col("price_break").fill_null(False))
    )
    return add_top_list(panel, days, lists).select(PANEL_COLUMNS).sort("stock_id", "date")


def join_days(links: IdentityLinks) -> pl.DataFrame:
    """The first day of each company that was joined under a new symbol and a new ISIN.

    The publisher's adjustment factor does not carry over such a change, so prices before and after
    it cannot be compared.
    """
    joined = links.linked.filter(pl.col("reason") == JOINED)
    return joined.join(
        links.ids, left_on=["new_symbol", "new_isin"], right_on=["symbol", "isin"]
    ).select("stock_id", date="new_first")


def known_breaks(actions: pl.DataFrame, breaks: pl.DataFrame, joins: pl.DataFrame) -> pl.DataFrame:
    """The price breaks that the price itself or a join shows, without the doubtful days."""
    leftover = actions.filter(pl.col("leftover_break")).select("stock_id", date="effective_date")
    return pl.concat([breaks.select("stock_id", "date"), leftover, joins]).unique()


def make_events(
    actions: pl.DataFrame, breaks: pl.DataFrame, doubtful: pl.DataFrame, calendar: pl.DataFrame
) -> pl.DataFrame:
    """List the events that can keep a jump out of the main rates, with their day.

    An action after the stock's last trade has no price effect. It is placed on the first trading
    day from its ex-date, so that a window that includes that day still sees it.

    A price break is an unexplained step, a step that is left after an adjusted action, the first
    day after a join under a new symbol and ISIN, or a doubtful day.
    """
    demerger = {"adjusted": "adjusted_demerger", "not_adjusted": "unadjusted_demerger"}
    days = calendar.select("date", "day").sort("date")
    from_actions = (
        actions.filter(
            pl.col("type").is_in(["demerger", "rights", "merger", "buyback"])
            & pl.col("stock_id").is_not_null()
        )
        .with_columns(
            kind=pl.when(pl.col("type") == "demerger")
            .then(pl.col("status").replace_strict(demerger, default="unclear_demerger"))
            .otherwise("type"),
            wanted=pl.coalesce("effective_date", "ex_date"),
        )
        .sort("wanted")
        .join_asof(days, left_on="wanted", right_on="date", strategy="forward")
        .filter(pl.col("date").is_not_null())
        .select(EVENT_COLUMNS)
    )
    from_breaks = (
        pl.concat([breaks, doubtful.select("stock_id", "date")])
        .join(days, on="date")
        .select(
            "stock_id",
            "date",
            "day",
            kind=pl.lit("price_break"),
            ex_date=pl.lit(None, dtype=pl.Date),
        )
    )
    return pl.concat([from_actions, from_breaks]).unique().sort(EVENT_COLUMNS)


def describe_stocks(
    config: DataConfig, rules: Definitions, raw_dir: Path, overview: Overview
) -> pl.DataFrame:
    """One line per stock: names, type, first and last trade, and silent days at the end."""
    counts, names = [], []
    for _, rows in read_prices(config, rules, raw_dir):
        named = rows.join(overview.links.ids, on=["symbol", "isin"])
        counts.append(named.group_by("stock_id").agg(pl.len().cast(pl.Int64).alias("rows")))
        names.append(
            named.sort("date")
            .group_by("stock_id")
            .agg(
                pl.col("date").last(),
                pl.col("symbol").last(),
                pl.col("isin").last(),
                pl.col("name").filter(pl.col("name") != "").last(),
            )
        )
    traded = pl.concat(counts).group_by("stock_id").agg(traded_days=pl.col("rows").sum())
    latest = (
        pl.concat(names)
        .sort("date")
        .group_by("stock_id")
        .agg(pl.col("symbol").last(), pl.col("isin").last(), pl.col("name").drop_nulls().last())
    )
    used = overview.links.ids.group_by("stock_id").agg(
        pl.col("symbol").unique().sort().str.join(", ").alias("all_symbols"),
        pl.col("isin").unique().sort().str.join(", ").alias("all_isins"),
    )
    days = overview.calendar.select("date", "day")
    last_day = overview.calendar["day"].max()
    return (
        overview.spans.join(latest, on="stock_id")
        .join(used, on="stock_id")
        .join(traded, on="stock_id")
        .join(days.rename({"date": "first", "day": "first_day"}), on="first")
        .join(days.rename({"date": "last", "day": "last_day"}), on="last")
        .with_columns(
            silent_days_at_end=pl.lit(last_day) - pl.col("last_day"),
            no_trade_days=pl.col("last_day") - pl.col("first_day") + 1 - pl.col("traded_days"),
        )
        .rename({"first": "first_traded_date", "last": "last_traded_date"})
        .select(
            "stock_id",
            "symbol",
            "name",
            "isin",
            "all_symbols",
            "all_isins",
            "first_traded_date",
            "last_traded_date",
            "traded_days",
            "no_trade_days",
            "silent_days_at_end",
        )
        .sort("stock_id")
    )


def split_actions(actions: pl.DataFrame, overview: Overview) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Separate actions that can reach a price in this data from those that cannot.

    An action on or before a stock's first row has no earlier price here to compare with.
    """
    marked = actions.join(overview.spans, on="stock_id", how="left", maintain_order="left")
    can = (pl.col("ex_date") > pl.col("first")).fill_null(False)
    return (
        marked.filter(can).drop("first", "last"),
        marked.filter(~can).drop("first", "last"),
    )


def traded_days(out_dir: Path, stock_ids: pl.Series) -> pl.DataFrame:
    """The days on which these stocks traded, from the finished panel. No price is read."""
    return (
        pl.scan_parquet(sorted((out_dir / "panel").glob("panel_*.parquet")))
        .filter(pl.col("traded") & pl.col("stock_id").is_in(stock_ids.to_list()))
        .select("stock_id", "date")
        .collect()
    )


def build_panel(
    config: DataConfig, rules: Definitions, raw_dir: Path, out_dir: Path, listed: pl.DataFrame
) -> None:
    """Build every output file. `listed` holds the doubtful days."""
    overview = first_look(config, rules, raw_dir)
    lists = top_lists(config, raw_dir, overview)
    reachable, unreachable = split_actions(load_actions(config, raw_dir, overview), overview)
    state = YearState(waiting=reachable)
    (out_dir / "panel").mkdir(parents=True, exist_ok=True)
    for year, rows in read_prices(config, rules, raw_dir):
        delivery = read_yearly(config, raw_dir, "delivery", year)
        panel = build_year(rows, delivery, overview, lists, state, rules)
        panel.write_parquet(out_dir / "panel" / f"panel_{year}.parquet")
    assert state.waiting is not None
    never = pl.concat([state.waiting, unreachable]).with_columns(
        effective_date=pl.lit(None, dtype=pl.Date)
    )
    actions = action_status(
        pl.concat([*state.resolved, never]), pl.concat(state.changes), config.panel
    )
    actions = leftover_breaks(actions, rules)
    order = ["ex_date", "stock_id", "symbol", "type", "raw_subject", "isin"]
    actions = actions.sort(order, maintain_order=True, nulls_last=True)
    breaks = known_breaks(actions, pl.concat(state.breaks), join_days(overview.links))
    ids = overview.links.ids
    checked = ids.filter(pl.col("isin").is_in(listed["isin"].to_list()))["stock_id"]
    doubtful = place_doubtful_days(listed, ids, traded_days(out_dir, checked))
    events = make_events(actions, breaks, doubtful, overview.calendar)
    already = breaks.with_columns(already_a_break=pl.lit(True))
    doubtful = (
        doubtful.join(overview.calendar.select("date", "day"), on="date", maintain_order="left")
        .join(already, on=["stock_id", "date"], how="left", maintain_order="left")
        .with_columns(pl.col("already_a_break").fill_null(False))
        .select("stock_id", "date", "day", "type", "already_a_break")
    )
    stocks = describe_stocks(config, rules, raw_dir, overview).with_columns(
        security_type(rules.security)
    )
    stocks = stop_labels(
        stocks.join(later_stocks(stocks, rules), on="stock_id", how="left", maintain_order="left"),
        rules,
    )
    overview.calendar.write_parquet(out_dir / "calendar.parquet")
    actions.write_parquet(out_dir / "actions.parquet")
    mark = {KEY: rules_mark(rules)}
    events.write_parquet(out_dir / "events.parquet", metadata=mark)
    doubtful.write_parquet(out_dir / "doubtful_days.parquet", metadata=mark)
    stocks.write_parquet(out_dir / "stocks.parquet")
