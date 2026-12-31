"""The clean dataset, built from a tiny fake download. No real price is used."""

import csv
import hashlib
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.clean.build import build_panel, first_look, read_prices, read_yearly
from exitrisk.clean.build_mark import check_built_with
from exitrisk.clean.corporate import action_status, match_actions
from exitrisk.clean.identity import identity_segments, link_identities
from exitrisk.clean.sessions import describe_sessions
from exitrisk.clean.verify import check_panel, check_year, manual_check_rows
from exitrisk.config import load_definitions
from exitrisk.ingest.download import DataConfig, load_data_config
from exitrisk.reporting.quality import build_report, gather, write_manual_check
from tests.helpers import weekdays

RULES = load_definitions()
DATA = load_data_config(Path("config/data.yaml"))
CONFIG = DATA.model_copy(
    update={"panel": DATA.panel.model_copy(update={"first_year": 2012, "last_year": 2013})}
)
DAYS = [day for day in weekdays(400, date(2012, 1, 2)) if day.year <= 2013]
CUT = next(number for number, day in enumerate(DAYS) if day.year == 2013)

BONUS, RENAME, REUSE_1, REUSE_2 = "INE111A01011", "INE222B01011", "INE333C01011", "INE444D01011"
SPLIT_OLD, SPLIT_NEW = "INE555E01011", "INE555E01029"
MARKET, FUND, BROKEN = "INE999Z01011", "INF666F01011", "INE777G01011"

CUT_OLD, CUT_NEW = "INE888H01011", "INE888H01029"
PARTED, KEPT = "INE121J01011", "INE131K01011"
REAL_DVR = "INE224E01036"
JOINED_OLD, JOINED_NEW = "INE242L01011", "INE242L01029"
LEFTOVER = "INE353M01011"
SUNDAY = date(2012, 11, 11)  # Only a fund traded.

Row = tuple[date, str, str, float, float]

DOUBTFUL = pl.DataFrame(
    {
        "symbol": ["MKT", "BRK"],
        "isin": [MARKET, BROKEN],
        "date": [DAYS[33], DAYS[80]],
        "type": ["missing dividend", "wrong ratio"],
        "evidence": ["made up", "made up"],
    }
)


def stock(symbol: str, isin: str, numbers: range, price: float, factor: float = 1.0) -> list[Row]:
    return [(DAYS[number], symbol, isin, price, factor) for number in numbers]


def source_rows() -> list[Row]:
    end = len(DAYS)
    gap = range(CUT - 3, CUT + 2)  # A gap across the new year.
    return [
        *stock("MKT", MARKET, range(end), 50.0),
        *[r for n, r in enumerate(stock("BON", BONUS, range(100), 100.0, 0.5)) if n != 40],
        *stock("CUT", CUT_OLD, range(50), 10.0),
        *stock("CUTNEW", CUT_NEW, range(150, end), 10.0),
        *stock("DEMA", PARTED, range(100), 100.0, 0.7),
        *stock("DEMA", PARTED, range(100, end), 70.0),
        *stock("DEMB", KEPT, range(end), 40.0),
        *stock("GATECHDVR", REAL_DVR, range(end), 5.0),
        *stock("BON", BONUS, range(100, end), 50.0),
        *[row for n, row in enumerate(stock("OLDNAME", RENAME, range(200), 20.0)) if n != 150],
        *stock("NEWNAME", RENAME, range(200, end), 20.0),
        *stock("SAME", REUSE_1, range(50), 10.0),
        *stock("SAME", REUSE_2, range(60, end), 90.0),
        *stock("SPL", SPLIT_OLD, range(120), 100.0, 0.1),
        *stock("SPL", SPLIT_NEW, range(120, end), 10.0),
        *[r for n, r in enumerate(stock("FND", FUND, range(end), 30.0)) if n not in gap],
        (SUNDAY, "FND", FUND, 31.0, 1.0),
        *stock("JOI", JOINED_OLD, range(60), 30.0),
        *stock("JOINEW", JOINED_NEW, range(65, end), 30.0),
        *stock("LEFT", LEFTOVER, range(100), 100.0, 0.5),
        *stock("LEFT", LEFTOVER, range(100, end), 65.0),
        *stock("BRK", BROKEN, range(80), 10.0),
        *stock("BRK", BROKEN, range(80, 300), 100.0),
    ]


def write(path: Path, table: pl.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table.write_parquet(path)


@pytest.fixture(scope="module")
def raw_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    raw = tmp_path_factory.mktemp("raw")
    rows = pl.DataFrame(
        source_rows(), schema=["date", "symbol", "isin", "close", "factor"], orient="row"
    )
    prices = rows.select(
        "date",
        "symbol",
        series=pl.lit("EQ"),
        isin="isin",
        name=pl.col("symbol") + " LTD",
        open="close",
        high="close",
        low="close",
        close="close",
        last="close",
        prev_close="close",
        volume=pl.lit(100),
        turnover=pl.col("close") * 100,
        trades=pl.lit(10),
        adj_factor_cumulative="factor",
        adj_close=pl.col("close") * pl.col("factor"),
    )
    actions = pl.DataFrame(
        [
            ("BON", BONUS, DAYS[100], "bonus", 1, 1, None, None, None),
            ("SPL", SPLIT_NEW, DAYS[120], "split", None, None, None, 10.0, 1.0),
            ("NEWNAME", RENAME, DAYS[150], "rights", 1, 2, None, None, None),
            ("DEMA", PARTED, DAYS[100], "demerger", None, None, None, None, None),
            ("OTHER", REUSE_1, DAYS[55], "merger", None, None, None, None, None),
            ("NOBODY", "INE000X01011", DAYS[10], "dividend", None, None, 1.0, None, None),
            ("MKT", MARKET, DAYS[20], "dividend", None, None, 1.0, None, None),  # 2% of 50.
            ("BON", BONUS, DAYS[20], "dividend", None, None, 1.0, None, None),  # 1% of 100.
            ("MKT", MARKET, DAYS[30], "dividend", None, None, 0.9, None, None),
        ],
        schema={
            "symbol": pl.String,
            "isin": pl.String,
            "ex_date": pl.Date,
            "type": pl.String,
            "ratio_num": pl.Int64,
            "ratio_den": pl.Int64,
            "cash_amount": pl.Float64,
            "face_value_from": pl.Float64,
            "face_value_to": pl.Float64,
        },
        orient="row",
    ).with_columns(raw_subject=pl.lit("made up"))
    for year in (2012, 2013):
        part = prices.filter(pl.col("date").dt.year() == year)
        delivery = part.filter(pl.col("symbol") == "MKT").select(
            "date", "symbol", "series", "volume", delivery_qty=pl.lit(40), delivery_pct=pl.lit(40.0)
        )
        write(raw / CONFIG.yearly["prices_adjusted"].format(year=year), part)
        write(raw / CONFIG.yearly["delivery"].format(year=year), delivery)
        write(
            raw / CONFIG.yearly["actions"].format(year=year),
            actions.filter(pl.col("ex_date").dt.year() == year),
        )
    universe = pl.DataFrame(
        {
            "rebalance_date": [DAYS[0], DAYS[100]],
            "valid_to": [DAYS[49], DAYS[-1]],  # No list is valid on days 50 to 99.
            "rank": [1, 1],
            "symbol": ["MKT", "MKT"],
            "isin": [MARKET, MARKET],
        }
    )
    write(raw / CONFIG.single["universe"], universe)
    demergers = pl.DataFrame(
        [
            (PARTED, "DEMA", DAYS[100], 0.7, "adjusted"),
            (LEFTOVER, "LEFT", DAYS[100], 0.5, "adjusted"),
            (KEPT, "DEMB", DAYS[110], 0.9, "skipped"),  # Only this file knows about it.
        ],
        orient="row",
        schema={
            "isin": pl.String,
            "symbol": pl.String,
            "ex_date": pl.Date,
            "factor": pl.Float64,
            "status": pl.String,
        },
    )
    write(raw / CONFIG.single["demerger_factors"], demergers)
    return raw


@pytest.fixture(scope="module")
def built(raw_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("processed")
    build_panel(CONFIG, RULES, raw_dir, out, DOUBTFUL)
    return out


@pytest.fixture(scope="module")
def panel(built: Path) -> pl.DataFrame:
    return pl.concat([pl.read_parquet(p) for p in sorted((built / "panel").glob("*.parquet"))])


def one(panel: pl.DataFrame, stock_id: str) -> pl.DataFrame:
    return panel.filter(pl.col("stock_id") == stock_id).sort("date")


def test_one_row_per_stock_and_day(panel: pl.DataFrame) -> None:
    assert not panel.select("stock_id", "date").is_duplicated().any()


def test_traded_rows_equal_the_source_rows(panel: pl.DataFrame) -> None:
    traded = panel.filter(pl.col("traded"))
    source = [(d, s, i, p) for d, s, i, p, _ in source_rows() if d != SUNDAY]
    assert sorted(traded.select("date", "symbol", "isin", "close").iter_rows()) == sorted(source)


def test_no_added_row_outside_the_first_and_last_trade(panel: pl.DataFrame) -> None:
    edges = (
        panel.sort("date")
        .group_by("stock_id")
        .agg(pl.col("traded").first().alias("first"), pl.col("traded").last().alias("last"))
    )
    assert edges["first"].all() and edges["last"].all()
    assert one(panel, BROKEN)["date"].max() == DAYS[299]


def test_gap_across_the_new_year_is_filled_with_the_last_real_price(panel: pl.DataFrame) -> None:
    fund = one(panel, FUND)
    assert fund.height == len(DAYS)
    added = fund.filter(~pl.col("traded"))
    assert added["date"].to_list() == DAYS[CUT - 3 : CUT + 2]
    assert added["adj_close"].to_list() == [30.0] * 5
    assert added["last_raw_close"].to_list() == [30.0] * 5
    assert added["volume"].to_list() == [0] * 5
    assert added["close"].null_count() == added["series"].null_count() == 5
    assert added["symbol"].to_list() == ["FND"] * 5


def test_bonus_and_split_are_not_price_breaks_but_a_missing_adjustment_is(
    panel: pl.DataFrame,
) -> None:
    breaks = panel.filter(pl.col("price_break")).select("stock_id", "date").rows()
    assert breaks == [(BROKEN, DAYS[80])]


def test_renamed_stock_and_new_isin_stay_one_stock(panel: pl.DataFrame) -> None:
    assert one(panel, RENAME)["symbol"].unique().sort().to_list() == ["NEWNAME", "OLDNAME"]
    assert one(panel, SPLIT_OLD)["isin"].unique().sort().to_list() == [SPLIT_OLD, SPLIT_NEW]


def test_reused_symbol_is_two_stocks(panel: pl.DataFrame) -> None:
    assert one(panel, REUSE_1)["date"].max() == DAYS[49]
    assert one(panel, REUSE_2)["date"].min() == DAYS[60]


def test_funds_are_kept_but_flagged(panel: pl.DataFrame) -> None:
    fund = one(panel, FUND)
    assert fund["security_type"].unique().to_list() == ["fund"]
    assert fund["is_company"].unique().to_list() == [False]


def test_top_list_is_joined_by_day_and_unknown_without_a_list(panel: pl.DataFrame) -> None:
    market, other = one(panel, MARKET), one(panel, BONUS)
    assert market["in_top_list"].to_list()[:50] == [True] * 50
    assert market["in_top_list"].to_list()[50:100] == [None] * 50
    assert other["in_top_list"].to_list()[100:] == [False] * (len(DAYS) - 100)


def test_missing_delivery_stays_empty(panel: pl.DataFrame) -> None:
    assert one(panel, MARKET)["delivery_pct"].unique().to_list() == [40.0]
    assert one(panel, BONUS)["delivery_pct"].null_count() == len(DAYS)


def test_limit_is_unknown_on_ex_dates_and_moves_to_the_next_trade(panel: pl.DataFrame) -> None:
    unknown = panel.filter(~pl.col("limit_known")).select("stock_id", "date").rows()
    # The rights issue of the renamed stock fell on day 150, when it did not trade.
    assert sorted(unknown) == sorted(
        [
            (MARKET, DAYS[20]),
            (LEFTOVER, DAYS[100]),
            (BONUS, DAYS[100]),
            (PARTED, DAYS[100]),
            (KEPT, DAYS[110]),
            (RENAME, DAYS[151]),
            (SPLIT_OLD, DAYS[120]),
        ]
    )


def test_doubtful_days_are_saved_and_say_if_they_were_a_break_already(built: Path) -> None:
    doubtful = pl.read_parquet(built / "doubtful_days.parquet")
    assert doubtful.columns == ["stock_id", "date", "day", "type", "already_a_break"]
    assert doubtful.drop("day").rows() == [
        (BROKEN, DAYS[80], "wrong ratio", True),
        (MARKET, DAYS[33], "missing dividend", False),
    ]


def test_the_events_say_which_rules_made_them(built: Path) -> None:
    check_built_with(built, RULES)


def test_a_doubtful_day_changes_no_price(built: Path, raw_dir: Path, tmp_path: Path) -> None:
    build_panel(CONFIG, RULES, raw_dir, tmp_path, DOUBTFUL.clear())
    for name in ("panel/panel_2012.parquet", "panel/panel_2013.parquet", "stocks.parquet"):
        assert (built / name).read_bytes() == (tmp_path / name).read_bytes()
    assert (built / "events.parquet").read_bytes() != (tmp_path / "events.parquet").read_bytes()


def test_a_doubtful_day_without_a_trade_stops_the_build(raw_dir: Path, tmp_path: Path) -> None:
    silent = DOUBTFUL.head(1).with_columns(isin=pl.lit(BONUS), date=pl.lit(DAYS[40]))
    with pytest.raises(ValueError, match="without a trade"):
        build_panel(CONFIG, RULES, raw_dir, tmp_path, silent)


def test_events_hold_actions_filed_under_a_later_name(built: Path) -> None:
    events = pl.read_parquet(built / "events.parquet")
    assert events.select("stock_id", "date", "kind").rows() == [
        (PARTED, DAYS[100], "adjusted_demerger"),
        (KEPT, DAYS[110], "unadjusted_demerger"),
        (RENAME, DAYS[151], "rights"),
        (JOINED_OLD, DAYS[65], "price_break"),  # The first day after the join.
        (REUSE_1, DAYS[55], "merger"),  # After the last trade on day 49, so it must be kept.
        (LEFTOVER, DAYS[100], "adjusted_demerger"),
        (LEFTOVER, DAYS[100], "price_break"),
        (BROKEN, DAYS[80], "price_break"),  # Also on the list of doubtful days, but counted once.
        (MARKET, DAYS[33], "price_break"),  # Only on the list of doubtful days.
    ]


def test_actions_are_marked_and_unmatched_ones_are_kept(built: Path) -> None:
    actions = pl.read_parquet(built / "actions.parquet")
    actions = actions.filter(
        (pl.col("symbol") != "BON") | (pl.col("type") == "bonus")  # Its dividend is tested apart.
    )
    found = {row["symbol"]: (row["matched_by"], row["status"]) for row in actions.to_dicts()}
    assert found == {
        "BON": ("isin", "adjusted"),
        "SPL": ("isin", "adjusted"),
        "NEWNAME": ("isin", "not_adjusted"),
        "DEMA": ("isin", "adjusted"),
        "DEMB": ("isin", "not_adjusted"),
        "OTHER": ("isin_outside_history", "not_adjusted"),
        "NOBODY": ("unmatched", "unclear"),
        "MKT": ("isin", "not_adjusted"),
        "LEFT": ("isin", "adjusted"),
    }


def test_last_trade_is_recorded_without_a_judgement(built: Path) -> None:
    stocks = pl.read_parquet(built / "stocks.parquet")
    broken = stocks.filter(pl.col("stock_id") == BROKEN).row(0, named=True)
    assert broken["last_traded_date"] == DAYS[299]
    assert broken["silent_days_at_end"] == len(DAYS) - 300
    assert not [name for name in stocks.columns if "fail" in name or "delist" in name]


def test_building_twice_gives_identical_files(built: Path, raw_dir: Path, tmp_path: Path) -> None:
    build_panel(CONFIG, RULES, raw_dir, tmp_path, DOUBTFUL)

    def digests(folder: Path) -> dict[str, str]:
        return {
            path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*.parquet"))
        }

    assert digests(tmp_path) == digests(built)
    assert len(digests(built)) == 7


def test_checks_pass_on_a_good_panel_and_fail_on_a_damaged_one(
    built: Path, raw_dir: Path, tmp_path: Path
) -> None:
    assert check_panel(CONFIG, RULES, raw_dir, built)["problems"].sum() == 0
    build_panel(CONFIG, RULES, raw_dir, tmp_path, DOUBTFUL)
    target = tmp_path / "panel" / "panel_2013.parquet"
    pl.read_parquet(target)[1:].write_parquet(target)
    assert check_panel(CONFIG, RULES, raw_dir, tmp_path)["problems"].sum() > 0


def test_manual_check_rows_are_repeatable_companies_with_empty_columns(built: Path) -> None:
    first, second = (manual_check_rows(CONFIG, built) for _ in range(2))
    assert first.equals(second)
    assert first.height == CONFIG.panel.manual_check_rows
    assert set(first["date"].dt.year()) == {2012, 2013}
    assert "FND" not in first["symbol"].to_list()
    checked = [name for name in first.columns if name.startswith("my_")]
    assert checked and all(first[name].null_count() == first.height for name in checked)
    lines = list(csv.reader(first.write_csv().splitlines()))
    assert len(lines) == first.height + 1


# --- Corporate actions, one case at a time --------------------------------------------------------


def status(kind: str, change: float | None, config: DataConfig = CONFIG, **numbers: float) -> str:
    row = {
        "stock_id": "A",
        "effective_date": DAYS[1] if change is not None else None,
        "type": kind,
        "ratio_num": None,
        "ratio_den": None,
        "cash_amount": None,
        "face_value_from": None,
        "face_value_to": None,
        "demerger_factor": None,
        "demerger_status": None,
        **numbers,
    }
    table = pl.DataFrame(
        [row],
        schema_overrides={
            "demerger_status": pl.String,
            "effective_date": pl.Date,
            **{
                name: pl.Float64
                for name in (
                    "ratio_num",
                    "ratio_den",
                    "cash_amount",
                    "face_value_from",
                    "face_value_to",
                    "demerger_factor",
                )
            },
        },
    )
    changes = pl.DataFrame(
        {
            "stock_id": ["A"],
            "effective_date": [DAYS[1]],
            "factor_change": [change],
            "last_raw_close": [100.0],
        },
        schema_overrides={"factor_change": pl.Float64},
    )
    result = action_status(table, changes, config.panel)
    return str(result["status"][0])


def test_action_is_adjusted_only_if_the_factor_moved_by_the_right_amount() -> None:
    assert status("split", 0.1, face_value_from=10, face_value_to=1) == "adjusted"
    assert status("split", 1.0, face_value_from=10, face_value_to=1) == "not_adjusted"
    assert status("split", 0.5, face_value_from=10, face_value_to=1) == "unclear"
    assert status("bonus", 0.25, ratio_num=3, ratio_den=1) == "adjusted"
    assert status("dividend", 0.98, cash_amount=2) == "adjusted"
    assert status("dividend", None, cash_amount=2) == "unclear"
    assert status("dividend", 0.98) == "unclear"  # The amount is unknown.


def test_a_bonus_and_split_filed_as_one_action_use_both_ratios() -> None:
    both = {"face_value_from": 10.0, "face_value_to": 1.0, "ratio_num": 1.0, "ratio_den": 1.0}
    assert status("split", 0.05, **both) == "adjusted"  # type: ignore[arg-type]
    assert status("split", 0.1, **both) == "unclear"  # type: ignore[arg-type]


def test_rights_and_buybacks_are_never_called_adjusted() -> None:
    assert status("rights", 1.0) == "not_adjusted"
    assert status("buyback", 0.98) == "not_adjusted"


def test_demerger_uses_the_publishers_decision() -> None:
    table = {"demerger_factor": 0.7}
    assert status("demerger", 0.7, **table, demerger_status="adjusted") == "adjusted"  # type: ignore[arg-type]
    assert status("demerger", 1.0, **table, demerger_status="skipped") == "not_adjusted"  # type: ignore[arg-type]
    assert status("demerger", 1.0) == "unclear"


def test_action_prefers_the_isin_but_only_if_the_stock_existed_then() -> None:
    segments = pl.DataFrame(
        [
            ("AAA", "I1", DAYS[0], DAYS[50], "S1"),
            ("BBB", "I2", DAYS[60], DAYS[90], "S2"),
            ("CCC", "I3", DAYS[0], DAYS[50], "S3"),
        ],
        schema=["symbol", "isin", "first", "last", "stock_id"],
        orient="row",
    )
    actions = pl.DataFrame(
        [
            ("ZZZ", "I1", DAYS[10]),  # Other name, right ISIN.
            ("AAA", "I2", DAYS[10]),  # The ISIN belongs to a stock that did not exist yet.
            ("ZZZ", "I2", DAYS[95]),  # After the last trade.
            ("ZZZ", "I9", DAYS[10]),
            ("CCC", "I1", DAYS[10]),  # Two different live stocks. The symbol is trusted.
        ],
        schema=["symbol", "isin", "ex_date"],
        orient="row",
    )
    matched = match_actions(actions, segments)
    assert matched.select("stock_id", "matched_by").rows() == [
        ("S1", "isin"),
        ("S1", "symbol"),
        ("S2", "isin_outside_history"),
        (None, "unmatched"),
        ("S3", "conflict"),
    ]


def test_sessions_without_companies_and_short_sessions_are_marked() -> None:
    days = weekdays(30)
    table = pl.DataFrame(
        {
            "date": days,
            "companies": [100] * 20 + [0] + [100] * 9,
            "turnover": [1000.0] * 10 + [100.0] + [1000.0] * 19,
        }
    )
    marked = describe_sessions(table, CONFIG.panel)
    assert marked.filter(pl.col("short_session"))["date"].to_list() == [days[10]]
    assert marked.filter(~pl.col("company_session"))["date"].to_list() == [days[20]]
    assert not marked["weekend"].any()


# --- The quality report ---


def test_report_counts_the_data_and_never_overwrites_the_owners_notes(
    built: Path, raw_dir: Path, tmp_path: Path
) -> None:
    result = gather(CONFIG, RULES, raw_dir, built)
    assert result.years["real trades"].sum() == len(source_rows()) - 1  # Without the Sunday.
    assert result.breaks["stock_id"].to_list() == [BROKEN]
    assert result.breaks["last_close"].to_list() == [10.0]
    report = build_report(
        CONFIG, RULES, result, check_panel(CONFIG, RULES, raw_dir, built), raw_dir, "none"
    )
    assert "not measured: [X]" in report  # There is no raw file in the fake download.
    assert "| 2012 |" in report
    assert "{" not in report  # Every number was really filled in.
    assert "| 2012-11-11 | Sunday | 1 | 0 |" in report  # Left out, but never silently.
    path = tmp_path / "check.csv"
    rows = manual_check_rows(CONFIG, built)
    assert write_manual_check(rows, path).startswith("wrote")
    noted = path.read_text(encoding="utf-8").replace(",,", ",seen,", 1)
    path.write_text(noted, encoding="utf-8", newline="\n")
    assert write_manual_check(rows, path).startswith("kept")
    assert path.read_text(encoding="utf-8") == noted
    assert write_manual_check(rows.with_columns(symbol=pl.lit("X")), path).startswith("WARNING")


def test_report_tables_have_a_fixed_order(built: Path, raw_dir: Path) -> None:
    result = gather(CONFIG, RULES, raw_dir, built)
    checks = check_panel(CONFIG, RULES, raw_dir, built)
    first = build_report(CONFIG, RULES, result, checks, raw_dir, "none")
    assert "| type | adjusted | not_adjusted | unclear |" in first
    links = result.overview.links
    for name in ("linked", "doubtful"):  # The order in which pairs were found must not matter.
        object.__setattr__(links, name, getattr(links, name).reverse())
    result.actions = result.actions.reverse()
    assert build_report(CONFIG, RULES, result, checks, raw_dir, "none") == first


def test_identities_do_not_depend_on_reading_the_data_year_by_year(raw_dir: Path) -> None:
    whole = pl.concat([rows for _, rows in read_prices(CONFIG, RULES, raw_dir)])
    expected = link_identities(identity_segments(whole), RULES, whole.select("isin", "date"))
    overview = first_look(CONFIG, RULES, raw_dir)
    assert overview.segments.height == identity_segments(whole).height
    assert overview.links.ids.equals(expected.ids)
    assert overview.links.linked.equals(expected.linked)
    assert overview.links.doubtful.equals(expected.doubtful)


# --- Cases a reviewer found untested ---


def test_added_row_carries_raw_and_adjusted_prices_separately(panel: pl.DataFrame) -> None:
    added = one(panel, BONUS).filter(~pl.col("traded"))
    assert added.select("date", "last_raw_close", "adj_close").rows() == [(DAYS[40], 100.0, 50.0)]


def test_check_finds_a_wrong_carried_price(built: Path, raw_dir: Path) -> None:
    year = pl.read_parquet(built / "panel" / "panel_2012.parquet")
    wrong = year.with_columns(
        last_raw_close=pl.when(pl.col("traded")).then("last_raw_close").otherwise("adj_close")
    )
    spans = pl.read_parquet(built / "stocks.parquet")
    source = read_yearly(CONFIG, raw_dir, "prices_adjusted", 2012)
    name = "added rows with a wrong carried price"
    assert check_year(source, year, spans, RULES)[name] == 0
    assert check_year(source, wrong, spans, RULES)[name] == 1


def test_actions_on_one_day_are_checked_together() -> None:
    kinds = {name: pl.Float64 for name in ("cash_amount", "demerger_factor")}
    actions = pl.DataFrame(
        {
            "stock_id": ["A", "A"],
            "effective_date": [DAYS[1]] * 2,
            "type": ["split", "bonus"],
            "ratio_num": [None, 1.0],
            "ratio_den": [None, 1.0],
            "cash_amount": [None, None],
            "face_value_from": [10.0, None],
            "face_value_to": [1.0, None],
            "demerger_factor": [None, None],
            "demerger_status": [None, None],
        },
        schema_overrides={**kinds, "demerger_status": pl.String},
    )
    changes = pl.DataFrame(
        {
            "stock_id": ["A"],
            "effective_date": [DAYS[1]],
            "factor_change": [0.05],
            "last_raw_close": [100.0],
        }
    )
    assert action_status(actions, changes, CONFIG.panel)["status"].to_list() == ["adjusted"] * 2


def test_a_company_cut_in_two_is_listed_whatever_the_gap(built: Path, raw_dir: Path) -> None:
    doubtful = first_look(CONFIG, RULES, raw_dir).links.doubtful
    assert doubtful.select("reason", "old_isin", "new_isin").rows() == [
        ("same symbol, different company code", REUSE_1, REUSE_2),
        ("same company code, new symbol and ISIN, gap too long", CUT_OLD, CUT_NEW),
    ]
    stocks = pl.read_parquet(built / "stocks.parquet")
    later = stocks.filter(pl.col("later_stock_id").is_not_null())
    assert later.select("stock_id", "later_stock_id").rows() == [(CUT_OLD, CUT_NEW)]


def test_a_dvr_with_an_ordinary_isin_is_not_a_company(panel: pl.DataFrame) -> None:
    assert one(panel, REAL_DVR)["security_type"].unique().to_list() == ["dvr"]


def test_the_step_left_after_an_adjustment_is_kept(built: Path) -> None:
    actions = pl.read_parquet(built / "actions.parquet")
    left = dict(actions.sort("ex_date").select("symbol", "step_left").iter_rows())
    assert left["BON"] == pytest.approx(1.0)
    assert left["DEMA"] == pytest.approx(1.0)
    assert left["NOBODY"] is None


# --- Rules added in Phase 2b ---


def test_a_session_without_companies_is_left_out_and_reported(
    built: Path, panel: pl.DataFrame, raw_dir: Path
) -> None:
    calendar = pl.read_parquet(built / "calendar.parquet")
    assert calendar["date"].to_list() == DAYS
    assert calendar["day"].to_list() == list(range(len(DAYS)))
    assert SUNDAY not in panel["date"].to_list()
    left_out = first_look(CONFIG, RULES, raw_dir).left_out
    assert left_out.select("date", "instruments", "companies").rows() == [(SUNDAY, 1, 0)]


def test_checks_notice_a_company_day_missing_from_the_panel(built: Path, raw_dir: Path) -> None:
    year = pl.read_parquet(built / "panel" / "panel_2012.parquet")
    spans = pl.read_parquet(built / "stocks.parquet")
    source = read_yearly(CONFIG, raw_dir, "prices_adjusted", 2012)
    missing = check_year(source, year.filter(pl.col("date") != DAYS[10]), spans, RULES)
    assert missing["source rows missing from the panel"] > 0


def test_new_symbol_and_isin_of_one_company_become_one_stock(panel: pl.DataFrame) -> None:
    joined = one(panel, JOINED_OLD)
    assert joined["isin"].unique().sort().to_list() == [JOINED_OLD, JOINED_NEW]
    assert joined.filter(~pl.col("traded"))["date"].to_list() == DAYS[60:65]
    assert one(panel, JOINED_NEW).is_empty()


def test_the_first_day_after_a_join_under_a_new_symbol_is_always_a_price_break(
    built: Path, panel: pl.DataFrame
) -> None:
    # The publisher's factor does not carry over a new symbol and ISIN, so no step is trusted there,
    # not even a step of exactly 1. The panel column keeps the plain 1.5 rule.
    events = pl.read_parquet(built / "events.parquet").filter(pl.col("stock_id") == JOINED_OLD)
    assert events.select("date", "kind").rows() == [(DAYS[65], "price_break")]
    first = one(panel, JOINED_OLD).filter(pl.col("date") == DAYS[65]).row(0, named=True)
    assert (first["open_step"], first["price_break"]) == (1.0, False)


def test_large_dividends_are_measured_against_the_raw_close(panel: pl.DataFrame) -> None:
    # The dividend is 1.0. That is 1% of the raw close of 100 and 2% of the adjusted close of 50.
    known = one(panel, BONUS).filter(pl.col("date") == DAYS[20])["limit_known"].to_list()
    assert known == [True]


def test_stocks_hold_the_stop_labels(built: Path) -> None:
    stocks = pl.read_parquet(built / "stocks.parquet")
    labels = dict(stocks.select("stock_id", "stop_label").iter_rows())
    assert labels[MARKET] == "trading"
    assert labels[BROKEN] == "stopped"
    assert labels[CUT_OLD] == "came_back_later"
    assert not stocks["mass_stop"].any()
