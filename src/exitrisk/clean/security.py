"""Read the kind of security from its ISIN."""

import polars as pl

from exitrisk.config import SecurityRules


def issuer_code(rules: SecurityRules, column: str = "isin") -> pl.Expr:
    """The part of an ISIN that names the company."""
    return pl.col(column).str.slice(0, rules.issuer_length)


def security_type(rules: SecurityRules) -> pl.Expr:
    """Name the kind of security. Anything not recognised is 'other', never a company."""
    prefix = pl.col("isin").str.slice(rules.prefix_start, rules.prefix_length)
    kind = pl.col("isin").str.slice(rules.kind_start, rules.kind_length)
    is_share_family = prefix == rules.company_prefix
    return (
        pl.when(pl.col("isin").is_in(rules.dvr_isins))
        .then(pl.lit("dvr"))
        .when(is_share_family & (kind == rules.company_kind))
        .then(pl.lit("company"))
        .when(is_share_family & (kind == rules.rights_entitlement_kind))
        .then(pl.lit("rights_entitlement"))
        .when(prefix == rules.fund_prefix)
        .then(pl.lit("fund"))
        .when(prefix == rules.dvr_prefix)
        .then(pl.lit("dvr"))
        .otherwise(pl.lit("other"))
        .alias("security_type")
    )
