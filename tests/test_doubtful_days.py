"""The list of doubtful days: it cannot change quietly, and every day becomes a price break."""

from datetime import date
from pathlib import Path

import polars as pl
import pytest

from exitrisk.clean.doubtful import COLUMNS, load_doubtful_days, place_doubtful_days
from tests.helpers import RULES

DAY = date(2015, 8, 3)
IDS = pl.DataFrame({"symbol": ["OLD", "NEW"], "isin": ["I1", "I2"], "stock_id": ["I1", "I1"]})
TRADED = pl.DataFrame({"stock_id": ["I1", "I1"], "date": [DAY, date(2015, 8, 5)]})


def listed(isin: str = "I2", day: date = DAY) -> pl.DataFrame:
    return pl.DataFrame(
        {"symbol": ["NEW"], "isin": [isin], "date": [day], "type": ["x"], "evidence": ["y"]}
    )


def test_the_list_in_the_repo_is_the_one_the_rules_name() -> None:
    found = load_doubtful_days(RULES)
    assert found.columns == COLUMNS
    assert found.height == RULES.price_break.doubtful_days.rows == 134
    assert found.null_count().sum_horizontal().item() == 0
    assert not found.select("isin", "date").is_duplicated().any()
    before = found.filter(pl.col("date") < date(2022, 1, 1))
    assert (before.height, before["date"].min()) == (67, date(2012, 6, 28))


@pytest.mark.parametrize("damage", ["text", "row"])
def test_a_changed_list_is_refused(tmp_path: Path, damage: str) -> None:
    wanted = RULES.price_break.doubtful_days
    text = Path(wanted.file).read_text(encoding="utf-8")
    if damage == "text":
        text = text.replace("2015-08-03", "2015-08-04", 1)
    else:
        text = "\n".join(text.splitlines()[:-1]) + "\n"
    changed = tmp_path / wanted.file
    changed.parent.mkdir()
    changed.write_text(text, encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="checksum"):
        load_doubtful_days(RULES, tmp_path)


def test_a_list_with_another_number_of_rows_is_refused() -> None:
    wanted = RULES.price_break.doubtful_days.model_copy(update={"rows": 135})
    breaks = RULES.price_break.model_copy(update={"doubtful_days": wanted})
    with pytest.raises(ValueError, match="rows"):
        load_doubtful_days(RULES.model_copy(update={"price_break": breaks}))


def test_a_day_is_placed_on_its_stock_also_under_a_later_code() -> None:
    placed = place_doubtful_days(listed(), IDS, TRADED)
    assert placed.rows() == [("I1", DAY, "x")]


@pytest.mark.parametrize(("isin", "day"), [("I9", DAY), ("I2", date(2015, 8, 4))])
def test_a_day_that_fits_no_trade_stops_the_build(isin: str, day: date) -> None:
    with pytest.raises(ValueError, match="NEW"):
        place_doubtful_days(listed(isin, day), IDS, TRADED)
