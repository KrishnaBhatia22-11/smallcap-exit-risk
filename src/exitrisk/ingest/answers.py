"""Answers to questions 6a-6g of Phase 0, each with real rows as evidence."""

from dataclasses import dataclass

import polars as pl

from exitrisk.ingest.checks import (
    KEYS,
    adjustment_changes,
    resolve_action_symbols,
    unexplained_price_steps,
    value_differences,
    with_previous_row,
)
from exitrisk.ingest.markdown import counts_to_markdown, show, to_markdown

HALF_PAISA = 0.005


@dataclass(frozen=True)
class Tables:
    """Every table the profiler needs, for one set of years."""

    adjusted: pl.DataFrame
    raw: pl.DataFrame | None
    delivery: pl.DataFrame
    actions: pl.DataFrame
    universe: pl.DataFrame
    history: pl.DataFrame
    demergers: pl.DataFrame


def universe_months(universe: pl.DataFrame) -> pl.DataFrame:
    """Describe each monthly list, and the gap in days until the next one starts."""
    return (
        universe.group_by("rebalance_date")
        .agg(
            pl.col("valid_to").max(),
            pl.len().cast(pl.Int64).alias("stocks"),
            pl.col("symbol").n_unique().cast(pl.Int64).alias("different symbols"),
            (pl.col("isin").str.len_chars() != 12).sum().cast(pl.Int64).alias("without ISIN"),
        )
        .sort("rebalance_date")
        .with_columns(next_list=pl.col("rebalance_date").shift(-1))
        .with_columns(uncovered_days=(pl.col("next_list") - pl.col("valid_to")).dt.total_days() - 1)
    )


def answer_a(tables: Tables) -> str:
    """Is the top-500 list dated by month, with 500 stocks every month?"""
    months = universe_months(tables.universe)
    full = months.filter((pl.col("stocks") == 500) & (pl.col("different symbols") == 500)).height
    gaps = months.filter(pl.col("uncovered_days") > 0)
    no_isin = months.filter(pl.col("without ISIN") > 0)
    first, last = show(months["rebalance_date"].min()), show(months["rebalance_date"].max())
    first_bare, last_bare = (
        show(no_isin["rebalance_date"].min()),
        show(no_isin["rebalance_date"].max()),
    )
    return "\n\n".join(
        [
            f"There are {months.height} monthly lists, from {first} to {last}. "
            f"{full} of them hold exactly 500 different symbols. "
            f"Gaps between lists: {gaps.height}. Lists with missing ISINs: {no_isin.height}"
            + (f" ({first_bare} to {last_bare})." if no_isin.height else "."),
            "First and last lists:",
            to_markdown(pl.concat([months.head(2), months.tail(2)])),
            "Gaps, where some days have no valid list:",
            to_markdown(gaps) if gaps.height else "None.",
        ]
    )


def ex_date_rows(tables: Tables, kinds: list[str]) -> pl.DataFrame:
    """Return price rows on the ex-dates of some kinds of action, with the previous row."""
    resolved = resolve_action_symbols(
        tables.actions.filter(pl.col("type").is_in(kinds)), tables.history
    )
    linked = with_previous_row(tables.adjusted)
    return linked.join(resolved, left_on=["symbol", "date"], right_on=["symbol", "ex_date"]).sort(
        "symbol", "date"
    )


def answer_b(tables: Tables, examples: int) -> str:
    """Are prices raw, and is only adj_close adjusted?"""
    parts = []
    if tables.raw is None:
        parts.append("Raw files were not downloaded, so this was not compared: [X].")
    else:
        differences = value_differences(tables.raw, tables.adjusted, KEYS)
        only_raw = [name for name in tables.raw.columns if name not in tables.adjusted.columns]
        parts += [
            "Every row of the raw file was compared with the adjusted file. "
            f"Total differences: {sum(differences.values()):,}. "
            f"Columns only in the raw file: {', '.join(only_raw) or 'none'}.",
            counts_to_markdown(differences, "column", "rows that differ"),
        ]
        shared = [n for n in tables.raw.columns if n in tables.adjusted.columns and n not in KEYS]
        both = tables.raw.join(tables.adjusted, on=KEYS, suffix="_adjusted_file")
        unequal = both.filter(
            pl.any_horizontal(
                ~pl.col(name).eq_missing(pl.col(f"{name}_adjusted_file")) for name in shared
            )
        )
        if unequal.height:
            parts += ["Rows that differ:", to_markdown(unequal.head(examples))]
    parts += [
        "Rows on split and bonus ex-dates. `close` drops to the new price while `adj_close` "
        "uses the factor, so `close` is raw:",
        to_markdown(
            ex_date_rows(tables, ["split", "bonus"])
            .select(
                "symbol",
                "date",
                "actions",
                "last_close",
                "open",
                "high",
                "low",
                "close",
                "last_factor",
                "adj_factor_cumulative",
                "adj_close",
            )
            .head(examples)
        ),
    ]
    return "\n\n".join(parts)


def answer_c(tables: Tables, examples: int) -> str:
    """Does prev_close show the old or the new price on ex-dates?"""
    rows = ex_date_rows(tables, ["split", "bonus", "demerger", "dividend", "rights"]).with_columns(
        old_price=(pl.col("prev_close") - pl.col("last_close")).abs() < HALF_PAISA
    )
    summary = (
        rows.group_by("actions")
        .agg(
            pl.col("old_price").sum().cast(pl.Int64).alias("shows old price"),
            (~pl.col("old_price")).sum().cast(pl.Int64).alias("shows another price"),
        )
        .sort("actions")
    )
    columns = ["symbol", "date", "actions", "last_close", "prev_close", "open", "close"]
    others = rows.filter(~pl.col("old_price")).select(columns)
    strange = with_previous_row(tables.adjusted).filter(
        (pl.col("prev_close") - pl.col("last_close")).abs() >= HALF_PAISA
    )
    return "\n\n".join(
        [
            to_markdown(summary),
            "Examples on split and bonus ex-dates:",
            to_markdown(
                rows.filter(pl.col("actions").str.contains("split|bonus"))
                .select(columns)
                .head(examples)
            ),
            "Ex-dates where `prev_close` is not the last close:",
            to_markdown(others.head(examples)) if others.height else "None.",
            f"On all days, not only ex-dates, `prev_close` differs from the stock's last close in "
            f"{strange.height} rows:",
            to_markdown(
                strange.select(
                    "symbol",
                    "series",
                    "last_date",
                    "date",
                    "days_since_last",
                    "last_close",
                    "prev_close",
                    "open",
                    "close",
                ).head(2 * examples)
            ),
        ]
    )


def answer_d(tables: Tables, examples: int, step_ratio: float) -> str:
    """Is adj_close always close times the factor, and which actions change the factor?"""
    error = (pl.col("close") * pl.col("adj_factor_cumulative") - pl.col("adj_close")).abs()
    adjusted = tables.adjusted
    wrong = adjusted.filter(error > 1e-6).height
    linked = with_previous_row(adjusted)
    resolved = resolve_action_symbols(tables.actions, tables.history)
    steps = unexplained_price_steps(linked, step_ratio).join(
        resolved, left_on=["symbol", "date"], right_on=["symbol", "ex_date"], how="left"
    )
    years = adjusted["date"].dt.year().unique().to_list()
    status = (
        tables.demergers.group_by("status", "reason", "method")
        .agg(pl.len().cast(pl.Int64).alias("demergers"))
        .sort("demergers", descending=True)
    )
    return "\n\n".join(
        [
            f"Rows where `adj_close` is not `close * adj_factor_cumulative`: {wrong:,} of "
            f"{adjusted.height:,}. Largest error: {adjusted.select(error.max()).item():.9f}. "
            f"Rows with a factor above 1: "
            f"{adjusted.filter(pl.col('adj_factor_cumulative') > 1).height:,}.",
            "Did the factor change on each ex-date that has a price row? `(none)` means the "
            "factor changed with no action found for that day:",
            to_markdown(adjustment_changes(linked, resolved)),
            f"All {tables.demergers.height} demergers in `demerger_factors` "
            f"({show(tables.demergers['ex_date'].min())} to "
            f"{show(tables.demergers['ex_date'].max())}):",
            to_markdown(status),
            "Demergers in the profiled years:",
            to_markdown(
                tables.demergers.filter(pl.col("ex_date").dt.year().is_in(years))
                .select(
                    "symbol",
                    "ex_date",
                    "prev_close",
                    "session_open",
                    "factor",
                    "status",
                    "reason",
                )
                .sort("ex_date")
            ),
            f"Possible missing adjustments: company shares whose open is {step_ratio}x above or "
            f"below the last close even after adjustment ({steps.height} rows):",
            to_markdown(
                steps.select(
                    "symbol",
                    "last_date",
                    "date",
                    "actions",
                    "last_close",
                    "prev_close",
                    "open",
                    "last_factor",
                    "adj_factor_cumulative",
                )
            )
            if steps.height
            else "None.",
        ]
    )


def answer_e(tables: Tables, examples: int) -> str:
    """Do rows continue when a stock moves from EQ to BE?"""
    linked = with_previous_row(tables.adjusted)
    moves = linked.filter(pl.col("series") != pl.col("last_series"))
    to_be = moves.filter((pl.col("last_series") == "EQ") & (pl.col("series") == "BE"))
    with_delivery = to_be.join(tables.delivery, on=KEYS, how="semi").height
    return "\n\n".join(
        [
            f"There were {to_be.height:,} moves from EQ to BE, in "
            f"{to_be['symbol'].n_unique():,} symbols. Trading days between the last EQ row and "
            "the first BE row (1 means no gap):",
            to_markdown(
                to_be.group_by("days_since_last")
                .agg(pl.len().cast(pl.Int64).alias("moves"))
                .sort("days_since_last")
            ),
            f"First BE rows that have delivery data: {with_delivery}. All series moves:",
            to_markdown(
                moves.group_by("last_series", "series")
                .agg(pl.len().cast(pl.Int64).alias("moves"))
                .sort("moves", descending=True)
            ),
            "Examples:",
            to_markdown(
                to_be.select(
                    "symbol", "last_date", "last_series", "last_close", "date", "series", "close"
                ).head(examples)
            ),
        ]
    )


def renames(history: pl.DataFrame) -> pl.DataFrame:
    """List every time an ISIN continued under a new symbol."""
    return (
        history.sort("isin", "valid_from")
        .with_columns(
            pl.col("symbol").shift(1).over("isin").alias("old_symbol"),
            pl.col("valid_to").shift(1).over("isin").alias("old_until"),
        )
        .filter(pl.col("old_symbol") != pl.col("symbol"))
        .select("isin", "old_symbol", "old_until", new_symbol="symbol", new_from="valid_from")
        .sort("new_from", "isin")
    )


def answer_f(tables: Tables, examples: int) -> str:
    """Does symbol history link a renamed stock by ISIN?"""
    changed = renames(tables.history)
    years = tables.adjusted["date"].dt.year().unique().to_list()
    recent = changed.filter(pl.col("new_from").dt.year().is_in(years))
    many = (
        tables.history.group_by("symbol")
        .agg(pl.col("isin").n_unique().alias("isins"))
        .filter(pl.col("isins") > 1)
    )
    later_name = (
        tables.actions.join(tables.history.rename({"symbol": "traded_as"}), on="isin")
        .filter(
            pl.col("ex_date").is_between("valid_from", "valid_to")
            & (pl.col("symbol") != pl.col("traded_as"))
        )
        .select("traded_as", "isin", "ex_date", "type", symbol_in_actions="symbol")
    )
    return "\n\n".join(
        [
            f"{changed['isin'].n_unique():,} ISINs traded under more than one symbol. "
            f"{recent.height} renames happened in the profiled years. Company examples:",
            to_markdown(recent.filter(pl.col("isin").str.starts_with("INE")).head(examples)),
            f"The link is not complete: {many.height:,} symbols had more than one ISIN over time "
            "(a split usually creates a new ISIN), so symbol and ISIN are both needed.",
            f"The actions file does not always use the symbol of that day: {later_name.height} "
            "actions are filed under a different name. Examples:",
            to_markdown(later_name.sort("ex_date").head(examples)),
        ]
    )


def answer_g(tables: Tables) -> str:
    """How many corporate actions of each type exist?"""
    counts = dict(tables.actions["type"].value_counts(sort=True).iter_rows())
    for kind in ("demerger", "rights", "buyback", "merger", "other"):
        counts.setdefault(kind, 0)
    other = tables.actions.filter(pl.col("type") == "other")
    hidden = tables.actions.filter(
        pl.col("raw_subject").str.contains("(?i)scheme|amalgam|merger|consolidat|reduction")
        & (pl.col("type") != "demerger")
    )
    derived = tables.actions.filter(pl.col("raw_subject").str.starts_with("Derived from"))
    derived_funds = derived.filter(pl.col("isin").str.starts_with("INF")).height
    columns = ["symbol", "ex_date", "type", "raw_subject"]
    return "\n\n".join(
        [
            counts_to_markdown(counts, "type"),
            "Rows of type `other`:",
            to_markdown(other.select(columns)) if other.height else "None.",
            f"Rows not marked as a demerger whose text mentions a scheme, amalgamation, merger, "
            f"consolidation or reduction: {hidden.height}.",
            to_markdown(hidden.select(columns)) if hidden.height else "None.",
            f"Actions the publisher worked out from a price step, not from an exchange notice: "
            f"{derived.height}. Of these, {derived_funds} are funds or ETFs.",
        ]
    )
