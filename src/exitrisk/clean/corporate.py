"""Match corporate actions to stocks and check whether the prices were adjusted for them."""

import polars as pl

from exitrisk.ingest.download import PanelSettings

NEVER_ADJUSTED = ("rights", "buyback", "merger", "agm", "other")


def match_actions(actions: pl.DataFrame, segments: pl.DataFrame) -> pl.DataFrame:
    """Add stock_id and matched_by to each action.

    The ISIN is tried first, then the symbol. Both must belong to a stock that existed on the
    ex-date. If they point to two different stocks, the symbol is used and the match is marked as a
    conflict. An ISIN match outside the stock's history is used last and marked as such.
    """
    numbered = actions.with_row_index("order")
    by_isin = segments.group_by("isin").agg(pl.col("stock_id").first())
    history = segments.group_by("stock_id").agg(pl.col("first").min(), pl.col("last").max())
    from_isin = (
        numbered.join(by_isin, on="isin")
        .join(history, on="stock_id")
        .select(
            "order",
            isin_stock="stock_id",
            isin_inside=pl.col("ex_date").is_between("first", "last"),
        )
    )
    from_symbol = (
        numbered.select("order", "symbol", "ex_date")
        .join(segments.select("symbol", "first", "last", "stock_id"), on="symbol")
        .filter(pl.col("ex_date").is_between("first", "last"))
        .group_by("order")
        .agg(pl.col("stock_id").min().alias("symbol_stock"))
    )
    inside = pl.col("isin_inside").fill_null(False)
    has_symbol, has_isin = (
        pl.col("symbol_stock").is_not_null(),
        pl.col("isin_stock").is_not_null(),
    )
    conflict = inside & (pl.col("symbol_stock") != pl.col("isin_stock")).fill_null(False)
    return (
        numbered.join(from_isin, on="order", how="left")
        .join(from_symbol, on="order", how="left")
        .sort("order")
        .with_columns(
            stock_id=pl.when(inside & ~conflict)
            .then("isin_stock")
            .when(has_symbol)
            .then("symbol_stock")
            .otherwise("isin_stock"),
            matched_by=pl.when(conflict)
            .then(pl.lit("conflict"))
            .when(inside)
            .then(pl.lit("isin"))
            .when(has_symbol)
            .then(pl.lit("symbol"))
            .when(has_isin)
            .then(pl.lit("isin_outside_history"))
            .otherwise(pl.lit("unmatched")),
        )
        .drop("order", "isin_stock", "isin_inside", "symbol_stock")
    )


def add_demerger_decisions(actions: pl.DataFrame, factors: pl.DataFrame) -> pl.DataFrame:
    """Add the publisher's demerger factor, and demergers that the actions file does not have."""
    decisions = (
        factors.filter(pl.col("stock_id").is_not_null())
        .select(
            "stock_id",
            "ex_date",
            "symbol",
            "isin",
            "matched_by",
            demerger_factor="factor",
            demerger_status="status",
            type=pl.lit("demerger"),
        )
        .unique(["stock_id", "ex_date"], keep="first", maintain_order=True)
    )
    keys = ["stock_id", "ex_date", "type"]
    known = actions.join(
        decisions.select(*keys, "demerger_factor", "demerger_status"),
        on=keys,
        how="left",
        maintain_order="left",
    ).with_columns(source=pl.lit("actions"))
    extra = decisions.join(actions, on=keys, how="anti", maintain_order="left").with_columns(
        source=pl.lit("demerger_factors")
    )
    return pl.concat([known, extra], how="diagonal")


def expected_change() -> pl.Expr:
    """The adjustment an action should cause: 0.1 means old prices are multiplied by 0.1.

    Some companies file a bonus and a split as one split row. Then both ratios count.
    """
    kind = pl.col("type")
    bonus = pl.col("ratio_den") / (pl.col("ratio_num") + pl.col("ratio_den"))
    return (
        pl.when(kind == "split")
        .then(pl.col("face_value_to") / pl.col("face_value_from") * bonus.fill_null(1.0))
        .when(kind == "bonus")
        .then(bonus)
        .when(kind == "dividend")
        .then(1 - pl.col("cash_amount") / pl.col("last_raw_close"))
        .when(kind == "demerger")
        .then(
            pl.when(pl.col("demerger_status") == "skipped").then(1.0).otherwise("demerger_factor")
        )
        .otherwise(1.0)
    )


def action_status(
    actions: pl.DataFrame, changes: pl.DataFrame, settings: PanelSettings
) -> pl.DataFrame:
    """Mark each action adjusted, not_adjusted or unclear.

    The factor change really found in the prices is compared with the change expected from all
    actions of that stock on that day. Anything that cannot be checked is unclear.
    """
    keys = ["stock_id", "effective_date"]
    change, expected = pl.col("factor_change"), pl.col("expected_together")
    moved = (change - 1).abs() > settings.same_factor
    should_move = (expected - 1).abs() > settings.same_factor
    fits = (change / expected - 1).abs() <= settings.factor_tolerance
    return (
        actions.join(changes, on=keys, how="left", maintain_order="left")
        .with_columns(expected_change=expected_change())
        .with_columns(
            expected_together=pl.when(pl.col("expected_change").is_null().any().over(keys))
            .then(None)
            .otherwise(pl.col("expected_change").product().over(keys))
        )
        .with_columns(
            status=pl.when(
                pl.col("type").is_in(NEVER_ADJUSTED) | (pl.col("demerger_status") == "skipped")
            )
            .then(pl.lit("not_adjusted"))
            .when(change.is_null() | expected.is_null())
            .then(pl.lit("unclear"))
            .when(should_move & ~moved)
            .then(pl.lit("not_adjusted"))
            .when(fits)
            .then(pl.lit("adjusted"))
            .otherwise(pl.lit("unclear"))
        )
    )
