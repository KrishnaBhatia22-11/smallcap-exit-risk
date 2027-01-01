"""The list of features, as the plan in docs/feature_plan_phase5.md fixes it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    """One fact about a jump that was known at the close of the jump day, which is day t."""

    name: str
    meaning: str
    days: str
    crash: bool = False
    trapped: bool = False


FEATURES = (
    Feature("own_return", "how much the stock rose", "t-30, t", crash=True, trapped=True),
    Feature("market_return", "how much the middle small stock rose", "t-30, t", crash=True),
    Feature(
        "largest_day_share", "share of the rise that came on its best day", "t-30 to t", crash=True
    ),
    Feature("days_since_high", "days since the highest close of the rise", "t-29 to t"),
    Feature("fall_from_high", "how far below that close it is now", "t-29 to t", crash=True),
    Feature(
        "swing_before", "how uneven its daily moves were before the rise", "t-90 to t-30", True
    ),
    Feature("swing_during", "how uneven its daily moves were during the rise", "t-30 to t", True),
    Feature("turnover_multiple", "trading in the rise against normal", "t-89 to t", crash=True),
    Feature(
        "turnover_vs_market",
        "normal trading against the middle small stock",
        "t-89 to t-30, and t",
        crash=True,
        trapped=True,
    ),
    Feature("no_trade_days", "days without a trade", "t-89 to t"),
    Feature("upper_locked_days", "days on which only buyers were left", "t-29 to t", True, True),
    Feature("lower_locked_days", "days on which only sellers were left", "t-29 to t", False, True),
    Feature("cheap_locked_days", "doubtful locked days, under Rs 10", "t-29 to t"),
    Feature("raw_price", "price of one share in rupees", "t", crash=True),
    Feature("listed_days", "days since its first trade, at most 250", "first trade, t"),
    Feature(
        "price_vs_past_high",
        "price now against its high before the rise",
        "t-249 to t-30, and t",
        crash=True,
    ),
    Feature("earlier_jumps", "its own jumps in the last 250 days", "t-250 to t-1"),
    Feature(
        "market_jump_share", "how many other small stocks jumped lately", "t-29 to t", crash=True
    ),
    Feature("old_rise", "the rise began long before it was seen", "all days to t"),
    Feature("trade_to_trade", "the exchange allows no same-day selling", "t", trapped=True),
)
NAMES = tuple(feature.name for feature in FEATURES)
CRASH_SET = tuple(feature.name for feature in FEATURES if feature.crash)
TRAPPED_SET = tuple(feature.name for feature in FEATURES if feature.trapped)
# These say which jump a row is. They may never be an input.
KEYS = ("stock_id", "date", "day", "period")
