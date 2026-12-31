"""Load config/definitions.yaml and refuse anything that breaks the approved design."""

from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

DEFINITIONS_PATH = Path("config/definitions.yaml")

Fraction = Annotated[float, Field(gt=0, lt=1)]
Positive = Annotated[float, Field(gt=0)]
Days = Annotated[int, Field(ge=1)]
EventKind = Literal[
    "adjusted_demerger",
    "unadjusted_demerger",
    "unclear_demerger",
    "rights",
    "merger",
    "buyback",
    "price_break",
]


class Section(BaseModel):
    """Base for every section: exact types, no unknown keys, no later changes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class SecurityRules(Section):
    """How to read the kind of security from an ISIN."""

    prefix_start: int
    prefix_length: Days
    issuer_length: Days
    kind_start: Days
    kind_length: Days
    company_prefix: str
    company_kind: str
    rights_entitlement_kind: str
    fund_prefix: str
    dvr_prefix: str
    dvr_isins: list[str]


class IdentityRules(Section):
    """When a new ISIN under the same symbol is still the same stock."""

    max_gap_calendar_days: Days


class SmallStockRules(Section):
    """What makes a stock small on one day."""

    min_history_days: Days
    lookback_days: Days
    min_traded_days: Days
    min_raw_close: Positive

    @model_validator(mode="after")
    def check(self) -> Self:
        """A stock cannot trade on more days than there are."""
        if self.min_traded_days > self.lookback_days:
            raise ValueError("min_traded_days is larger than lookback_days")
        return self


class MarketReturnRules(Section):
    """How many stocks the market return needs. Its days are those of the jump rule."""

    min_stocks: Days


class JumpRules(Section):
    """What a jump is: the own return and the excess return must both reach their line."""

    return_days: Days
    eligibility_lag_days: Days
    own_threshold: Positive
    excess_threshold: Positive
    wait_days: Days


class PriceLimitRules(Section):
    """How to recognise a price limit."""

    levels: list[Fraction]
    tolerance_rupees: Positive
    tolerance_fraction: Fraction
    low_confidence_below_rupees: Positive
    unknown_on_ex_date_of: list[str]
    unknown_dividend_fraction: Fraction


class EntryRules(Section):
    """How long a buyer may wait."""

    max_wait_days: Days


class OutcomeRules(Section):
    """The outcome window and what can happen in it."""

    window_days: Days
    crash_fall: Fraction
    decision_fall: Fraction
    trapped_run_days: Days
    stop_confirm_days: Days
    mass_stop_companies: Days


class WeeklyRules(Section):
    """What weekly trading is."""

    max_traded_days_per_week: Days
    weeks_in_a_row: Days
    min_market_days_in_week: Days
    min_weeks_with_a_trade: Days


class DoubtfulDaysRules(Section):
    """Which list of doubtful days belongs to these rules. The checksum fixes its content."""

    file: str
    rows: Days
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class PriceBreakRules(Section):
    """What a price break is."""

    ratio: Annotated[float, Field(gt=1)]
    leftover_ratio: Annotated[float, Field(gt=1)]
    doubtful_days: DoubtfulDaysRules


class CorporateActionRules(Section):
    """Which actions keep a jump out of the main rates."""

    exclude: list[EventKind]
    flag_only: list[EventKind]


class ActivityRules(Section):
    """What heavy activity is. The rise days follow directly after the baseline days."""

    baseline_days: Days
    rise_days: Days
    turnover_multiple: Annotated[float, Field(gt=1)]
    upper_locked_days: Days
    report_multiples: list[Annotated[float, Field(gt=1)]]

    @model_validator(mode="after")
    def check(self) -> Self:
        """The main multiple must be one of those reported."""
        if self.turnover_multiple not in self.report_multiples:
            raise ValueError("report_multiples must contain turnover_multiple")
        return self


class ComparisonRules(Section):
    """Which stocks may be compared with a jump, and how many."""

    no_jump_days: Days
    max_factor: Annotated[float, Field(gt=1)]
    max_matches: Days


class Period(Section):
    """One time period. No end date means the end of the dataset."""

    name: str
    start: date
    end: date | None


class PeriodRules(Section):
    """The time periods and how many days to drop at the end of each."""

    drop_last_days: Days
    trapped_main_from: date
    trapped_main_min_raw_close: Positive
    list: list[Period]

    @model_validator(mode="after")
    def check(self) -> Self:
        """Periods must be in order, must not overlap, and only the last may be open."""
        for earlier, later in pairwise(self.list):
            if earlier.end is None or earlier.end >= later.start:
                raise ValueError(f"periods {earlier.name} and {later.name} overlap")
        return self


class SensitivityRules(Section):
    """The values tried in the sensitivity runs, one change at a time."""

    excess_threshold: list[Positive]
    crash_fall: list[Fraction]
    window_days: list[Days]


class NumericRules(Section):
    """Protection against computer rounding."""

    comparison_tolerance: Positive


class Definitions(Section):
    """Every rule number of the study."""

    version: str
    security: SecurityRules
    identity: IdentityRules
    small_stock: SmallStockRules
    market_return: MarketReturnRules
    jump: JumpRules
    price_limit: PriceLimitRules
    entry: EntryRules
    outcome: OutcomeRules
    weekly_trading: WeeklyRules
    price_break: PriceBreakRules
    corporate_actions: CorporateActionRules
    activity: ActivityRules
    comparison: ComparisonRules
    periods: PeriodRules
    sensitivity: SensitivityRules
    numeric: NumericRules

    @model_validator(mode="after")
    def check(self) -> Self:
        """Check rules that involve more than one section."""
        for name, base in (
            ("excess_threshold", self.jump.excess_threshold),
            ("crash_fall", self.outcome.crash_fall),
            ("window_days", self.outcome.window_days),
        ):
            if base not in getattr(self.sensitivity, name):
                raise ValueError(f"sensitivity {name} must contain the base value {base}")
        needed = self.entry.max_wait_days + max(self.sensitivity.window_days)
        if self.periods.drop_last_days < needed:
            raise ValueError(f"drop_last_days must be at least {needed}")
        if self.jump.eligibility_lag_days != self.jump.return_days:
            raise ValueError("eligibility_lag_days must be the first day of the jump's return")
        if self.activity.rise_days != self.jump.return_days:
            raise ValueError("activity rise_days must be the days of the jump's return")
        if self.activity.baseline_days > self.small_stock.min_history_days:
            raise ValueError("activity baseline_days is longer than a small stock's history")
        return self


def load_definitions(path: Path = DEFINITIONS_PATH) -> Definitions:
    """Read and check the definitions file."""
    return Definitions.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
