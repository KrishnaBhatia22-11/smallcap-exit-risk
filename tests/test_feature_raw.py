"""Cut the raw download after a jump day, rebuild everything from it, and compare the features."""

from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from exitrisk.clean import build as clean
from exitrisk.clean.build import build_panel
from exitrisk.ingest.download import CONFIG_PATH, DataConfig, load_data_config
from exitrisk.jumps.build import build_jumps
from exitrisk.outcomes.build import copy_open_part
from exitrisk.proofs.feature_raw import cut_raw, raw_test, spread_days
from exitrisk.reporting.features import build_rows
from tests.helpers import RULES
from tests.study_files import made_up_panel

DATA = load_data_config(CONFIG_PATH)
CONFIG = DATA.model_copy(
    update={
        "panel": DATA.panel.model_copy(update={"first_year": 2019, "last_year": 2023}),
        "features": DATA.features.model_copy(update={"raw_cut_days": 4}),
    }
)
LISTED = pl.DataFrame(
    schema={"symbol": pl.String, "isin": pl.String, "date": pl.Date, "type": pl.String}
)


def isin(stock_id: str) -> str:
    return f"INE{int(stock_id[-2:]) + 100}{stock_id[0]}01011"


def write(path: Path, table: pl.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table.write_parquet(path)


def raw_files(folder: Path) -> None:
    """A made-up download: prices, deliveries, actions, top lists and demergers."""
    panel = made_up_panel(seed=7, wild=30).filter("traded")
    codes = {name: isin(name) for name in panel["stock_id"].unique()}
    prices = panel.select(
        "date",
        "symbol",
        "series",
        isin=pl.col("stock_id").replace_strict(codes),
        name="symbol",
        open="close",
        high="high",
        low="low",
        close="close",
        last="close",
        prev_close=pl.col("prev_close").fill_null(pl.col("close")),
        volume="volume",
        turnover="turnover",
        trades=pl.lit(10),
        adj_factor_cumulative=pl.lit(1.0),
        adj_close="close",
    )
    actions = pl.DataFrame(
        {"symbol": ["SRISER01"] * 2, "isin": [isin("RISER01")] * 2}
    ).with_columns(
        pl.Series("ex_date", [date(2020, 6, 1), date(2021, 6, 1)]),
        type=pl.lit("rights"),
        ratio_num=pl.lit(1),
        ratio_den=pl.lit(2),
        cash_amount=pl.lit(None, pl.Float64),
        face_value_from=pl.lit(None, pl.Float64),
        face_value_to=pl.lit(None, pl.Float64),
        raw_subject=pl.lit("made up"),
    )
    for year in range(2019, 2024):
        part = prices.filter(pl.col("date").dt.year() == year)
        write(folder / CONFIG.yearly["prices_adjusted"].format(year=year), part)
        write(
            folder / CONFIG.yearly["delivery"].format(year=year),
            part.select(
                "date", "symbol", "series", delivery_qty=pl.lit(1), delivery_pct=pl.lit(1.0)
            ),
        )
        of_year = actions.filter(pl.col("ex_date").dt.year() == year)
        write(folder / CONFIG.yearly["actions"].format(year=year), of_year)
    days = prices["date"].unique().sort().to_list()
    starts = list(range(0, len(days), 21))
    names = sorted(codes)
    lists = [
        {
            "rebalance_date": days[start],
            "valid_to": days[min(start + 20, len(days) - 1)],
            "rank": rank,
            "symbol": f"S{name}",
            "isin": codes[name],
        }
        for number, start in enumerate(starts)
        for rank, name in enumerate(names[number % 7 :: 7], start=1)
    ]
    write(folder / CONFIG.single["universe"], pl.DataFrame(lists))
    demergers = pl.DataFrame(
        {
            "isin": [isin("RISER02")],
            "symbol": ["SRISER02"],
            "ex_date": [date(2023, 1, 5)],
            "factor": [0.9],
            "status": ["skipped"],
        }
    )
    write(folder / CONFIG.single["demerger_factors"], demergers)


def everything(raw: Path, folder: Path) -> pl.DataFrame:
    """The features of all open jumps, the normal way."""
    data = folder / "data"
    build_panel(CONFIG, RULES, raw, data, LISTED)
    marks = {"code_commit": "c" * 40, "rules_version": RULES.version}
    build_jumps(data, data / "jumps", RULES, marks)
    copy_open_part(data, data / "open", RULES)
    return build_rows(data / "open", RULES, CONFIG.features)


@pytest.fixture(scope="module")
def raw(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("raw")
    raw_files(folder)
    return folder


def test_features_from_cut_raw_files_are_the_same(raw: Path, tmp_path: Path) -> None:
    rows = everything(raw, tmp_path)
    done = raw_test(raw, tmp_path / "work", rows, CONFIG, RULES, LISTED)
    assert rows.height > 20
    assert done.changed == []
    assert done.days == 4
    assert done.jumps >= 4
    assert not (tmp_path / "work").exists()
    wrong = rows.with_columns(pl.col("raw_price") + 1)
    found = raw_test(raw, tmp_path / "work", wrong, CONFIG, RULES, LISTED)
    assert len(found.changed) == found.jumps
    assert {name for _, _, name in found.changed} == {"raw_price"}


def test_a_look_ahead_in_the_builder_is_found(
    monkeypatch: pytest.MonkeyPatch, raw: Path, tmp_path: Path
) -> None:
    # The cut and nonsense tests start from the finished panel and cannot see this one. The list is
    # used 30 days before the jump, so only a look of more than 30 days ahead goes past the jump.
    real = clean.add_top_list

    def later(panel: pl.DataFrame, *rest: Any) -> pl.DataFrame:  # noqa: ANN401
        ahead = pl.col("in_top_list").shift(-45).over("stock_id")
        return real(panel, *rest).sort("stock_id", "date").with_columns(in_top_list=ahead)

    monkeypatch.setattr(clean, "add_top_list", later)
    rows = everything(raw, tmp_path)
    config = CONFIG.model_copy(
        update={"features": CONFIG.features.model_copy(update={"raw_cut_days": 8})}
    )
    assert raw_found(raw, tmp_path, rows, config)


def raw_found(raw: Path, folder: Path, rows: pl.DataFrame, config: DataConfig) -> bool:
    """True if the test sees a change, or a jump that is not there on the evening of its day."""
    try:
        return bool(raw_test(raw, folder / "work", rows, config, RULES, LISTED).changed)
    except ValueError:
        return True


def test_the_cut_files_hold_nothing_later(raw: Path, tmp_path: Path) -> None:
    last = date(2021, 3, 10)
    cut_raw(raw, tmp_path, CONFIG, last)
    seen: dict[str, Any] = {}
    for file in tmp_path.rglob("*.parquet"):
        table = pl.read_parquet(file, hive_partitioning=False)
        for name in {"date", "ex_date", "rebalance_date"} & set(table.columns):
            if table.height:
                seen[file.relative_to(tmp_path).as_posix()] = table[name].max()
    assert max(seen.values()) == last
    assert not list(tmp_path.rglob("*2022*"))
    assert len(seen) >= 7


def test_the_sealed_years_are_refused(raw: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="sealed"):
        cut_raw(raw, tmp_path, CONFIG, date(2022, 1, 3), RULES)


def test_days_are_spread_from_first_to_last() -> None:
    assert spread_days(list(range(101)), 5) == [0, 25, 50, 75, 100]
    assert spread_days([3, 4], 5) == [3, 4]
