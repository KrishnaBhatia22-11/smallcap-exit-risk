"""Each feature by hand on tiny made-up stocks. The formulas are in docs/feature_plan_phase5.md."""

import math
from collections.abc import Sequence
from datetime import date
from statistics import median, stdev
from typing import Any

import polars as pl
import pytest

from exitrisk.evaluate.waited import waited_jumps
from exitrisk.features.build import (
    IncompleteHistoryError,
    LaterRowsError,
    NotAJumpError,
    feature_rows,
    features_for_jump,
    past_days_used,
    price_break_days,
)
from exitrisk.features.catalog import CRASH_SET, FEATURES, NAMES, TRAPPED_SET
from exitrisk.ingest.download import CONFIG_PATH, load_data_config
from exitrisk.jumps.build import measure
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.seal import SealedError
from tests.helpers import RULES, weekdays
from tests.study_files import made_up_panel

SETTINGS = load_data_config(CONFIG_PATH).features
LENGTH = 340
T = 320  # The day we ask about, unless a test says otherwise.
DAYS = weekdays(LENGTH, date(2019, 1, 1))
NO_BREAKS = pl.DataFrame(schema={"stock_id": pl.String, "day": pl.Int64})
NO_JUMPS = pl.DataFrame(schema={"stock_id": pl.String, "day": pl.Int64})
LOUD = 1000.0
SCHEMA = made_up_panel(wild=1).schema


def hand(
    closes: Sequence[float | None],
    name: str = "HAND",
    first: int = 0,
    turnover: Sequence[float] | None = None,
    series: str = "EQ",
    locked: Sequence[int] = (),
    factor: float = 1.0,
    limit_known: bool = True,
) -> pl.DataFrame:
    """Panel rows of one stock. None is a day without a trade. `locked` days have one price."""
    rows: list[dict[str, Any]] = []
    last, last_date = None, None
    for place, close in enumerate(closes):
        day = first + place
        now = last if close is None else close
        assert now is not None
        rows.append(
            {
                "stock_id": name,
                "date": DAYS[day],
                "day": day,
                "traded": close is not None,
                "symbol": name,
                "series": None if close is None else series,
                "is_company": True,
                "high": close,
                "low": None if close is None else close * (1 if day in locked else 0.97),
                "close": close,
                "prev_close": None if close is None else (last or close),
                "volume": 0 if close is None else 10,
                "turnover": None
                if close is None
                else (LOUD if turnover is None else turnover[place]),
                "adj_factor_cumulative": None if close is None else factor,
                "adj_close": now * factor,
                "last_raw_close": now,
                "in_top_list": False,
                "last_traded_date": None if close is None else last_date,
                "price_break": False,
                "limit_known": limit_known,
            }
        )
        if close is not None:
            last, last_date = close, DAYS[day]
    return pl.DataFrame(rows, schema=SCHEMA)


def quiet_market(level: float = LOUD) -> list[pl.DataFrame]:
    """Forty flat small stocks."""
    return [hand([50.0] * LENGTH, f"Q{n:02}", turnover=[level] * LENGTH) for n in range(40)]


def rise(length: int = LENGTH, end: int = T, top: float = 160.0) -> list[float]:
    """Flat at 100, then an even climb over the 30 days that end on `end`, then flat."""
    step = (top / 100) ** (1 / 30)
    closes = [100.0] * length
    for day in range(length):
        closes[day] = 100.0 * step ** min(max(day - (end - 30), 0), 30)
    return closes


def ask(
    stock: pl.DataFrame,
    day: int = T,
    breaks: Sequence[int] = (),
    found: Sequence[tuple[str, int]] = (),
    market: list[pl.DataFrame] | None = None,
) -> dict[str, Any]:
    """All features of the stock HAND on one day."""
    panel = pl.concat([*(quiet_market() if market is None else market), stock])
    table = measure(panel.sort("stock_id", "date"), RULES)
    wanted = pl.DataFrame({"stock_id": ["HAND"], "day": [day]})
    jumps = pl.DataFrame([*found, ("HAND", day)], schema=NO_JUMPS.schema, orient="row").unique()
    at = pl.DataFrame([("HAND", d) for d in breaks], schema=NO_BREAKS.schema, orient="row")
    return feature_rows(table, jumps, wanted, at, RULES, SETTINGS).row(0, named=True)


def test_the_list_is_short_and_both_sets_are_inside_it() -> None:
    assert len(NAMES) == len(set(NAMES)) == 20
    assert len(CRASH_SET) == 12
    assert len(TRAPPED_SET) == 5
    assert {*CRASH_SET, *TRAPPED_SET} <= set(NAMES)


def test_the_list_is_the_one_in_the_plan() -> None:
    lines = [
        [cell.strip() for cell in line.strip("| \n").split("|")]
        for line in open("docs/feature_plan_phase5.md", encoding="utf-8")  # noqa: PTH123, SIM115
        if line.startswith("| ") and line[2].isdigit()
    ]
    planned = [(row[1].strip("`"), "yes" in row[4:5], "yes" in row[5:6]) for row in lines]
    assert planned == [(f.name, f.crash, f.trapped) for f in FEATURES]


def test_no_feature_is_a_date_a_name_or_a_sector() -> None:
    for word in ("year", "date", "symbol", "name", "sector", "isin", "period", "stock_id"):
        assert not [name for name in NAMES if word in name]


def test_size_of_the_rise_and_of_the_market() -> None:
    row = ask(hand(rise()))
    assert row["own_return"] == pytest.approx(0.6)
    assert row["market_return"] == pytest.approx(0.0)


def test_an_even_climb_has_thirty_equal_shares() -> None:
    row = ask(hand(rise()))
    assert row["largest_day_share"] == pytest.approx(1 / 30)
    assert (row["days_since_high"], row["fall_from_high"]) == (0, 0.0)


@pytest.mark.parametrize(
    ("leap", "share"),
    [(T, 1.0), (T - 29, 1.0), (T - 30, None)],
)
def test_the_best_day_lies_in_t_minus_29_to_t(leap: int, share: float | None) -> None:
    closes = [100.0 if day < leap else 200.0 for day in range(LENGTH)]
    got = ask(hand(closes))["largest_day_share"]
    assert got is None if share is None else got == pytest.approx(share)


def test_falls_on_other_days_can_lift_the_share_above_one() -> None:
    closes = [100.0] * (T - 10) + [200.0] * 5 + [160.0] * (LENGTH - T + 5)
    assert ask(hand(closes))["largest_day_share"] == pytest.approx(math.log(2) / math.log(1.6))


def test_the_last_day_at_the_highest_close_counts_and_only_if_it_traded() -> None:
    closes: list[float | None] = [*rise()]
    closes[T - 8] = closes[T - 5] = 300.0
    closes[T - 4] = None
    row = ask(hand(closes))
    assert row["days_since_high"] == 5
    assert row["fall_from_high"] == pytest.approx(160 / 300 - 1)


def test_a_high_before_the_rise_is_not_the_high_of_the_rise() -> None:
    closes = rise()
    closes[T - 30] = 1000.0
    assert ask(hand(closes))["days_since_high"] == 0


def moves_of(closes: Sequence[float], first: int, last: int) -> list[float]:
    return [closes[day] / closes[day - 1] - 1 for day in range(first, last + 1)]


def wavy() -> list[float]:
    closes = [100 + 7 * math.sin(day * 1.7) + day % 5 for day in range(LENGTH)]
    return [close * up / 100 for close, up in zip(closes, rise(), strict=True)]


def test_swings_use_their_own_days_and_divide_by_n_minus_1() -> None:
    closes = wavy()
    row = ask(hand(closes))
    assert row["swing_before"] == pytest.approx(stdev(moves_of(closes, T - 89, T - 30)))
    assert row["swing_during"] == pytest.approx(stdev(moves_of(closes, T - 29, T)))


def test_the_move_of_a_price_break_is_left_out_of_the_swing() -> None:
    closes = wavy()
    calm = ask(hand(closes))["swing_before"]
    broken = [close * (1 if day < T - 50 else 10) for day, close in enumerate(closes)]
    row = ask(hand(broken), breaks=[T - 50])
    kept = [m for d, m in enumerate(moves_of(broken, T - 89, T - 30), T - 89) if d != T - 50]
    assert row["swing_before"] == pytest.approx(stdev(kept))
    assert row["swing_before"] < 2 * calm


def test_turnover_against_normal_and_against_the_market() -> None:
    before, during = T - 60, T - 10
    turnover = [200.0] * LENGTH
    turnover[T - 29 : T + 1] = [900.0] * 30
    turnover[before] = turnover[during] = 1e9  # One wild day does not move a median.
    market = quiet_market(level=400.0)
    row = ask(hand(rise(), turnover=turnover), market=market)
    assert row["turnover_multiple"] == pytest.approx(4.5)
    assert row["turnover_vs_market"] == pytest.approx(0.5)


def test_the_market_side_of_turnover_counts_only_stocks_that_still_trade() -> None:
    # A silent stock has a row only if it trades again later. Nobody knows that on day t.
    gone: list[float | None] = [50.0] * (T - 3) + [None] * 6 + [50.0] * (LENGTH - T - 3)
    rich = [hand(gone, f"R{n:02}", turnover=[90 * LOUD] * LENGTH) for n in range(60)]
    assert ask(hand(rise()), market=quiet_market() + rich)["turnover_vs_market"] == 1.0


def test_days_without_a_trade_are_counted_over_90_days() -> None:
    closes: list[float | None] = [*rise()]
    for day in (T - 90, T - 89, T - 30, T - 29, T - 1):
        closes[day] = None
    assert ask(hand(closes))["no_trade_days"] == 4


def steps(moves: dict[int, float], start: float = 100.0) -> list[float]:
    """A flat line with a few moves, so that single days can sit at a price limit."""
    closes, now = [], start
    for day in range(LENGTH):
        now = round(now * (1 + moves.get(day, 0.0)), 2)
        closes.append(now)
    return closes


def test_locked_days_are_split_into_up_down_and_cheap() -> None:
    moves = {T - 30: 0.05, T - 29: 0.05, T - 20: 0.05, T - 15: -0.05, T: 0.05}
    row = ask(hand(steps(moves), locked=list(moves)))
    assert (row["upper_locked_days"], row["lower_locked_days"], row["cheap_locked_days"]) == (
        3,
        1,
        0,
    )
    row = ask(hand(steps(moves, start=8.0), locked=list(moves)))
    assert (row["upper_locked_days"], row["lower_locked_days"], row["cheap_locked_days"]) == (
        0,
        0,
        4,
    )


def test_the_price_is_the_raw_one_of_the_day() -> None:
    assert ask(hand(rise(), factor=0.1))["raw_price"] == pytest.approx(160.0)


@pytest.mark.parametrize(
    ("first", "days"),
    [(0, 250), (T - 249, 250), (T - 248, 249), (T - 100, 101)],
)
def test_days_since_the_first_trade_stop_at_250(first: int, days: int) -> None:
    assert ask(hand(rise()[first:], first=first))["listed_days"] == days


@pytest.mark.parametrize(("first", "days"), [(0, 250), (59, 250), (60, 141)])
def test_a_start_in_the_first_60_days_of_the_data_counts_as_old(first: int, days: int) -> None:
    assert ask(hand(rise(end=200)[first:], first=first), day=200)["listed_days"] == days


@pytest.mark.parametrize(
    ("day", "counts"), [(T - 249, True), (T - 250, False), (T - 30, True), (T - 29, False)]
)
def test_the_past_high_lies_between_t_minus_249_and_t_minus_30(day: int, counts: bool) -> None:
    closes = rise()
    closes[day] = 400.0
    past = 400.0 if counts else 100.0
    assert ask(hand(closes))["price_vs_past_high"] == pytest.approx(160 / past - 1)


def test_the_past_high_starts_again_at_a_price_break() -> None:
    closes = [close * (10 if day < T - 100 else 1) for day, close in enumerate(rise())]
    assert ask(hand(closes))["price_vs_past_high"] == pytest.approx(0.16 - 1)
    assert ask(hand(closes), breaks=[T - 100])["price_vs_past_high"] == pytest.approx(0.6)


@pytest.mark.parametrize(("broken", "known"), [(T - 89, True), (T - 88, False)])
def test_the_past_high_needs_60_days(broken: int, known: bool) -> None:
    value = ask(hand(rise()), breaks=[broken])["price_vs_past_high"]
    assert (value is not None) is known


@pytest.mark.parametrize(
    ("broken", "missing"), [(T - 30, False), (T - 29, True), (T, True), (T + 1, False)]
)
def test_a_price_break_inside_the_rise_makes_its_shape_unknown(broken: int, missing: bool) -> None:
    row = ask(hand(rise()), breaks=[broken])
    for name in ("largest_day_share", "days_since_high", "fall_from_high", "price_vs_past_high"):
        if name == "price_vs_past_high" and broken == T - 30:
            continue
        assert (row[name] is None) is missing, name


def test_earlier_jumps_of_the_same_stock_within_250_days() -> None:
    found = [("HAND", T - 250), ("HAND", T - 251), ("HAND", T - 61), ("Q01", T - 5)]
    assert ask(hand(rise()), found=found)["earlier_jumps"] == 2


def test_jumps_of_other_stocks_in_30_days_against_the_number_of_small_stocks() -> None:
    found = [("Q01", T), ("Q02", T - 29), ("Q03", T - 30), ("Q04", T + 1), ("HAND", T - 61)]
    assert ask(hand(rise()), found=found)["market_jump_share"] == pytest.approx(2 / 41)


@pytest.mark.parametrize(("day", "known"), [(117, False), (118, True)])
def test_the_jump_list_must_cover_30_days(day: int, known: bool) -> None:
    value = ask(hand(rise(end=day)), day=day)["market_jump_share"]
    assert (value is not None) is known


@pytest.mark.parametrize(("series", "mark"), [("EQ", 0), ("BE", 1), ("BZ", 1)])
def test_trade_to_trade_series(series: str, mark: int) -> None:
    assert ask(hand(rise(), series=series))["trade_to_trade"] == mark


def test_an_old_rise_is_a_late_or_a_waited_jump() -> None:
    table = measure(made_up_panel(seed=7, wild=30), RULES)
    found = jumps_in(table, RULES, RULES.jump.excess_threshold)
    rows = feature_rows(table, found, found, NO_BREAKS, RULES, SETTINGS)
    late = found.select("stock_id", "day").join(
        table.select("stock_id", "day", "late"), on=["stock_id", "day"], maintain_order="left"
    )
    waited = waited_jumps(table, found, RULES)
    both = [int(a or b) for a, b in zip(late["late"].to_list(), waited, strict=True)]
    assert rows["old_rise"].to_list() == both
    assert 0 < sum(both) < len(both)


def test_rows_keep_the_order_and_the_number_of_the_wanted_jumps() -> None:
    table = measure(made_up_panel(seed=7, wild=30), RULES)
    found = jumps_in(table, RULES, RULES.jump.excess_threshold).sort("day", "stock_id")
    rows = feature_rows(table, found, found, NO_BREAKS, RULES, SETTINGS)
    assert rows.select("stock_id", "day").equals(found.select("stock_id", "day"))
    assert rows.columns == ["stock_id", "date", "day", *NAMES]


def test_a_doubtful_day_is_no_price_break_for_a_feature() -> None:
    # The list of doubtful days was made in 2026. Nobody had it on the jump day.
    events = pl.DataFrame(
        {"stock_id": ["A", "A", "B"], "day": [5, 9, 5], "kind": ["price_break"] * 2 + ["rights"]}
    )
    doubtful = pl.DataFrame(
        {"stock_id": ["A", "A"], "day": [5, 9], "already_a_break": [True, False]}
    )
    assert price_break_days(events, doubtful).rows() == [("A", 5)]


# --- one new jump ---


@pytest.fixture(scope="module")
def market() -> pl.DataFrame:
    return made_up_panel(seed=7, wild=30)


EVENTS = pl.DataFrame(schema={"stock_id": pl.String, "day": pl.Int64, "kind": pl.String})
DOUBTFUL = pl.DataFrame(
    schema={"stock_id": pl.String, "day": pl.Int64, "already_a_break": pl.Boolean}
)


def test_one_new_jump_gets_the_same_features_as_the_whole_list(market: pl.DataFrame) -> None:
    opened = market.filter(pl.col("date") < date(2022, 1, 1))
    table = measure(opened, RULES)
    found = jumps_in(table, RULES, RULES.jump.excess_threshold).sort("day", "stock_id")
    every = feature_rows(table, found, found, NO_BREAKS, RULES, SETTINGS)
    for place in range(0, found.height, 9):
        stock, day = found["stock_id"][place], found["day"][place]
        past = opened.filter(pl.col("day") <= day)
        one = features_for_jump(
            past, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day
        )
        for name in NAMES:
            assert one[name] == pytest.approx(every[name][place], abs=1e-12), name


def test_one_new_jump_refuses_later_rows_and_days_without_a_jump(market: pl.DataFrame) -> None:
    table = measure(market.filter(pl.col("date") < date(2022, 1, 1)), RULES)
    first = jumps_in(table, RULES, RULES.jump.excess_threshold).row(0, named=True)
    stock, day = first["stock_id"], first["day"]
    with pytest.raises(LaterRowsError):
        features_for_jump(market, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day)
    past = market.filter(pl.col("day") <= day)
    with pytest.raises(NotAJumpError):
        features_for_jump(past, EVENTS, DOUBTFUL, "QUIET01", day, RULES, SETTINGS, events_until=day)
    short = market.filter(pl.col("day") < day)
    with pytest.raises(NotAJumpError):
        features_for_jump(short, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day)


def test_one_new_jump_refuses_an_incomplete_history(market: pl.DataFrame) -> None:
    # Each of these gave a wrong feature without any error before the review.
    opened = market.filter(pl.col("date") < date(2022, 1, 1))
    found = jumps_in(measure(opened, RULES), RULES, RULES.jump.excess_threshold)
    stock, day = found.sort("day").select("stock_id", "day").row(-1)
    past = opened.filter(pl.col("day") <= day)
    own = pl.col("stock_id") == stock
    broken = {
        "starts late": past.filter(pl.col("day") >= day - 260),
        "a market day is missing": past.filter(pl.col("day") != day - 15),
        "days of the stock are missing": past.filter(
            ~(own & pl.col("day").is_between(day - 60, day - 40))
        ),
        "a double row": pl.concat([past, past.filter(own & (pl.col("day") == day - 3))]),
    }
    for history in broken.values():
        with pytest.raises(IncompleteHistoryError):
            features_for_jump(
                history, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day
            )
    with pytest.raises(IncompleteHistoryError):
        features_for_jump(past, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day - 1)


def test_the_days_behind_the_past_high_are_counted() -> None:
    table = pl.DataFrame({"stock_id": ["A"] * 300, "day": range(300)}).with_columns(
        traded=True, adj_close=pl.lit(5.0), locked_low_confidence=False, lower_locked=False
    )
    wanted = pl.DataFrame({"stock_id": ["A", "A"], "day": [299, 200]})
    used = past_days_used(table, wanted, NO_BREAKS, RULES, SETTINGS)
    assert used.to_list() == [220, 171]
    breaks = pl.DataFrame({"stock_id": ["A"], "day": [180]})
    assert past_days_used(table, wanted, breaks, RULES, SETTINGS).to_list() == [90, 0]


def test_one_new_jump_of_the_sealed_years_needs_a_clear_word(market: pl.DataFrame) -> None:
    table = measure(market, RULES)
    later = jumps_in(table, RULES, RULES.jump.excess_threshold).filter(
        pl.col("date") >= date(2022, 1, 1)
    )
    stock, day = later["stock_id"][0], later["day"][0]
    past = market.filter(pl.col("day") <= day)
    with pytest.raises(SealedError):
        features_for_jump(past, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day)
    row = features_for_jump(
        past,
        EVENTS,
        DOUBTFUL,
        stock,
        day,
        RULES,
        SETTINGS,
        events_until=day,
        after_final_test=True,
    )
    assert isinstance(row["own_return"], float)
    assert row["own_return"] >= 0.5


def test_added_rows_after_the_last_trade_give_nothing_away(market: pl.DataFrame) -> None:
    opened = market.filter(pl.col("date") < date(2022, 1, 1))
    table = measure(opened, RULES)
    found = jumps_in(table, RULES, RULES.jump.excess_threshold)
    stock, day = found["stock_id"][-1], found["day"][-1]
    past = opened.filter(pl.col("day") <= day)
    last = pl.col("day").filter(pl.col("traded")).max().over("stock_id")
    without = past.filter(pl.col("day") <= last)
    assert without.height < past.height
    one, two = (
        features_for_jump(rows, EVENTS, DOUBTFUL, stock, day, RULES, SETTINGS, events_until=day)
        for rows in (past, without)
    )
    assert one == two


def test_median_is_the_middle_of_the_small_stocks() -> None:
    levels = [100.0 * (n + 1) for n in range(40)]
    market = [
        hand([50.0] * LENGTH, f"Q{n:02}", turnover=[level] * LENGTH)
        for n, level in enumerate(levels)
    ]
    expected = LOUD / median([*levels, LOUD])
    assert ask(hand(rise()), market=market)["turnover_vs_market"] == pytest.approx(expected)
