"""Build the panel, check it, and write the data quality report.

Every number in the report is counted here from the files. It holds counts about the data only: no
jump, locked day, crash, trapped case, exit gap or rate.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import polars as pl
import typer

from exitrisk.clean.build import Overview, build_panel, first_look, read_yearly, years_of
from exitrisk.clean.memory import peak_memory_bytes
from exitrisk.clean.verify import check_panel, manual_check_rows, read_panel
from exitrisk.config import Definitions, load_definitions
from exitrisk.ingest.checks import KEYS, impossible_prices, value_differences, weekly_traders
from exitrisk.ingest.download import DataConfig, load_data_config
from exitrisk.ingest.markdown import show, to_markdown

REPORT_PATH = Path("reports/phase2_data_quality.md")
CONFIG_PATH = Path("config/data.yaml")
MANUAL_PATH = Path("reports/phase2_manual_check.csv")
BIG_ACTIONS = ("split", "bonus", "demerger", "rights")


@dataclass
class Built:
    """The finished files that the report counts."""

    overview: Overview
    stocks: pl.DataFrame
    actions: pl.DataFrame
    events: pl.DataFrame
    years: pl.DataFrame
    breaks: pl.DataFrame
    gaps: pl.DataFrame
    weekly: pl.DataFrame
    delivery: pl.DataFrame
    odd_prices: pl.DataFrame
    dear_days: pl.DataFrame


def year_text(table: pl.DataFrame) -> pl.DataFrame:
    """Write years as text, so that 2012 is not shown as 2,012."""
    return table.with_columns(pl.col("year").cast(pl.String))


def count_year(year: int, panel: pl.DataFrame) -> dict[str, int]:
    """Count rows, stocks and marks in one year."""
    traded, company = pl.col("traded"), pl.col("is_company")
    row = panel.select(
        pl.col("date").n_unique().alias("trading days"),
        pl.len().alias("rows"),
        traded.sum().alias("real trades"),
        (~traded).sum().alias("added no-trade rows"),
        pl.col("stock_id").n_unique().alias("stocks"),
        pl.col("stock_id").filter(company).n_unique().alias("company stocks"),
        (company & traded).sum().alias("company trades"),
        (company & ~traded).sum().alias("company added rows"),
        pl.col("in_top_list").is_null().sum().alias("rows without a valid top-500 list"),
        (~pl.col("limit_known")).sum().alias("days with an unknown price limit"),
    ).row(0, named=True)
    return {"year": year, **{name: int(value) for name, value in row.items()}}


def gather(config: DataConfig, rules: Definitions, raw_dir: Path, out_dir: Path) -> Built:
    """Read the finished files one year at a time and keep only small tables."""
    counted, breaks, gaps, weekly, delivery, odd, dear = [], [], [], [], [], [], []
    calendar = pl.read_parquet(out_dir / "calendar.parquet").select("date", "day")
    before = calendar.rename({"date": "last_traded_date", "day": "last_traded_day"})
    for year in years_of(config):
        panel = read_panel(out_dir, year)
        traded = panel.filter(pl.col("traded"))
        companies = traded.filter(pl.col("is_company"))
        label = pl.lit(year).alias("year")
        counted.append(count_year(year, panel))
        breaks.append(
            traded.filter(pl.col("price_break")).with_columns(
                label, last_close=pl.col("open") / pl.col("open_step")
            )
        )
        gaps.append(
            companies.join(before, on="last_traded_date")
            .filter(pl.col("day") - pl.col("last_traded_day") > config.panel.long_gap_days)
            .select(label, "stock_id", "symbol", "last_traded_date", "date")
        )
        by_stock = companies.select("date", "series", symbol="stock_id")
        weekly.append(weekly_traders(by_stock, config.profile.weekly_min_weeks).select(label, "*"))
        delivery.append(
            traded.group_by("series")
            .agg(
                pl.len().cast(pl.Int64).alias("trades"),
                pl.col("delivery_pct").is_null().sum().cast(pl.Int64).alias("missing"),
            )
            .select(label, "*")
        )
        dear.append(
            panel.filter(
                pl.col("is_company") & (pl.col("last_raw_close") >= rules.small_stock.min_raw_close)
            ).select("stock_id", dear_day="day")
        )
        odd.append({"year": year, **impossible_prices(traded)})
    return Built(
        overview=first_look(config, rules, raw_dir),
        stocks=pl.read_parquet(out_dir / "stocks.parquet"),
        actions=pl.read_parquet(out_dir / "actions.parquet"),
        events=pl.read_parquet(out_dir / "events.parquet"),
        years=pl.DataFrame(counted),
        breaks=pl.concat(breaks),
        gaps=pl.concat(gaps),
        weekly=pl.concat(weekly),
        delivery=pl.concat(delivery),
        odd_prices=pl.DataFrame(odd),
        dear_days=pl.concat(dear),
    )


def raw_section(config: DataConfig, raw_dir: Path) -> str:
    """Compare the raw and adjusted files of the first year."""
    year = config.panel.first_year
    path = raw_dir / config.yearly_raw["prices_raw"].format(year=year)
    if not path.exists():
        return f"Raw prices for {year} are not downloaded, so this was not measured: [X]."
    raw = pl.read_parquet(path, hive_partitioning=False)
    adjusted = read_yearly(config, raw_dir, "prices_adjusted", year)
    counts = value_differences(raw, adjusted, KEYS)
    total = sum(counts.values())
    verdict = (
        "They match, so the other raw years were not downloaded."
        if total == 0
        else "They do not match. Every raw year is needed."
    )
    return (
        f"Raw {year} has {raw.height:,} rows and adjusted {year} has {adjusted.height:,}. "
        f"Different values in all {len(counts) - 1} compared columns together: {total:,}. {verdict}"
    )


def identity_section(built: Built) -> str:
    """Report the links made and list every doubtful one."""
    links = built.overview.links
    doubtful = links.doubtful.sort("reason", "new_first", "new_symbol")
    reasons = doubtful.group_by("reason").len("pairs").sort("reason")
    renamed = built.stocks.filter(pl.col("all_symbols").str.contains(", ")).height
    new_code = built.stocks.filter(pl.col("all_isins").str.contains(", ")).height
    return "\n\n".join(
        [
            f"{links.ids.height:,} pairs of symbol and ISIN became {built.stocks.height:,} stocks. "
            f"{renamed:,} stocks had more than one symbol and {new_code:,} had more than one ISIN.",
            "These pairs look related but do not meet the rule. They were **not** linked:",
            to_markdown(reasons),
            to_markdown(doubtful),
        ]
    )


def type_section(built: Built) -> str:
    """Count stocks by kind."""
    kinds = built.stocks.group_by("security_type").agg(
        pl.len().alias("stocks"), pl.col("traded_days").sum().alias("real trades")
    )
    marked = kinds.with_columns(
        used=pl.when(pl.col("security_type") == "company")
        .then(pl.lit("yes"))
        .otherwise(pl.lit("no"))
    )
    return to_markdown(marked.rename({"used": "the study can use it"}).sort("security_type"))


def session_section(built: Built) -> str:
    """List weekend sessions, short sessions and sessions without companies."""
    odd = built.overview.calendar.filter(
        pl.col("weekend") | pl.col("short_session") | ~pl.col("company_session")
    )
    return to_markdown(
        odd.select(
            "date",
            pl.col("date").dt.strftime("%A").alias("weekday"),
            "instruments",
            "companies",
            pl.col("turnover_share").round(2).alias("turnover / usual day"),
            "weekend",
            "short_session",
        )
    )


def action_section(config: DataConfig, built: Built) -> str:
    """Count actions by result and by how their stock was found."""
    statuses = (
        built.actions.group_by("type", "status")
        .len("n")
        .pivot("status", index="type", values="n")
        .fill_null(0)
        .sort("type")
    )
    matched = built.actions.group_by("matched_by").len("actions").sort("matched_by")
    unmatched = (
        built.actions.filter(pl.col("matched_by") == "unmatched")
        .group_by("type")
        .len("unmatched")
        .sort("type")
    )
    unclear = built.actions.filter(
        (pl.col("status") == "unclear") & pl.col("type").is_in(BIG_ACTIONS)
    ).select("symbol", "ex_date", "type", "expected_together", "factor_change", "raw_subject")
    return "\n\n".join(
        [
            to_markdown(statuses),
            "How the stock was found:",
            to_markdown(matched),
            "Actions with no stock in the price files:",
            to_markdown(unmatched),
            "Splits, bonuses and demergers that stay unclear:",
            to_markdown(unclear),
            "Adjusted actions of companies that still leave a large step. 1 means no step is left:",
            to_markdown(leftover_steps(config, built)),
        ]
    )


def tiny(config: DataConfig) -> pl.Expr:
    """True if the last close before the break was a tiny price."""
    return pl.col("last_close") <= config.panel.tiny_price * (1 + config.panel.same_factor)


def break_section(config: DataConfig, built: Built) -> str:
    """Count price breaks by year and list the largest."""
    company = pl.col("is_company")
    by_year = (
        built.breaks.group_by("year")
        .agg(
            (company & tiny(config)).sum().alias("companies, tiny price"),
            (company & ~tiny(config)).sum().alias("companies, other"),
            (~company).sum().alias("not companies"),
            pl.len().alias("all"),
        )
        .sort("year")
    )
    known = (
        built.actions.filter(pl.col("type").is_in(BIG_ACTIONS))
        .group_by("stock_id", date="effective_date")
        .agg(pl.col("type").unique().sort().str.join(", ").alias("action that day"))
    )
    largest = (
        built.breaks.filter(company)
        .with_columns(size=pl.col("open_step").log().abs())
        .sort(["size", "stock_id", "date"], descending=[True, False, False])
        .head(config.panel.largest_breaks)
        .join(known, on=["stock_id", "date"], how="left", maintain_order="left")
        .select(
            "date",
            "symbol",
            "last_traded_date",
            "open",
            pl.col("open_step").round(3).alias("open / last adjusted close"),
            "action that day",
        )
    )
    return "\n\n".join(
        [
            f"A tiny price is a last close of Rs {config.panel.tiny_price} or less.",
            to_markdown(year_text(by_year)),
            f"The {config.panel.largest_breaks} largest company breaks:",
            to_markdown(largest),
        ]
    )


def last_trade_section(config: DataConfig, built: Built) -> str:
    """Show how long companies are silent before the data ends. This is not a judgement."""
    companies = built.stocks.filter(pl.col("security_type") == "company")
    silent = pl.col("silent_days_at_end")
    groups = (
        companies.with_columns(
            pl.when(silent == 0)
            .then(pl.lit("0 (traded on the last day)"))
            .when(silent <= 5)
            .then(pl.lit("1 to 5"))
            .when(silent <= 60)
            .then(pl.lit("6 to 60"))
            .otherwise(pl.lit("more than 60"))
            .alias("silent trading days")
        )
        .group_by("silent trading days")
        .len("companies")
        .sort("silent trading days")
    )
    shared = (
        companies.filter(silent > 60)
        .sort("symbol")
        .group_by("last_traded_date")
        .agg(pl.len().alias("companies"), pl.col("symbol").str.join(", ").alias("symbols"))
        .sort(["companies", "last_traded_date"], descending=[True, False])
        .head(config.panel.shared_dates)
    )
    paused = (
        built.gaps.group_by("last_traded_date")
        .len("companies that came back")
        .sort(["companies that came back", "last_traded_date"], descending=[True, False])
        .head(config.panel.shared_dates)
    )
    return "\n\n".join(
        [
            to_markdown(groups),
            "Dates on which several companies had their last trade:",
            to_markdown(shared),
            f"Dates before a gap of more than {config.panel.long_gap_days} trading days:",
            to_markdown(paused),
        ]
    )


def small_tables(built: Built) -> tuple[str, str]:
    """Delivery by series, and weekly traders and long gaps by year."""
    delivery = (
        built.delivery.group_by("series")
        .agg(pl.col("trades").sum(), pl.col("missing").sum())
        .sort("series")
    )
    weekly = built.weekly.group_by("year").len("weekly traders")
    gaps = built.gaps.group_by("year").len("long gaps ended")
    both = (
        built.years.select("year", "company stocks")
        .join(weekly, on="year", how="left")
        .join(gaps, on="year", how="left")
        .fill_null(0)
        .sort("year")
    )
    return to_markdown(delivery), to_markdown(year_text(both))


def tiny_breaks_that_matter(config: DataConfig, rules: Definitions, built: Built) -> int:
    """Count tiny-price breaks in a stock that was dear enough to jump shortly before.

    A break can only leave out a jump whose first day comes before it, by at most the days a jump
    needs. On that first day the raw close must reach the price limit for small stocks.
    """
    breaks = built.breaks.filter(pl.col("is_company") & tiny(config)).select("stock_id", "day")
    pairs = breaks.join(built.dear_days, on="stock_id").filter(
        (pl.col("dear_day") < pl.col("day"))
        & (pl.col("day") - pl.col("dear_day") <= rules.periods.drop_last_days)
    )
    return pairs.select("stock_id", "day").unique().height


def leftover_steps(config: DataConfig, built: Built) -> pl.DataFrame:
    """List adjusted splits, bonuses and demergers after which a large step is still left."""
    size, limit = pl.col("step_left"), config.panel.leftover_ratio
    return (
        built.actions.filter(
            (pl.col("status") == "adjusted")
            & pl.col("type").is_in(["split", "bonus", "demerger"])
            & pl.col("stock_id").is_in(company_ids(built))
            & ((size >= limit) | (size <= 1 / limit))
        )
        .select("symbol", "effective_date", "type", "factor_change", size.round(3))
        .unique()
        .sort("effective_date", "symbol", "type")
    )


def company_ids(built: Built) -> list[str]:
    """The stock_id of every company."""
    return built.stocks.filter(pl.col("security_type") == "company")["stock_id"].to_list()


def facts(config: DataConfig, rules: Definitions, built: Built) -> dict[str, int | str]:
    """The numbers used in the list of problems."""
    companies = built.stocks.filter(pl.col("security_type") == "company")
    company_breaks = built.breaks.filter(pl.col("is_company"))
    other = company_breaks.filter(~tiny(config)).join(
        built.gaps.select("stock_id", "date"), on=["stock_id", "date"], how="semi"
    )
    silent = companies.filter(pl.col("silent_days_at_end") > 60)
    shared = silent.group_by("last_traded_date").len("n").sort(["n", "last_traded_date"])
    top = shared.row(-1, named=True) if shared.height else {"n": 0, "last_traded_date": "[X]"}
    paused = built.gaps.filter(pl.col("last_traded_date") == top["last_traded_date"]).height
    actions = built.actions
    mine = actions.filter(pl.col("stock_id").is_in(company_ids(built)))
    years = {row["year"]: row for row in built.years.to_dicts()}
    big_dividends = mine.filter(
        (pl.col("type") == "dividend") & (pl.col("factor_change") < 0.95)
    ).join(
        mine.filter(pl.col("type").is_in(BIG_ACTIONS)),
        on=["stock_id", "effective_date"],
        how="anti",
    )
    return {
        "silent": silent.height,
        "mergers": actions.filter(pl.col("type") == "merger").height,
        "top_date": str(top["last_traded_date"]),
        "top_gone": top["n"],
        "top_paused": paused,
        "added_2013": years.get(2013, {}).get("company added rows", 0),
        "added_2012": years.get(2012, {}).get("company added rows", 0),
        "added_2014": years.get(2014, {}).get("company added rows", 0),
        "breaks": company_breaks.height,
        "tiny": company_breaks.filter(tiny(config)).height,
        "tiny_stocks": company_breaks.filter(tiny(config))["stock_id"].n_unique(),
        "tiny_matter": tiny_breaks_that_matter(config, rules, built),
        "after_gap": other.height,
        "cut": companies["later_stock_id"].count(),
        "cut_silent": silent["later_stock_id"].count(),
        "rights": mine.filter(pl.col("type") == "rights").height,
        "big_dividends": big_dividends.select("stock_id", "effective_date").unique().height,
        "leftover": leftover_steps(config, built).height,
        "conflicts": actions.filter(pl.col("matched_by") == "conflict").height,
        "no_company_days": built.overview.calendar.filter(~pl.col("company_session")).height,
        "missing_delivery": int(built.delivery["missing"].sum()),
        "restricted": int(
            built.delivery.filter(pl.col("series").is_in(["BE", "BZ"]))["missing"].sum()
        ),
        "bz_early": built.delivery.filter(
            (pl.col("series") == "BZ") & (pl.col("year") <= 2013)
        ).height,
    }


def problem_list(config: DataConfig, rules: Definitions, built: Built) -> str:
    """The problems found, worst first, and what each could do to the results."""
    f = facts(config, rules, built)
    other = int(f["breaks"]) - int(f["tiny"])
    problems = [
        (
            "Silence is not failure, and the data does not say which it is",
            f"{f['silent']:,} companies made their last trade more than 60 trading days before the "
            f"end. The reason is not in the data. Only {f['mergers']} merger actions exist, so a "
            "bank that merged into another looks the same as a company that collapsed.",
            "The stopped-trading rule would count mergers as bad endings. Rates could be too high.",
        ),
        (
            "Some companies are cut in two",
            f"{f['cut']} companies are followed later by a new stock with the same company code. "
            f"{f['cut_silent']} of them are among the {f['silent']:,} silent companies above. "
            "They changed symbol and ISIN together, or came back after more than "
            f"{rules.identity.max_gap_calendar_days} calendar days, so the approved rule does not "
            "link them. The same code is strong evidence of the same company, not proof.",
            "The first half looks like a stock that stopped trading. Rates could be too high. The "
            "second half must build up its history again.",
        ),
        (
            "Many companies vanish on the same day",
            f"On {f['top_date']}, {f['top_gone']} companies had their last trade and "
            f"{f['top_paused']} more began a long gap. So many on one day points to a change in "
            "the market or in the source, not to separate failures. The cause is not proven.",
            "They could be counted as holders who could not sell. Rates could be too high.",
        ),
        (
            "Small companies have many missing days from April 2013 to early 2014",
            f"Companies have {f['added_2013']:,} added no-trade rows in 2013, against "
            f"{f['added_2012']:,} in 2012 and {f['added_2014']:,} in 2014. The data does not say "
            "if these stocks did not trade or if the source left rows out.",
            "Days that look impossible to sell on may only be missing. Trapped cases in this "
            "period could be too high.",
        ),
        (
            "Series BZ is missing before July 2014",
            "BZ holds companies that broke listing rules. The files have "
            f"{'no' if f['bz_early'] == 0 else 'some'} BZ rows for 2012 and 2013.",
            "A stock moved to BZ looks silent in the early years although it may have traded.",
        ),
        (
            "Large price steps without an adjustment",
            f"Apart from tiny prices, {other} company breaks remain. {f['after_gap']} of them come "
            f"after more than {config.panel.long_gap_days} trading days without a trade, so they "
            "can be real moves. The others include share consolidations and rights issues with no "
            f"adjustment. All {f['rights']} rights issues of companies are unadjusted.",
            "A consolidation would look like a huge jump and a rights issue like a crash. The "
            "rules leave these windows out. Steps under 1.5 times are not caught.",
        ),
        (
            "An adjustment can be made and still be wrong",
            f"{f['leftover']} adjusted splits, bonuses or demergers still leave a step of "
            f"{config.panel.leftover_ratio} times or more. 'Adjusted' only means that the "
            "publisher applied the filed ratio. They are listed under Corporate actions.",
            "Steps of 1.5 times are caught as price breaks. Smaller ones are not, and would look "
            "like real moves.",
        ),
        (
            "Price limits after a large dividend",
            f"On {f['big_dividends']} company ex-dates a dividend moved the price by more than 5%. "
            "The approved rule marks the limit unknown only for splits, bonuses, demergers and "
            "rights issues.",
            "The exchange's previous close is the old price there, so a normal day could look "
            "locked.",
        ),
        (
            "Delivery data is missing for whole series, not at random",
            f"{f['missing_delivery']:,} trades have no delivery value, and {f['restricted']:,} of "
            "them are in series BE or BZ.",
            "'Missing' gives away that a stock is restricted. A model must not treat it as noise.",
        ),
        (
            "Some sessions are not normal days",
            f"In {f['no_company_days']} session(s) no company traded at all. Others were short or "
            "on a weekend. They stay in the calendar.",
            "Each one uses up a day of a 60-day window. A session without companies adds a "
            "no-trade row for every company.",
        ),
        (
            "Most price breaks are tiny prices, and do no harm",
            f"{f['tiny']:,} of {f['breaks']:,} company breaks follow a close of Rs "
            f"{config.panel.tiny_price} or less, in {f['tiny_stocks']} stocks. One price step of "
            "5 paise is half of a price of 10 paise. These are real trades, not errors.",
            f"In {f['tiny_matter']} of them the stock closed at Rs "
            f"{rules.small_stock.min_raw_close:g} or more in the "
            f"{rules.periods.drop_last_days} trading days before. Only those could leave out a "
            "jump, because cheaper stocks cannot jump under the rules.",
        ),
        (
            "A few actions are filed under the wrong company",
            f"In {f['conflicts']} actions the ISIN and the symbol point to two different "
            "companies. The symbol was used.",
            "Nothing so far: they are dividends, which create no event.",
        ),
    ]
    return "\n\n".join(
        f"### {number}. {title}\n\n**Found.** {found}\n\n**What it could do.** {effect}"
        for number, (title, found, effect) in enumerate(problems, start=1)
    )


def build_report(
    config: DataConfig,
    rules: Definitions,
    built: Built,
    checks: pl.DataFrame,
    raw_dir: Path,
    resources: str,
) -> str:
    """Write the whole report as Markdown."""
    summary = checks.group_by("check", maintain_order=True).agg(pl.col("problems").sum())
    delivery, weekly = small_tables(built)
    lists = int(built.years["rows without a valid top-500 list"].sum())
    calendar = built.overview.calendar
    bad = {name: int(built.odd_prices[name].sum()) for name in built.odd_prices.columns[1:]}
    sections: list[tuple[str, str]] = [
        ("Problems found, worst first", problem_list(config, rules, built)),
        ("Size by year", to_markdown(year_text(built.years))),
        (
            "Checks against the source files",
            "Every number should be 0.\n\n" + to_markdown(summary) + "\n\nOdd prices in real "
            "trades:\n\n"
            + to_markdown(pl.DataFrame({"check": list(bad), "rows": list(bad.values())})),
        ),
        ("Raw against adjusted prices", raw_section(config, raw_dir)),
        ("Stock identity", identity_section(built)),
        ("Kinds of security", type_section(built)),
        (
            "Calendar",
            f"{calendar.height:,} sessions from {show(calendar['date'].min())} to "
            f"{show(calendar['date'].max())}. These are unusual. None was removed.\n\n"
            + session_section(built),
        ),
        ("Corporate actions", action_section(config, built)),
        ("Price breaks", break_section(config, built)),
        (
            "Top-500 list",
            f"Rows on days without a valid list: {lists:,}. The list also holds funds and DVRs, so "
            "it has fewer than 500 companies.",
        ),
        ("Delivery", "Missing values stay empty.\n\n" + delivery),
        ("Last trade", last_trade_section(config, built)),
        (
            "Weekly trading and long gaps",
            f"A weekly trader here has at least {config.profile.weekly_min_weeks} gaps of 5 to 9 "
            "calendar days in the year. This is a data finding. It is not the study's weekly "
            "rule.\n\n" + weekly,
        ),
        ("Time and memory", resources),
    ]
    head = (
        "# Phase 2 data quality report\n\nMade by `uv run exitrisk panel`. Do not edit by hand. "
        f"Source: `{config.repo_id}` at `{config.revision}`.\n\nThese are counts about the data. "
        "No jump, locked day, crash, trapped case, exit gap or rate was calculated."
    )
    return head + "".join(f"\n\n## {title}\n\n{text}" for title, text in sections) + "\n"


def write_manual_check(rows: pl.DataFrame, path: Path) -> str:
    """Write the file for the owner, but never overwrite their notes."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rows.write_csv(line_terminator="\n").encode())
        return f"wrote {path.as_posix()}"
    given = [name for name in rows.columns if not name.startswith("my_")]
    saved = pl.read_csv(path, infer_schema=False).select(given)
    fresh = pl.read_csv(rows.write_csv().encode(), infer_schema=False).select(given)
    if not saved.equals(fresh):
        return f"WARNING: {path.as_posix()} has other rows than this build. It was not changed."
    return f"kept {path.as_posix()}, which may hold your notes"


def panel(
    raw_dir: Annotated[Path, typer.Option(help="Folder with the downloaded files.")] = Path(
        "data/raw"
    ),
    out_dir: Annotated[Path, typer.Option(help="Folder for the clean data.")] = Path(
        "data/processed"
    ),
) -> None:
    """Build the clean dataset, check it and write the quality report."""
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    clock: Callable[[], float] = time.perf_counter
    start = clock()
    build_panel(config, rules, raw_dir, out_dir)
    seconds, peak = clock() - start, peak_memory_bytes()
    checks = check_panel(config, raw_dir, out_dir)
    failed = checks.filter(pl.col("problems") > 0)
    if failed.height:
        typer.echo(to_markdown(failed))
        raise typer.Exit(1)
    memory = "[X] (measured on Windows only)" if peak is None else f"about {peak / 1e9:.1f} GB"
    resources = f"The build used {memory} of memory at most. It works through one year at a time."
    built = gather(config, rules, raw_dir, out_dir)
    report = build_report(config, rules, built, checks, raw_dir, resources)
    REPORT_PATH.write_text(report, encoding="utf-8", newline="\n")
    typer.echo(f"built {int(built.years['rows'].sum()):,} rows in {seconds:.0f} seconds")
    typer.echo(f"all {checks['check'].n_unique()} checks passed for {built.years.height} years")
    typer.echo(f"wrote {REPORT_PATH.as_posix()}")
    typer.echo(write_manual_check(manual_check_rows(config, out_dir), MANUAL_PATH))
