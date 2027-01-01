"""The `outcomes` command: what happened after the jumps, checked and written as a report.

It uses train and tune only, and works from a copy of the data that ends with 2021. The plan is in
docs/analysis_plan_phase4.md and was committed before the first real run.
"""

import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.provenance import committed_version, first_run, git
from exitrisk.config import DEFINITIONS_PATH, Definitions, load_definitions
from exitrisk.evaluate.resample import Resampling
from exitrisk.evaluate.runs import sensitivity_runs
from exitrisk.ingest.download import (
    AddedLaterSettings,
    OutcomeCheckSettings,
    load_data_config,
)
from exitrisk.ingest.markdown import to_markdown
from exitrisk.jumps.build import SEALED, test_start
from exitrisk.outcomes.build import (
    OpenData,
    Study,
    check_saved_list,
    copy_open_part,
    jump_list,
    last_date_used,
    load_open,
    run_study,
    save_windows,
)
from exitrisk.proofs.cases import pick_cases, write_cases
from exitrisk.proofs.outcome_agreement import Agreement, compare_windows, match_keys
from exitrisk.proofs.range_check import RangeResult, check_ranges
from exitrisk.proofs.second_outcomes import Key, read, second_result
from exitrisk.reporting.added_later import added_results
from exitrisk.reporting.jumps import hashes
from exitrisk.reporting.outcome_charts import write_charts
from exitrisk.reporting.outcome_results import FEW, PERIODS, View, all_results

CONFIG_PATH = Path("config/data.yaml")
PLAN = Path("docs/analysis_plan_phase4.md")
REPORT = Path("reports/phase4_outcomes.md")
NUMBERS = Path("reports/phase4_results.json")
ADDED_NUMBERS = Path("reports/phase4_added_later.json")
CHARTS = Path("reports/phase4_charts")
CASES = Path("reports/phase4_cases")
MANUAL = Path("reports/phase4_manual_check.csv")
FIRST_RUN = Path("reports/phase4_first_run.json")
FIRST_NUMBERS = Path("reports/phase4_first_run/phase4_results.json")
RESULTS, ADDED = "results.json", "added_later.json"
CRASH_WORDS = {
    "higher after jumps": "**Crashes were more common after jumps** than in similar stocks",
    "lower after jumps": "**Crashes were less common after jumps** than in similar stocks",
    "no clear difference": "**We found no clear difference** in crashes between jumps and similar "
    "stocks",
    FEW: "**There are too few cases to judge** crashes after jumps",
}


TUNE_NOTE = (
    "**Tune has only 7 quarters, so its ranges are too narrow.** On made-up data such a range "
    "holds "
    "the truth clearly less often than 95%. We use tune for the direction only, as the plan says."
)


class PlanError(RuntimeError):
    """The plan must be committed before the first run, and stay as it was."""


@dataclass(frozen=True)
class Checks:
    """Everything that was tested, next to the results."""

    commit: str
    first: dict[str, str]
    plan: dict[str, str]
    jumps: Agreement
    matches: Agreement
    second: dict[str, dict[str, float]]
    builds: dict[str, bool]
    ranges: list[RangeResult]
    last_date: date
    sealed_from: date
    sealed_copied: bool
    fewer_quarters: dict[int, list[RangeResult]]


def plan_commit(path: Path | None = None) -> dict[str, str]:
    """Commit and time of a plan. It must be in Git without open changes."""
    plan = (path or PLAN).as_posix()
    if git("status", "--porcelain", "--", plan):
        raise PlanError(f"{plan} has changes that are not committed")
    found = git("log", "-1", "--format=%H %cI", "--", plan)
    if not found:
        raise PlanError(f"{plan} is not in Git")
    commit, when = found.split()
    return {"commit": commit, "committed": when}


def plan_came_first(plan: dict[str, str], first: dict[str, str]) -> bool:
    """True if the last change of the plan is older than the first real run."""
    written = datetime.fromisoformat(plan["committed"])
    return written <= datetime.fromisoformat(first["started_utc"])


def pct(value: float | None, digits: int = 1) -> str:
    """A share as a percentage. A missing one is [X]."""
    return "[X]" if value is None else f"{value:.{digits}%}"


def points(value: float | None) -> str:
    """A difference of two shares, in percentage points."""
    return "[X]" if value is None else f"{value * 100:+.1f}"


def span(ends: list[float] | None, signed: bool = False) -> str:
    """A range as text."""
    if ends is None:
        return "[X]"
    return " to ".join(points(end) if signed else pct(end) for end in ends)


def rows_table(rows: Sequence[Mapping[str, object]]) -> str:
    """Write rows of text and whole numbers."""
    return to_markdown(pl.DataFrame(rows, infer_schema_length=None, strict=False))


def compare_line(name: str, c: dict[str, Any], few: int, ranges: bool = True) -> dict[str, object]:
    """One line of a table of jumps against matches.

    As in the plan, fewer than `few` jumps or `few` bad endings give counts only.
    """
    judge = c["jumps"] >= few and c["bad"] >= few
    shown = judge and ranges
    return {
        "": name,
        "jumps compared": c["jumps"],
        "bad": round(c["bad"]),
        "rate after jumps": pct(c["rate"]) if judge else FEW,
        "95% range": span(c["rate_range"]) if shown else "",
        "rate of matches": pct(c["match_rate"]) if judge else "",
        "difference, points": points(c["difference"]) if judge else "",
        "95% range ": span(c["difference_range"], signed=True) if shown else "",
    }


def judged_table(found: dict[str, Any], few: int) -> str:
    """Train, tune and together."""
    names = {"together": "**together**", "train": "train", "tune": "tune"}
    return rows_table(
        [compare_line(names[n], found[n], few) for n in ("train", "tune", "together")]
    )


def main_sentence(r: dict[str, Any]) -> str:
    """The main result in one sentence."""
    c = r["main"]["together"]
    return (
        f"{CRASH_WORDS[r['main']['verdict']]}: {pct(c['rate'])} against {pct(c['match_rate'])}. "
        f"The difference is {points(c['difference'])} points, with a 95% range of "
        f"{span(c['difference_range'], signed=True)} points."
    )


def summary(r: dict[str, Any], a: dict[str, Any]) -> str:
    """One page in simple words."""
    main, train, tune = (r["main"][name] for name in ("together", "train", "tune"))
    trapped, swings, fakes = r["trapped"], r["swings"]["crash"], r["fakes"]
    end, rise = r["winners"]["return_at_end"], r["winners"]["highest_rise"]
    alike, below = a["rise_swings"]["crash"], a["below_entry"]
    own_word = "" if fakes["biased"] else "So the calculation adds no difference of its own. "
    warning = (
        "**WARNING: ordinary stocks that were treated as jumps also show a difference. Our "
        "comparison is biased, and the main result cannot be trusted as it stands.**\n\n"
        if fakes["biased"]
        else ""
    )
    return warning + "\n\n".join(
        [
            main_sentence(r),
            "- **What was compared:** "
            f"{main['jumps']:,} jumps, and {main['matches']:,} times a similar stock that did "
            "not jump "
            f"on the same day. They come from {a['matched_stocks']:,} different stocks. Each "
            "window starts when somebody could really buy, and lasts 60 trading "
            "days. A crash is a close 40% or more below the entry price\n"
            f"- **Both periods:** train {points(train['difference'])} points, tune "
            f"{points(tune['difference'])} points\n"
            "- **Is it only because jumpy stocks move more?** With matches whose "
            "daily swings *before the rise* were alike, the difference is "
            f"{points(swings['together']['difference'])} points, range "
            f"{span(swings['together']['difference_range'], signed=True)}: "
            f"{swings['verdict']}. With matches that also swung as much *during* the rise it is "
            f"{points(alike['together']['difference'])} points, range "
            f"{span(alike['together']['difference_range'], signed=True)}. That second check was "
            "added after the results were seen. See part 14\n"
            f"- **Ordinary stocks treated as jumps** show {points(fakes['average_crash'])} "
            f"points on average over {len(fakes['sets'])} tries. {own_word}This cannot show that "
            "the two kinds of stocks are alike\n"
            f"- **Trapped for 3 days or more,** main group: {pct(trapped['together']['rate'])} "
            f"after jumps against {pct(trapped['together']['match_rate'])}: {trapped['verdict']}. "
            f"Trapped does not always mean a loss: in {below['not_below_entry']:,} of "
            f"{below['trapped']:,} cases the price was not below entry at that moment\n"
            "- **Heavy activity** on the way up: "
            f"{r['heavy_crash']['verdict']} in crashes, and "
            f"{r['heavy_trapped']['verdict']} in trapped cases\n"
            f"- **The other side:** {pct(r['winners']['higher']['together']['rate'])} of the jumps "
            "stood more than 5% above entry after 60 days. The middle jump stood at "
            f"{pct(end['median'])}, and its highest close on the way was {pct(rise['median'])} "
            "from entry",
            "**What this does not show**",
            "- It does not show that a jump *causes* a crash. Stocks that jump differ in many ways "
            "from those that do not\n"
            "- It does not show that anybody manipulated a stock\n"
            "- It is not a forecast. It describes 2012 to 2021. The years from 2022 on are still "
            "sealed\n"
            f"- The {main['jumps']:,} jumps are not {main['jumps']:,} separate pieces of evidence. "
            f"They come in waves, in {r['quarters']} quarters",
        ]
    )


def path_section(r: dict[str, Any]) -> str:
    """From the list of jumps to the jumps in the main result."""
    names = {
        "jumps": "jumps in the list",
        "not_enterable": "- could not be bought within 5 days",
        "incomplete": "- window runs past the end of the data",
        "corporate_action": "- demerger, rights issue or merger",
        "price_break": "- price break or doubtful day",
        "in_main_rates": "**in the main rates**",
        "no_match": "- had no match",
        "no_usable_match": "- no match left that can be used",
        "compared": "**compared with their matches**",
    }
    path = r["path"]
    rows = [
        {"": text, **{name: path[name][key] for name in (*PERIODS, "together")}}
        for key, text in names.items()
    ]
    whole, m = path["together"], r["match_path"]
    return "\n\n".join(
        [
            f"{r['dropped_at_period_end']:,} more jumps fell into the last 95 trading days of a "
            "period. They were dropped before this table starts.",
            rows_table(rows),
            f"- of the jumps that could not be bought, {whole['not_enterable_and_silent']:,} were "
            f"silent from then on, and {r['stops']['never_enterable_and_stopped']:,} of these "
            "count as stopped\n"
            f"- of the jumps left out for a corporate action, "
            f"{whole['corporate_action_with_demerger']:,} had a demerger\n"
            f"- {r['overlapping_windows']:,} windows in the main rates overlap an earlier window "
            "of the same stock",
            f"**Matches.** There are {m['matches']:,}. {m['jump_left_out']:,} belong to a jump "
            f"that is left out. Of the others, {m['not_enterable']:,} could not be bought, "
            f"{m['incomplete']:,} were incomplete, {m['corporate_action']:,} had a corporate "
            f"action, {m['price_break']:,} a price break, and {m['used']:,} are used. No match is "
            "replaced.",
        ]
    )


def rate_of(bad: float, jumps: float, rate: float | None, few: int) -> str:
    """Counts and a rate. With few jumps there are only the counts."""
    return f"{bad:,.0f} of {jumps:,.0f}: {pct(rate) if jumps >= few else FEW}"


def two_rates_rows(found: dict[str, Any], yes: str, no: str, few: int) -> str:
    """Two kinds of jumps next to each other."""
    rows = []
    for name in ("train", "tune", "together"):
        line = found[name]
        first, second = line["with_jumps"] >= few, line["without_jumps"] >= few
        both = first and second
        rows.append(
            {
                "": name,
                yes: rate_of(line["with_bad"], line["with_jumps"], line["with_rate"], few),
                "95% range": span(line["with_range"]) if first else "",
                no: rate_of(line["without_bad"], line["without_jumps"], line["without_rate"], few),
                "95% range ": span(line["without_range"]) if second else "",
                "difference, points": points(line["difference"]) if both else "",
                "95% range  ": span(line["difference_range"], signed=True) if both else "",
            }
        )
    return rows_table(rows) + f"\n\nVerdict for the first column: **{found['verdict']}**."


def second_results(r: dict[str, Any], few: int) -> str:
    """Trapped, pattern, activity, exit gaps and stops."""
    counts, pattern, stops = r["trapped_counts"], r["pattern"], r["stops"]
    cheap, earlier, main = counts["cheap"], counts["earlier"], counts["main"]["jumps"]
    exit_rows = [
        {
            "": f"{group}, {side}",
            "windows": e["windows"],
            "fell 10%, so decides to sell": e["decided"],
            "could sell": e["sold"],
            "on the next day": e["sold_next_day"],
            "no exit in the window": e["no_exit"],
            "of these decided on its last day": e["no_exit_on_last_day"],
            "middle gap": pct(e["median_gap"]),
            "95% range": span(e["median_range"]),
            "worst gap": pct(e["worst_gap"]),
            "gaps worse than -10%": f"{e['bad_gaps']:,}, {pct(e['bad_share'])}",
            "longest wait, days": e["longest_wait"],
        }
        for group in ("main", "cheap")
        for side, e in r["exit"][group].items()
    ]
    stop_rows = [
        {
            "": side,
            "windows": s["windows"],
            "stopped": s["stopped"],
            "of these on a mass-stop day": s["mass_stop"],
            "stopped and crashed before": s["stopped_and_crashed"],
            "came back later": s["came_back_later"],
            "still open at the end of 2021": s["still_open"],
        }
        for side, s in (("jumps", stops["jumps"]), ("matches", stops["matches"]))
    ]
    pattern_rows = [
        {
            "": name,
            "main jumps": line["jumps_in_group"],
            "heavy activity": line["heavy_jumps"],
            "with the pattern": line["pattern"],
            "share": pct(line["pattern_share"]) if line["jumps_in_group"] >= few else FEW,
            "95% range": span(line["range"]) if line["jumps_in_group"] >= few else "",
            "share with weekly windows": pct(line["pattern_share_with_weekly"]),
        }
        for name, line in (
            ("train", pattern["train"]),
            ("tune", pattern["tune"]),
            ("**together**", pattern["together"]),
            ("without late jumps", pattern["versions"]["without_late_jumps"]),
            ("without cheap locked days", pattern["versions"]["without_cheap_locks"]),
            ("all excluded put back", pattern["versions"]["with_all_excluded"]),
        )
    ]
    early_exit = r["exit_earlier_counts"]
    whole = r["trapped"]["together"]
    unmatched, unmatched_bad = whole["all_jumps"] - whole["jumps"], whole["all_bad"] - whole["bad"]
    return "\n\n".join(
        [
            "### Trapped, main group",
            "Jumps from July 2014 on, at Rs 10 or more, without weekly windows. Trapped means 3 or "
            "more days in a row locked at the lower limit or without a trade, at least one of them "
            "locked.",
            judged_table(r["trapped"], few),
            f"Verdict: **{r['trapped']['verdict']}**. {TUNE_NOTE}",
            f"**Two counts.** {r['trapped']['together']['all_bad']:,.0f} of all "
            f"{r['trapped']['together']['all_jumps']:,} main jumps were trapped: "
            f"{pct(r['trapped']['together']['all_rate'])}. The table leaves out the "
            f"{unmatched:,} jumps without a usable match. {unmatched_bad:,.0f} of those were "
            "trapped.",
            "**Trapped is a word for blocked days, not for a loss.** A stock can double after "
            "entry and then be locked for 3 days. See part 14.",
            f"Of the {main['trapped']:,} trapped jumps, "
            f"{main['only_through_silent_tail']:,} depend on silence after the last trade, and "
            f"{main['only_through_cheap_locked_days']:,} on locked days under Rs 10. "
            f"{main['only_no_trade_runs']:,} more jumps had 3 or more days without a trade but no "
            "locked day. They do not count as trapped.",
            "### Trapped, cheap group",
            "Under Rs 10 almost any one-price day looks locked. So this stands apart and is never "
            "added to the main group.",
            judged_table(r["trapped_cheap"], few),
            f"Verdict: **{r['trapped_cheap']['verdict']}**. Of {cheap['jumps']['trapped']:,} "
            f"trapped jumps, {cheap['jumps']['only_through_cheap_locked_days']:,} depend on "
            "locked days under Rs 10.",
            "### Trapped, earlier group: counts only",
            "Jumps before July 2014 hold every price, and some trading is missing in the data. So "
            "there is no rate.",
            rows_table(
                [
                    {
                        "": side,
                        "windows without weekly ones": c["windows"] - c["weekly_windows"],
                        "trapped": c["trapped"],
                        "weekly windows": c["weekly_windows"],
                        "decides to sell": early_exit[side]["decided"],
                        "no exit in the window": early_exit[side]["no_exit"],
                    }
                    for side, c in earlier.items()
                ]
            ),
            "### Pump-and-dump-like pattern, main group",
            "A jump with heavy activity that then crashed or trapped its holders. **It describes "
            "prices. It never means that a stock was manipulated.**",
            rows_table(pattern_rows),
            f"Judgement: {pattern['verdict']}. Apart from the main group, the pattern was seen in "
            f"{pattern['count_cheap']:,} cheap and {pattern['count_earlier']:,} earlier jumps.",
            "### With and without heavy activity",
            "Crash, all jumps in the main rates:",
            two_rates_rows(r["heavy_crash"], "heavy activity", "no heavy activity", few),
            "Crash, main group only. The plan does not name this table. It was written before "
            "the first "
            "run:",
            two_rates_rows(r["heavy_main_crash"], "heavy activity", "no heavy activity", few),
            "Trapped, main group:",
            two_rates_rows(r["heavy_trapped"], "heavy activity", "no heavy activity", few),
            "### Do trapped cases go with crashes? Main group",
            two_rates_rows(
                r["trapped_by_crash"], "trapped among crashes", "trapped among others", few
            ),
            "### Exit gap",
            "Somebody decides to sell at the first close 10% or more below entry. The gap compares "
            "the first later day on which a sale was possible with the price of the decision.",
            rows_table(exit_rows),
            "### Stocks that stopped trading",
            "We do not know why a stock stopped. These labels were worked out as if the data ended "
            "on 2021-12-31, so some are still open.",
            rows_table(stop_rows),
            "Stopped, jumps against matches:",
            rows_table(
                [
                    compare_line("all stops", stops["rate"]["together"], few),
                    compare_line(
                        "without mass stops", stops["rate_without_mass_stops"]["together"], few
                    ),
                ]
            ),
            f"Verdict: **{stops['rate']['verdict']}**, and without mass stops "
            f"**{stops['rate_without_mass_stops']['verdict']}**.",
        ]
    )


def breakdown_section(r: dict[str, Any], few: int) -> str:
    """Descriptions by year, price, rise, activity and group."""
    titles = {
        "year": "year of the jump",
        "price": "price on the jump day",
        "rise": "the stock's own rise in 30 days",
        "activity": "activity",
        "group": "result group",
    }
    parts = [
        "**These are descriptions, not proof.** With so many lines, some look special by luck. "
        f"Lines with fewer than {few} jumps or {few} bad endings are {FEW}, as the plan says. The "
        "tables by year show no ranges: a year has 4 quarters, and ranges from so few do not hold "
        "what they promise. The group `earlier` has only 9 quarters, so its range is rough."
    ]
    for outcome, word in (("crash", "Crash"), ("trapped", "Trapped, main group,")):
        for name, title in titles.items():
            rows = r["breakdowns"].get(f"{outcome}_by_{name}")
            if rows:
                lines = [
                    compare_line(row["name"], row, few, ranges=name != "year")
                    for row in rows
                    if row["all_jumps"]
                ]
                parts += [f"### {word} by {title}", rows_table(lines)]
    return "\n\n".join(parts)


def direction(c: dict[str, Any], main: float | None) -> str:
    """Say if a version points the other way."""
    if c["difference"] is None or main is None:
        return "[X]"
    return "same" if (c["difference"] > 0) == (main > 0) else "**CHANGES**"


def variant_table(rows: list[dict[str, Any]], key: str, r: dict[str, Any], outcome: str) -> str:
    """Versions or runs, one line each, with the direction."""
    main = r["main" if outcome == "crash" else "trapped"]["together"]["difference"]
    lines = []
    for row in rows:
        if row["outcome"] != outcome:
            continue
        c = row["together"]
        lines.append(
            {
                key: str(row[key]).replace("_", " "),
                "jumps compared": c["jumps"],
                "rate after jumps": pct(c["rate"]),
                "rate of matches": pct(c["match_rate"]),
                "difference, points": points(c["difference"]),
                "95% range": span(c["difference_range"], signed=True),
                "train": points(row["train"]["difference"]),
                "tune": points(row["tune"]["difference"]),
                "verdict": row["verdict"],
                "direction": direction(c, main),
            }
        )
    return rows_table(lines)


def winners_section(r: dict[str, Any], few: int) -> str:
    """The other side: what went up."""
    w = r["winners"]
    shares = [
        compare_line(name.replace("_", " "), w[name]["together"], few)
        for name in ("higher", "about_the_same", "lower")
    ]
    for line in shares:
        line["jumps"] = line.pop("bad")
    moves = [
        {
            "": text,
            "middle jump": pct(w[key]["median"]),
            "95% range": span(w[key]["median_range"]),
            "middle match": pct(w[key]["match_median"]),
            "95% range ": span(w[key]["match_median_range"]),
            "jump minus its own matches, middle, points": points(w[key]["median_gap"]),
            "95% range  ": span(w[key]["median_gap_range"], signed=True),
            "average jump": pct(w[key]["mean"]),
            "average match": pct(w[key]["match_mean"]),
            "largest jump": pct(w[key]["largest"], 0),
        }
        for key, text in (
            ("return_at_end", "return after 60 days"),
            ("highest_rise", "highest close on the way"),
        )
    ]
    return "\n\n".join(
        [
            "Against the entry price, 60 trading days later. Higher means more than 5% up, lower "
            "more than 5% down.",
            rows_table(shares),
            rows_table(moves),
            f"Middle return after 60 days: train {pct(w['return_at_end']['by_period']['train'])}, "
            f"tune {pct(w['return_at_end']['by_period']['tune'])}. An average can be far above the "
            "middle, because a few stocks rise very much. If a stock stopped trading, its last "
            "price is used, which can look better than it was.",
        ]
    )


def robust_section(r: dict[str, Any], few: int) -> str:
    """Fake jumps, similar swings, leaving out years, and other ways to draw."""
    f, s, out, w = r["fakes"], r["swings"], r["leave_out"], r["waited"]
    first, low, high = f["sets"][0], out["lowest_without_month"], out["highest_without_month"]
    jump = r["matches_that_jump"]
    years = [
        *(compare_line(row["name"], row, few) for row in out["years"]),
    ]
    word = "**biased**" if f["biased"] else "not biased by the line in the plan"
    return "\n\n".join(
        [
            "### Fake jumps",
            "**What this can and cannot show.** It shows if our calculation makes up a difference. "
            "It cannot show if jump stocks differ from their matches in some other way, because "
            "fakes and matches come from the same pool.",
            f"For each used jump, one ordinary stock of the same day is treated as a jump. Done "
            f"{len(f['sets'])} times. The difference should be near zero. Our comparison is "
            f"{word}.",
            rows_table(
                [
                    compare_line("crash, first set", first["crash"], few),
                    compare_line("trapped, first set, main group", first["trapped"], few),
                ]
            ),
            f"- average crash difference over all sets: {points(f['average_crash'])} points. "
            f"{f['ranges_off_crash']} of {len(f['sets'])} ranges leave out zero\n"
            f"- average trapped difference: {points(f['average_trapped'])} points. "
            f"{f['ranges_off_trapped']} of {len(f['sets'])} ranges leave out zero\n"
            f"- middle 60-day return in the first set: "
            f"{pct(first['winners']['return_at_end']['median'])} for the fake jumps and "
            f"{pct(first['winners']['return_at_end']['match_median'])} for their matches",
            "### Similar swings before the rise",
            "**This planned check looks only at days before the rise.** Swings during the rise are "
            "another matter. See part 14.",
            "Only matches whose daily price swings before the rise were within 1.5 times of the "
            f"jump stock's. {s['similar']:,} of {s['matches']:,} matches pass.",
            "Crash:",
            judged_table(s["crash"], few),
            f"Verdict: **{s['crash']['verdict']}**.",
            "Trapped, main group:",
            judged_table(s["trapped"], few),
            f"Verdict: **{s['trapped']['verdict']}**.",
            "### Leaving out each year",
            rows_table(years),
            f"Leaving out one of the {out['months']} months in turn moves the difference only "
            f"between {points(low[1])} points (without {low[0]}) and {points(high[1])} points "
            f"(without {high[0]}).",
            "### Other ways to draw the range",
            rows_table(
                [
                    compare_line("by quarter, the main one", r["main"]["together"], few),
                    compare_line("by half-year", r["main_by_half_year"], few),
                    compare_line("by month", r["main_by_month"], few),
                    compare_line("by stock", r["main_by_stock"], few),
                ]
            ),
            "### Jumps that had to wait out the 61 days",
            f"{w['jumps']:,} jumps waited, and {w['used']:,} of them are in the main rates. Their "
            "rise had begun long before. Without them:",
            judged_table(w["crash_without"], few),
            f"Verdict: **{w['crash_without']['verdict']}**. For trapped, main group: "
            f"{points(w['trapped_without']['together']['difference'])} points, "
            f"**{w['trapped_without']['verdict']}**.",
            "### Matches that jump themselves",
            f"{jump['jumped']:,} of {jump['used']:,} used matches started a jump of their own "
            "inside their window. They stay in, because nobody could know that on the day.",
        ]
    )


def guess_rows(r: dict[str, Any], settings: OutcomeCheckSettings) -> list[dict[str, object]]:
    """Every guess with its result."""
    main, trapped = r["main"]["together"], r["trapped"]["together"]
    path, stops = r["path"]["together"], r["stops"]["jumps"]
    w = r["winners"]
    found: list[tuple[str, dict[str, tuple[float, float]], str, float | None, str]] = [
        ("crash rate of all jumps", settings.old_guesses, "crash_rate", main["all_rate"], "share"),
        (
            *("trapped rate of all main jumps", settings.old_guesses, "trapped_rate"),
            *(trapped["all_rate"], "share"),
        ),
        (
            *("jumps that cannot be bought", settings.old_guesses, "not_enterable_share"),
            *(path["not_enterable"] / max(path["jumps"], 1), "share"),
        ),
        (
            *("stocks that stop inside the window", settings.old_guesses, "stopped_rate"),
            *(stops["stopped"] / max(stops["windows"], 1), "share"),
        ),
        (
            *("crash rate of the matches", settings.old_guesses, "match_crash_rate"),
            *(main["match_rate"], "share"),
        ),
        (
            *("share with the pattern", settings.old_guesses, "pattern_share"),
            *(r["pattern"]["together"]["pattern_share"], "share"),
        ),
        (
            *("crash, jumps minus matches", settings.new_guesses, "crash_difference"),
            *(main["difference"], "points"),
        ),
        (
            *("the same with similar swings", settings.new_guesses, "swing_difference"),
            *(r["swings"]["crash"]["together"]["difference"], "points"),
        ),
        (
            *("fake jumps, average difference", settings.new_guesses, "fake_difference"),
            *(r["fakes"]["average_crash"], "points"),
        ),
        (
            *("trapped, jumps minus matches", settings.new_guesses, "trapped_difference"),
            *(trapped["difference"], "points"),
        ),
        (
            *("jumps that waited out the 61 days", settings.new_guesses, "waited_jumps"),
            *(r["waited"]["jumps"], "count"),
        ),
        (
            *("jumps higher after 60 days", settings.new_guesses, "jumps_higher"),
            *(w["higher"]["together"]["rate"], "share"),
        ),
        (
            *("matches higher after 60 days", settings.new_guesses, "matches_higher"),
            *(w["higher"]["together"]["match_rate"], "share"),
        ),
        (
            *("middle 60-day return of jumps", settings.new_guesses, "middle_return"),
            *(w["return_at_end"]["median"], "share"),
        ),
        (
            *("middle highest close of jumps", settings.new_guesses, "middle_rise"),
            *(w["highest_rise"]["median"], "share"),
        ),
        (
            *("trapped jumps in train, main group", settings.new_guesses, "trapped_train"),
            *(r["model"]["trapped"]["train_bad"], "count"),
        ),
        (
            *("crashed jumps in train", settings.new_guesses, "crashed_train"),
            *(r["model"]["crash"]["train_bad"], "count"),
        ),
        (
            *("stops still open, among used jumps", settings.new_guesses, "open_stops"),
            *(stops["still_open"], "count"),
        ),
    ]
    write: dict[str, Callable[[float | None], str]] = {
        "share": pct,
        "points": points,
        "count": lambda v: "[X]" if v is None else f"{v:,.0f}",
    }
    rows: list[dict[str, object]] = []
    for text, guesses, key, value, kind in found:
        low, high = guesses[key]
        word = "[X]"
        if value is not None:
            word = "right" if low <= value <= high else ("too high" if value < low else "too low")
        show = write[kind]
        rows.append(
            {
                "question": text,
                "guessed": "before the rules were locked"
                if guesses is settings.old_guesses
                else "in the plan",
                "guess": f"{show(low)} to {show(high)}",
                "result": show(value),
                "our guess was": word,
            }
        )
    return rows


def wrong_signs(r: dict[str, Any], settings: OutcomeCheckSettings) -> list[dict[str, object]]:
    """Everything that would have shown us wrong, as written before the results."""
    main, trapped, crash = r["main"]["together"], r["trapped"], r["main"]
    low_crash, low_trapped = (
        settings.old_guesses["crash_rate"][0],
        settings.old_guesses["trapped_rate"][0],
    )
    weekly = next(v for v in r["versions"] if v["version"] == "with_weekly_windows")["together"]
    linked = r["trapped_by_crash"]["together"]
    changed = [
        str(v["version"]).replace("_", " ")
        for v in r["versions"]
        if v["outcome"] == "crash" and "CHANGES" in direction(v["together"], main["difference"])
    ]
    years = [
        row["name"]
        for row in r["leave_out"]["years"]
        if row["difference_range"] is None
        or row["difference_range"][0] <= 0 <= row["difference_range"][1]
    ]
    heavy = r["heavy_crash"]["together"]["difference"]
    heavy_trapped = r["heavy_trapped"]["together"]["difference"]
    swing = r["swings"]["crash"]["together"]["difference_range"]

    heavy_off = (heavy or 0) <= 0 or (heavy_trapped or 0) <= 0
    supported = all(r[name]["verdict"] == "higher" for name in ("heavy_crash", "heavy_trapped"))

    def sign(text: str, rule: str, off: bool, value: str, more: str = "") -> dict[str, object]:
        return {
            "claim": text,
            "it is wrong if": rule,
            "we found": value,
            "sign went off": "**YES**" if off else f"no{more}",
        }

    return [
        sign(
            "crashes after jumps are common",
            f"the crash rate is under {low_crash:.0%}",
            (main["all_rate"] or 0) < low_crash,
            pct(main["all_rate"]),
        ),
        sign(
            "holders can get trapped",
            f"the trapped rate is under {low_trapped:.0%}, with and without weekly windows",
            max(trapped["together"]["all_rate"] or 0, weekly["all_rate"] or 0) < low_trapped,
            f"{pct(trapped['together']['all_rate'])}, with weekly {pct(weekly['all_rate'])}",
        ),
        sign(
            "trapped cases go with crashes",
            "the trapped rate is the same or lower among crashes",
            (linked["difference"] or 0) <= 0,
            f"{points(linked['difference'])} points",
        ),
        sign(
            "crashes are more common after jumps",
            "the range touches zero, or train and tune disagree",
            crash["verdict"] != "higher after jumps",
            f"{span(main['difference_range'], signed=True)} points",
        ),
        sign(
            "trapped cases are more common after jumps",
            "the range touches zero, or train and tune disagree",
            trapped["verdict"] != "higher after jumps",
            f"{span(trapped['together']['difference_range'], signed=True)} points",
        ),
        sign(
            "it is not only because jumpy stocks move more",
            "the range with similar swings touches zero",
            swing is None or swing[0] <= 0,
            f"{span(swing, signed=True)} points",
        ),
        sign(
            "it is not one lucky year",
            "leaving out one year moves the range onto zero",
            bool(years),
            ", ".join(years) or "no year does",
        ),
        sign(
            "the calculation adds no difference of its own",
            "fake jumps show a difference",
            r["fakes"]["biased"],
            f"{points(r['fakes']['average_crash'])} points on average",
        ),
        sign(
            "the answer is reliable",
            "it changes direction when jumps are put back",
            bool(changed),
            ", ".join(changed) or "no version does",
        ),
        sign(
            "heavy activity goes with bad endings",
            "the rate is the same or lower after heavy activity",
            heavy_off,
            f"crash {points(heavy)} "
            f"({span(r['heavy_crash']['together']['difference_range'], True)}), "
            f"trapped {points(heavy_trapped)} "
            f"({span(r['heavy_trapped']['together']['difference_range'], True)}) points",
            "" if supported else ". **But the claim is not supported:** the ranges hold zero",
        ),
    ]


def model_section(r: dict[str, Any], settings: OutcomeCheckSettings) -> str:
    """Enough bad cases for a model?"""
    need = settings.model_cases
    rows = [
        {
            "outcome": name,
            "bad in train": f"{line['train_bad']:,} of {line['train_jumps']:,}",
            "needed": need["train"],
            "bad in tune": f"{line['tune_bad']:,} of {line['tune_jumps']:,}",
            "needed ": need["tune"],
            "enough": "yes" if line["enough"] else "**no**, we describe it and build no model",
        }
        for name, line in r["model"].items()
    ]
    tight = [
        f"{name} in {period}"
        for name, line in r["model"].items()
        for period in PERIODS
        if line["enough"] and line[f"{period}_bad"] == need[period]
    ]
    warning = (
        f"\n\n**Only just enough:** {' and '.join(tight)} has exactly the number that the plan "
        "asks "
        "for. One case fewer, and the answer would be no."
        if tight
        else ""
    )
    return rows_table(rows) + warning


def gate_lines(
    r: dict[str, Any], c: Checks, settings: OutcomeCheckSettings
) -> list[tuple[str, bool]]:
    """Every condition of the gate that code can check. None is about a nice result."""
    path = r["path"]["together"]
    left = ("not_enterable", "incomplete", "corporate_action", "price_break")
    adds = path["jumps"] == path["in_main_rates"] + sum(path[name] for name in left)
    windows = c.jumps.windows + c.matches.windows
    close = all(second_agrees(r, c, name, settings) for name in ("main", "trapped"))
    least = min(line.held for line in c.ranges)
    return [
        (
            f"the plan (commit `{c.plan['commit'][:7]}`, {c.plan['committed']}) came before the "
            f"first run ({c.first['started_utc']}) and was not changed since",
            plan_came_first(c.plan, c.first),
        ),
        (f"all {path['jumps']:,} jumps are accounted for and the numbers add up", adds),
        (
            f"the second method agrees on all {windows:,} windows: "
            f"{c.jumps.total + c.matches.total} differences",
            c.jumps.total + c.matches.total == 0,
        ),
        ("the second method gives the same main and trapped result", close),
        (
            f"both builds give identical files: {', '.join(c.builds)}",
            bool(c.builds) and all(c.builds.values()),
        ),
        (
            f"the 95% range holds the truth in at least {settings.range_check.least:.0%} of "
            f"made-up histories: the lowest is {least:.1%}",
            least >= settings.range_check.least,
        ),
        (
            f"no sealed data was used: the last price is from {c.last_date}, and the sealed part "
            f"starts on {c.sealed_from}",
            c.last_date < c.sealed_from and not c.sealed_copied,
        ),
    ]


def second_agrees(r: dict[str, Any], c: Checks, name: str, settings: OutcomeCheckSettings) -> bool:
    """The same counts and rates, and ranges that differ only by the other dice."""
    own, other = r[name]["together"], c.second[name]
    if own["jumps"] != other["jumps"] or own["difference_range"] is None:
        return False
    exact = all(abs(own[key] - other[key]) < 1e-9 for key in ("rate", "match_rate", "difference"))
    gaps = zip(own["difference_range"], (other["low"], other["high"]), strict=True)
    return exact and all(abs(a - b) <= settings.second_range_gap for a, b in gaps)


def second_section(r: dict[str, Any], c: Checks) -> str:
    """The second program, answer by answer."""
    rows = [
        {
            "answer": name.replace("_", " "),
            "jumps compared": c.jumps.compared[name],
            "different": c.jumps.differences[name],
            "matches compared": c.matches.compared[name],
            "different ": c.matches.differences[name],
        }
        for name in c.jumps.compared
    ]
    results = [
        {
            "result": name,
            "project": f"{points(r[name]['together']['difference'])} "
            f"({span(r[name]['together']['difference_range'], signed=True)})",
            "second method": f"{points(c.second[name]['difference'])} "
            f"({points(c.second[name]['low'])} to {points(c.second[name]['high'])})",
            "jumps": int(c.second[name]["jumps"]),
        }
        for name in ("main", "trapped")
    ]
    examples = c.jumps.examples + c.matches.examples
    parts = [
        "Separate code, written from `definitions.md`, that imports nothing from the project.",
        rows_table(rows),
        "It draws its own ranges with other random numbers, so they may differ a little:",
        rows_table(results),
    ]
    if examples:
        parts.append("Differences:\n\n" + "\n".join(f"- {line}" for line in examples))
    return "\n\n".join(parts)


def range_section(c: Checks, settings: OutcomeCheckSettings) -> str:
    """How often the ranges hold a known truth."""
    rows = [
        {
            "made-up history": line.name,
            "true difference, points": points(line.truth),
            "our range holds it": pct(line.held),
            "if single jumps were used": pct(line.held_by_single_jumps),
            "our range lies above zero": pct(line.above_zero),
        }
        for line in c.ranges
    ]
    check = settings.range_check
    return (
        f"{check.worlds:,} made-up histories of {check.quarters} quarters for each line, with "
        f"{check.resamples:,} draws each. The goal is 95%, and the pass mark was "
        f"{check.least:.0%}.\n\n{rows_table(rows)}\n\n"
        "The fourth column shows why single jumps would be wrong: with waves, that range is too "
        "narrow. In the last line the truth is zero, so its last column shows false alarms."
        " Our own ranges are a little too narrow as well. So a range that only just misses zero "
        "is weak evidence."
    )


def limits_section(r: dict[str, Any], a: dict[str, Any]) -> str:
    """What weakens the result, worst first."""
    main = r["main"]["together"]
    return "\n".join(
        [
            "1. **Jumps and matches are not alike.** They match on turnover and price only. A "
            "difference is not proof that the jump caused it. Jump stocks also swing more during "
            "the rise. See part 14.",
            f"2. **The evidence is thinner than {main['jumps']:,} jumps.** It comes from "
            f"{r['quarters']} quarters, and tune from {r['quarters_by_period']['tune']}. "
            f"{a['concentration']['tune_worst_bad']:,} of the "
            f"{a['concentration']['tune_bad']:,} crashes in tune come from one quarter, "
            f"{a['concentration']['tune_worst_quarter']}.",
            "3. **The 95% ranges are somewhat too narrow,** most of all those of tune.",
            "4. **The rules were changed twice after jumps had been counted,** though before any "
            "outcome was known.",
            "5. **Price limits are worked out, not given.** Trapped results depend on them, most "
            "of all under Rs 10.",
            "6. **Nobody knows why a stock stopped.** Silence can be a failure, a merger or a "
            "pause. Two suppliers could not be compared for most stopped companies.",
            "7. **Entry and exit are on paper.** They use closing prices, any amount and no costs.",
            "8. **Left-out jumps may differ from the others.** The versions above show them put "
            "back.",
            "9. **Labels end with 2021.** A stop that is open here may have been a pause.",
            "10. **The clean data was built with all years.** A price factor or an added row "
            "without "
            "a trade can hint at later years. Factors cancel out in a return, and such rows are "
            "cut "
            "off before anything is worked out.",
            "11. **Many lines, much luck.** The breakdowns are descriptions.",
        ]
    )


def build_report(
    r: dict[str, Any],
    a: dict[str, Any],
    c: Checks,
    settings: OutcomeCheckSettings,
    charts: list[str],
    cases: int,
) -> str:
    """Put the report together."""
    few = settings.few
    gate = gate_lines(r, c, settings)
    passed = all(ok for _, ok in gate)
    pictures = "\n".join(
        f"- [{name[2:-4].replace('_', ' ')}](phase4_charts/{name})" for name in charts
    )
    runs = [row for row in r["sensitivity"] if row["outcome"] == "crash"]
    parts = [
        "# Phase 4: what happened after the jumps?",
        f"Made by `uv run exitrisk outcomes` with rules version {r['rules_version']}. Code commit "
        f"`{c.commit}`. The first real run used commit `{c.first['commit']}` and started at "
        f"{c.first['started_utc']}. The plan is `docs/analysis_plan_phase4.md`. **Train and tune "
        "only. The years from 2022 on are sealed.**",
        "## 1. The result on one page",
        summary(r, a),
        "## 2. From the list to the jumps that count",
        path_section(r),
        "## 3. Main result: crashes",
        "For each jump, its matches are averaged first. So each jump counts once.",
        judged_table(r["main"], few),
        f"Verdict: **{r['main']['verdict']}**. The words need a 95% range on one side of zero, and "
        "train and tune on the same side. Counting all jumps in the main rates, also those without "
        f"a usable match, {r['main']['together']['all_bad']:,.0f} of "
        f"{r['main']['together']['all_jumps']:,} crashed: "
        f"{pct(r['main']['together']['all_rate'])}, range "
        f"{span(r['main']['together']['all_range'])}.",
        TUNE_NOTE,
        "## 4. Second results",
        second_results(r, few),
        "## 5. Breakdowns",
        breakdown_section(r, few),
        "## 6. Other versions and other numbers",
        "The locked run stays the main one. The last column says if the answer changes direction.",
        "### Crash, all versions",
        variant_table(r["versions"], "version", r, "crash"),
        "### Trapped, main group, all versions",
        variant_table(r["versions"], "version", r, "trapped"),
        f"### Crash, the {len(runs)} sensitivity runs",
        variant_table(r["sensitivity"], "run", r, "crash"),
        "### Trapped, main group, the sensitivity runs",
        "The crash line plays no part in being trapped, so those two runs equal the base run.",
        variant_table(r["sensitivity"], "run", r, "trapped"),
        "## 7. The winners",
        winners_section(r, few),
        "## 8. Does it hold?",
        robust_section(r, few),
        "## 9. Our guesses against the results",
        rows_table(guess_rows(r, settings)),
        "We do not take credit for this. Most of the ranges were wide, and many were written when "
        "jump counts were known.",
        "**What would have shown us wrong,** written before the results:",
        rows_table(wrong_signs(r, settings)),
        "## 10. Is there enough for a model?",
        model_section(r, settings),
        "## 11. Limits, worst first",
        limits_section(r, a),
        "## 12. Checks",
        f"Gate: **{'PASSED' if passed else 'NOT PASSED'}**. It is about correctness, not about a "
        "nice result.",
        "\n".join(f"- {'yes' if ok else '**NO**'}: {text}" for text, ok in gate),
        "### The second method",
        second_section(r, c),
        "### The 95% ranges on made-up data",
        range_section(c, settings),
        "## 13. Charts and cases",
        pictures,
        f"{cases} cases for the eye are in [phase4_cases](phase4_cases) and "
        "`phase4_manual_check.csv`. **The owner has not checked them yet.**",
        "## 14. Added later",
        added_section(a, c, settings, compared_with_first(r, FIRST_NUMBERS)),
    ]
    return "\n\n".join(parts) + "\n"


def added_section(a: dict[str, Any], c: Checks, settings: OutcomeCheckSettings, same: str) -> str:
    """Everything that was thought of after the first results."""
    few, alike, active = settings.few, a["rise_swings"], a["activity"]
    below, first, top = a["below_entry"], a["first_jump"], a["concentration"]
    levels = ", ".join(f"{level} limit: {count:,}" for level, count in a["locked_levels"].items())
    held = [
        {
            "quarters": quarters,
            **{line.name: pct(line.held) for line in lines},
        }
        for quarters, lines in c.fewer_quarters.items()
    ]
    return "\n\n".join(
        [
            "**Everything here was thought of after the first run,** mostly by the reviewer. It "
            "cannot support a main claim. The first report is kept in `phase4_first_run/`. " + same,
            "### Matches that swung as much during the rise",
            "New matches were drawn by the locked rule, but only among stocks whose daily swings "
            "over the same 30 days were within 1.25 times of the jump stock's. "
            f"{alike['matches']:,} matches. Crash:",
            judged_table(alike["crash"], few),
            "Trapped, main group:",
            judged_table(alike["trapped"], few),
            f"Verdict for crashes: **{alike['crash']['verdict']}**, for trapped: "
            f"**{alike['trapped']['verdict']}**. This check may take away too much, because the "
            "jump itself makes its own swings larger.",
            rows_table(a["swing_medians"]),
            "### Two kinds of heavy activity",
            "Heavy activity means 3 times the normal turnover, **or** 5 or more days locked at the "
            "upper limit. Main group, trapped, by turnover alone:",
            two_rates_rows(active["turnover_trapped"], "turnover 3x", "turnover below 3x", few),
            "Trapped, by locked days alone:",
            two_rates_rows(active["locked_trapped"], "5+ locked days", "fewer locked days", few),
            "Crash, all jumps in the main rates, by turnover alone:",
            two_rates_rows(active["turnover_crash"], "turnover 3x", "turnover below 3x", few),
            "Crash, by locked days alone:",
            two_rates_rows(active["locked_crash"], "5+ locked days", "fewer locked days", few),
            "### Trapped, but not below entry",
            f"Of the {below['trapped']:,} trapped main jumps, {below['not_below_entry']:,} were "
            "not "
            "below the entry price on the third blocked day of their first trap. Counting only "
            "holders who were below it then:",
            judged_table(below["compared"], few),
            "Some were trapped again later. Counting holders who were below entry in any of their "
            "traps:",
            judged_table(below["any_trap"], few),
            f"The first locked day of these runs, by price limit: {levels}. A stock with a small "
            "limit is blocked sooner.",
            "### Only the first jump of each stock",
            judged_table(first, few),
            "### A few quarters carry much of it",
            f"The {len(top['quarters'])} strongest quarters ({', '.join(top['quarters'])}) give "
            f"{pct(top['share'], 0)} of the difference. Without them:",
            rows_table([compare_line("without them", top["without"], few)]),
            f"In tune, {top['tune_worst_bad']:,} of {top['tune_bad']:,} crashes come from the "
            f"{top['tune_worst_jumps']:,} jumps of {top['tune_worst_quarter']}.",
            "### How good are ranges from fewer quarters?",
            "How often the range holds the truth on made-up data. One year has 4 quarters, tune "
            "has "
            "7, and the trapped main group has 28.",
            rows_table(held),
        ]
    )


def compared_with_first(results: dict[str, Any], path: Path) -> str:
    """Say if any planned number differs from the first run, which is kept unchanged."""
    if not path.exists():
        return "There is no earlier run to compare with."
    first = json.loads(path.read_text(encoding="utf-8"))
    now = json.loads(json.dumps(results))
    names = sorted({*first, *now} - {"code_commit"})
    changed = [name for name in names if first.get(name) != now.get(name)]
    if changed:
        return f"**Planned numbers that changed since the first run:** {', '.join(changed)}."
    return "Every planned number is the same as in the first run. Code compared them."


def write_manual(lines: list[dict[str, object]], path: Path) -> str:
    """Write the owner's list once. It is never overwritten, because it may hold notes."""
    if path.exists():
        return f"kept {path.as_posix()}, which may hold your notes"
    pl.DataFrame(lines, infer_schema_length=None).write_csv(path, line_terminator="\n")
    return f"wrote {path.as_posix()}"


def same_files(one: dict[str, str], two: dict[str, str]) -> dict[str, bool]:
    """For every file of either build, whether both builds made the same one."""
    return {name: one.get(name) == two.get(name) for name in sorted({*one, *two})}


def build_once(
    data_dir: Path,
    copy: Path,
    folder: Path,
    rules: Definitions,
    settings: OutcomeCheckSettings,
    metadata: dict[str, str],
    later: AddedLaterSettings,
) -> tuple[OpenData, Study, dict[str, Any], dict[str, Any]]:
    """Copy the open data, follow every window, work out every result and save it."""
    copy_open_part(data_dir, copy, rules)
    data = load_open(copy, rules)
    base = jump_list(data, rules, rules.jump.excess_threshold)
    check_saved_list(copy / "jumps", base)
    study = run_study(data, base.jumps, base.matches, sensitivity_runs(rules)[0], rules)
    save_windows(study, data, folder, metadata)
    dropped = base.every_jump.height - base.jumps.height
    results = {**metadata, **all_results(data, base, study, dropped, rules, settings)}
    how = Resampling(settings.resamples, settings.tail, settings.seed)
    added = {**metadata, **added_results(data, base, View(study, how), rules, settings, later)}
    for name, numbers in ((RESULTS, results), (ADDED, added)):
        text = json.dumps(numbers, indent=1, sort_keys=True) + "\n"
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return data, study, results, added


def run_outcomes(data_dir: Path) -> None:
    """Run everything, write the report, and fail if the gate is not passed."""
    commit, plan = committed_version(), plan_commit()
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    settings, later = config.outcomes, config.added_later
    first = first_run(FIRST_RUN, commit, rules.version)
    metadata = {"code_commit": commit, "rules_version": rules.version}
    folder, copy = data_dir / "outcomes", data_dir / "open_until_2021"
    again = data_dir / "outcomes_again"
    build_once(data_dir, copy, again, rules, settings, metadata, later)
    typer.echo("first build done")
    data, study, results, added = build_once(
        data_dir, copy, folder, rules, settings, metadata, later
    )
    builds = same_files(hashes(again), hashes(folder))
    shutil.rmtree(again)
    typer.echo(f"built twice, identical: {all(builds.values())}")

    source, found = read(copy, DEFINITIONS_PATH), dict[Key, dict[str, Any]]()
    jumps = compare_windows(study.jumps, data, source, found)
    matches = compare_windows(study.matches, data, source, found)
    keys = match_keys(study)
    second = {
        name: second_result(source, found, keys, outcome, settings.resamples, settings.seed)
        for name, outcome in (("main", "crashed"), ("trapped", "trapped"))
    }
    typer.echo(f"second method: {jumps.total + matches.total} differences")
    checks = Checks(
        commit=commit,
        first=first,
        plan=plan,
        jumps=jumps,
        matches=matches,
        second=second,
        builds=builds,
        ranges=check_ranges(settings.range_check, settings.tail, settings.seed),
        last_date=last_date_used(copy),
        sealed_from=test_start(rules),
        sealed_copied=(copy / "jumps" / SEALED).exists(),
        fewer_quarters={
            count: check_ranges(
                settings.range_check.model_copy(update={"quarters": count}),
                settings.tail,
                settings.seed,
            )
            for count in later.fewer_quarters
        },
    )
    charts = write_charts(study, results, CHARTS, commit, settings.few)
    cases = write_cases(
        study, data, pick_cases(study, settings.cases_per_kind, settings.seed), CASES, rules, commit
    )
    typer.echo(write_manual(cases, MANUAL))
    for name, target in ((RESULTS, NUMBERS), (ADDED, ADDED_NUMBERS)):
        text = (folder / name).read_text(encoding="utf-8")
        target.write_text(text, encoding="utf-8", newline="\n")
    report = build_report(results, added, checks, settings, charts, len(cases))
    REPORT.write_text(report, encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()}")
    if not all(ok for _, ok in gate_lines(results, checks, settings)):
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
