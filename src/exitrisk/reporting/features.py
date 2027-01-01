"""The `features` command: describe every train and tune jump by what was known on its day.

It reads only the copy of the data that ends with 2021. The plan is in docs/feature_plan_phase5.md
and was committed before any code.
"""

import json
import shutil
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Any

import polars as pl
import typer

from exitrisk.checks.feature_facts import (
    Pair,
    curve_distance,
    feature_line,
    left_in_set,
    near_copies,
)
from exitrisk.checks.feature_future import Change, LeakTest, compare, leak_tests, split_test
from exitrisk.checks.provenance import committed_version, first_run
from exitrisk.checks.second_features import second_features
from exitrisk.clean.build_mark import check_built_with
from exitrisk.clean.doubtful import load_doubtful_days
from exitrisk.config import DEFINITIONS_PATH, Definitions, load_definitions
from exitrisk.evaluate.labels import FUTURE, NOTE, WARNING, training_labels
from exitrisk.features.build import (
    check_possible,
    feature_rows,
    past_days_used,
    price_break_days,
)
from exitrisk.features.catalog import CRASH_SET, FEATURES, KEYS, NAMES, TRAPPED_SET
from exitrisk.ingest.download import FeatureSettings, load_data_config
from exitrisk.jumps.build import (
    DROPPED,
    JUMPS,
    SEALED,
    last_open_date,
    load_companies,
    measure,
    test_start,
)
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import first_possible_jump_day
from exitrisk.models.inputs import (
    CHECKSUMS,
    FEATURE_FILE,
    LABEL_FILE,
    OPEN_PERIODS,
    checksums,
    load_training,
    write_checksums,
)
from exitrisk.outcomes.build import check_jump_files, last_date_used
from exitrisk.outcomes.history import without_silent_tail
from exitrisk.proofs.feature_alarm import AlarmLine, single_feature_aucs
from exitrisk.proofs.feature_raw import DATE_OF, raw_test
from exitrisk.reporting.jumps import hashes
from exitrisk.reporting.outcomes import plan_came_first, plan_commit, rows_table

CONFIG_PATH = Path("config/data.yaml")
PLAN = Path("docs/feature_plan_phase5.md")
REPORT = Path("reports/phase5_features.md")
NUMBERS = Path("reports/phase5_features.json")
FIRST_RUN = Path("reports/phase5_first_run.json")
COPY, FOLDER = "open_until_2021", "features"
PAIR = ["stock_id", "day"]
STARTING = ("cut", "nonsense", "later split")
EMPTY = "-"


class CopyError(ValueError):
    """The open copy is missing, old, or holds something it must not hold."""


@dataclass(frozen=True)
class Found:
    """Everything the report and the gate need."""

    commit: str
    first: dict[str, str]
    plan: dict[str, str]
    jumps: int
    feature_columns: list[str]
    builds: dict[str, bool]
    leaks: list[LeakTest]
    raw: LeakTest
    raw_days: int
    second_jumps: int
    second_changed: list[Change]
    second_gap: float
    labels_match: bool
    alarm: list[AlarmLine]
    control: AlarmLine
    alarm_line: float
    alarm_explained: dict[str, str]
    last_date: date
    sealed_from: date
    files_read: list[str]
    files: dict[str, str]


def checksum(path: Path) -> str:
    """The SHA-256 of one file."""
    return sha256(path.read_bytes()).hexdigest()


def check_copy(data_dir: Path, copy: Path, rules: Definitions) -> None:
    """The copy must end before the sealed years and equal the clean data of today."""
    if not copy.exists():
        raise CopyError(f"{copy.name} is missing. Run `exitrisk outcomes` first")
    first_sealed_year = test_start(rules).year
    panels = sorted((copy / "panel").glob("*.parquet"))
    later = [file.name for file in panels if int(file.stem[-4:]) >= first_sealed_year]
    if later or (copy / "jumps" / SEALED).exists():
        raise CopyError(f"the copy holds sealed files: {later or SEALED}")
    check_built_with(copy, rules)
    check_jump_files(copy / "jumps", rules)
    lists = [copy / "jumps" / f"{name}.parquet" for name in (JUMPS, DROPPED)]
    for file in (*panels, *lists):
        if checksum(file) != checksum(data_dir / file.relative_to(copy)):
            raise CopyError(f"{file.name} in the copy is old. Run `exitrisk outcomes` first")


def open_table(copy: Path, rules: Definitions) -> pl.DataFrame:
    """Every company row of the copy, measured.

    The added rows after a stock's last trade are dropped. They exist only because the stock traded
    again after 2021.
    """
    calendar = pl.read_parquet(copy / "calendar.parquet")
    panel = load_companies(copy / "panel", last_open_date(calendar, rules), rules)
    return measure(without_silent_tail(panel), rules)


def saved_breaks(copy: Path) -> pl.DataFrame:
    """The price breaks of the copy, as they were known on the day itself."""
    return price_break_days(
        pl.read_parquet(copy / "events.parquet"), pl.read_parquet(copy / "doubtful_days.parquet")
    )


def build_rows(copy: Path, rules: Definitions, settings: FeatureSettings) -> pl.DataFrame:
    """The features of every saved train and tune jump, in the order of the jump list."""
    table = open_table(copy, rules)
    found = jumps_in(table, rules, rules.jump.excess_threshold)
    saved = [pl.read_parquet(copy / "jumps" / f"{name}.parquet") for name in (JUMPS, DROPPED)]
    listed = pl.concat([rows.select(PAIR) for rows in saved]).sort(PAIR)
    if not listed.equals(found.select(PAIR).sort(PAIR)):
        raise CopyError("the saved jumps are not what the rules give today")
    rows = feature_rows(table, found, saved[0], saved_breaks(copy), rules, settings)
    check_possible(rows, rules, settings)
    return rows.with_columns(saved[0]["period"]).select(*KEYS, *NAMES)


def read_outcomes(data_dir: Path, rows: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The saved outcomes of the same jumps, in the same order."""
    path = data_dir / "outcomes" / "jump_outcomes.parquet"
    if pl.read_parquet_metadata(path).get("rules_version") != rules.version:
        raise CopyError("the outcomes were made with other rules. Run `exitrisk outcomes` first")
    outcomes = pl.read_parquet(path)
    if not outcomes.select(PAIR).equals(rows.select(PAIR)):
        raise CopyError("the outcomes belong to another list of jumps")
    return outcomes


def build_once(
    data_dir: Path,
    folder: Path,
    rules: Definitions,
    settings: FeatureSettings,
    metadata: dict[str, str],
) -> pl.DataFrame:
    """Write the feature file, and the small file that links each jump to its labels."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    rows = build_rows(data_dir / COPY, rules, settings)
    rows.write_parquet(folder / FEATURE_FILE, metadata=metadata)
    labels = training_labels(read_outcomes(data_dir, rows, rules))
    labels.write_parquet(folder / LABEL_FILE, metadata={**metadata, WARNING: NOTE})
    return rows


def same_labels(data_dir: Path, folder: Path) -> bool:
    """True if the labels give the counts that Phase 4 reports."""
    text = (data_dir / "outcomes" / "results.json").read_text(encoding="utf-8")
    answers = {"crash": FUTURE + "crashed", "trapped": FUTURE + "trapped"}
    for outcome, line in json.loads(text)["model"].items():
        for period in OPEN_PERIODS:
            data = load_training(folder, answers[outcome], NAMES, period)
            counts = (int(data.answers.sum()), len(data.answers))
            if counts != (line[f"{period}_bad"], line[f"{period}_jumps"]):
                return False
    return True


def ring_alarm(
    data_dir: Path, folder: Path, rows: pl.DataFrame, rules: Definitions, line: float
) -> tuple[list[AlarmLine], AlarmLine]:
    """Every feature alone on train, and one column that does know the future."""
    data = load_training(folder, FUTURE + "crashed", NAMES, "train")
    crashed = [bool(value) for value in data.answers]
    later = FUTURE + "return_at_end"
    known = data.keys.join(
        read_outcomes(data_dir, rows, rules).select(*PAIR, later),
        on=PAIR,
        how="left",
        maintain_order="left",
    )
    lines = single_feature_aucs(data.inputs, crashed, line)
    return lines, single_feature_aucs(known.select(later), crashed, line)[0]


def compare_second(
    copy: Path, rows: pl.DataFrame, last: date, rules: Definitions
) -> tuple[int, list[Change], float]:
    """Ask the second program for every jump and compare each feature."""
    other = second_features(copy, DEFINITIONS_PATH, CONFIG_PATH, last)
    table = pl.DataFrame(
        [{"stock_id": stock, "day": day, **row} for (stock, day), row in other.items()],
        infer_schema_length=None,
    )
    ordered = rows.select(PAIR).join(table, on=PAIR, how="left", maintain_order="left")
    changed, gap = compare(ordered, rows, rules.numeric.comparison_tolerance)
    return len(other), changed, gap


def gate_lines(f: Found) -> list[tuple[bool, str]]:
    """Every condition of the plan, and whether it holds."""
    names = tuple(test.name for test in f.leaks)
    rang = [line.name for line in f.alarm if line.rings]
    return [
        (
            plan_came_first(f.plan, f.first),
            f"the plan (commit `{f.plan['commit'][:7]}`, {f.plan['committed']}) came before the "
            f"first run ({f.first['started_utc']}) and was not changed since",
        ),
        (names == STARTING, "the three leak tests on every jump ran"),
        *(
            (
                not test.changed and test.jumps == f.jumps,
                f"{test.name}: {test.jumps:,} jumps on {test.days:,} days, {len(NAMES)} features "
                f"each, {len(test.changed):,} values changed. Largest relative gap "
                f"{test.largest_gap:.0e}",
            )
            for test in f.leaks
        ),
        (
            not f.raw.changed and f.raw.days == f.raw_days and f.raw.jumps >= f.raw.days,
            f"raw files cut, and the whole dataset built again from them: {f.raw.jumps:,} jumps on "
            f"{f.raw.days:,} days spread over all years, {len(f.raw.changed):,} values changed",
        ),
        (
            not f.second_changed and f.second_jumps == f.jumps,
            f"the second method agrees on {f.second_jumps:,} jumps, {len(f.second_changed):,} "
            f"differences. Largest relative gap {f.second_gap:.0e}",
        ),
        (
            f.feature_columns == [*KEYS, *NAMES],
            "the feature file holds the names of the jumps and the features of the plan, and no "
            "outcome",
        ),
        (
            bool(f.builds) and all(f.builds.values()),
            f"two builds give identical files: {', '.join(f.builds)}",
        ),
        (f.labels_match, "the labels give the same counts as the report of Phase 4"),
        (
            all(f.alarm_explained.get(name, "").strip() for name in rang),
            f"no single feature is above the alarm line of {f.alarm_line}"
            if not rang
            else f"every ring of the alarm is explained in part 4: {', '.join(rang)}",
        ),
        (f.control.rings, "the alarm rings for a column that knows the future"),
        (
            f.last_date < f.sealed_from,
            f"no price or jump of the sealed years was read: the last price is from {f.last_date}, "
            f"and the sealed part starts on {f.sealed_from}",
        ),
    ]


def short(value: float | int | None) -> str:
    """A number with about three figures."""
    if value is None:
        return EMPTY
    if value == int(value) and abs(value) < 1e6:
        return f"{int(value):,}"
    return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.3g}"


def describe(
    rows: pl.DataFrame, rules: Definitions, settings: FeatureSettings
) -> tuple[dict[str, Any], list[Pair]]:
    """Ranges, near-copies, and train against tune. No outcome is used."""
    train, tune = (rows.filter(pl.col("period") == period) for period in OPEN_PERIODS)
    pairs = near_copies(train, NAMES, settings.near_copy)
    covered = first_possible_jump_day(rules)
    any_missing = rows.select(pl.any_horizontal(pl.col(NAMES).is_null()).sum()).item()
    return {
        "jumps": {"train": train.height, "tune": tune.height},
        "ranges": {
            name: {
                period: feature_line(part, name, settings.far_out)
                for period, part in (("train", train), ("tune", tune), ("together", rows))
            }
            for name in NAMES
        },
        "any_missing": any_missing,
        "pairs": [asdict(pair) for pair in pairs],
        "crash_set": left_in_set(CRASH_SET, pairs),
        "trapped_set": left_in_set(TRAPPED_SET, pairs),
        "train_against_tune": {name: curve_distance(train[name], tune[name]) for name in NAMES},
        "earlier_jumps_not_covered": rows.filter(
            pl.col("day") < covered + settings.earlier_days
        ).height,
        "first_possible_day": rows.filter(pl.col("day") == covered).height,
    }, pairs


def by_year(rows: pl.DataFrame) -> list[dict[str, Any]]:
    """Middle values by year, to show how much of the calendar is hidden in the features."""
    shown = ("market_return", "market_jump_share", "raw_price", "turnover_vs_market")
    return (
        rows.group_by(year=pl.col("date").dt.year())
        .agg(pl.len().alias("jumps"), *(pl.col(name).median() for name in shown))
        .sort("year")
        .to_dicts()
    )


def weak_spots(
    copy: Path, rows: pl.DataFrame, rules: Definitions, settings: FeatureSettings
) -> dict[str, Any]:
    """Count jumps whose past high has fewer days, or whose time before the rise has an error."""
    table, breaks = open_table(copy, rules), saved_breaks(copy)
    used = past_days_used(table, rows, breaks, rules, settings)
    whole = settings.past_days - rules.activity.rise_days
    short_past = rows.filter(pl.col("price_vs_past_high").is_not_null() & (used < whole)).height
    events = pl.read_parquet(copy / "events.parquet").select(*PAIR, "kind")
    listed = (
        pl.read_parquet(copy / "doubtful_days.parquet")
        .filter(~pl.col("already_a_break"))
        .select(*PAIR, kind=pl.lit("doubtful day"))
    )
    back = pl.col("day") - pl.col("event_day")
    wrong = ("rights", "unadjusted_demerger", "unclear_demerger", "doubtful day")
    near = (
        rows.select(PAIR)
        .join(pl.concat([events, listed]).rename({"day": "event_day"}), on="stock_id")
        .filter(back >= rules.activity.rise_days, back < settings.past_days - 1)
        .filter(pl.col("kind").is_in(wrong))
        .unique(["stock_id", "day", "kind"])
    )
    counts = {kind: near.filter(pl.col("kind") == kind).height for kind in wrong}
    return {"short_past": short_past, "errors_before": counts, "years": by_year(rows)}


def mark(chosen: bool) -> str:
    """A tick for a table."""
    return "yes" if chosen else ""


def list_table(facts: dict[str, Any]) -> str:
    """The features with their sets, after the rule for near-copies."""
    return rows_table(
        [
            {
                "feature": f"`{f.name}`",
                "simple meaning": f.meaning,
                "days used": f.days,
                "crash": mark(f.name in facts["crash_set"]),
                "trapped": mark(f.name in facts["trapped_set"]),
            }
            for f in FEATURES
        ]
    )


def range_table(facts: dict[str, Any]) -> str:
    """Lowest, middle and highest values, missing ones and far-out ones."""
    return rows_table(
        [
            {
                "feature": f"`{name}`",
                "missing": line["missing"],
                "lowest": short(line["lowest"]),
                "1% point": short(line["low_1"]),
                "middle": short(line["middle"]),
                "99% point": short(line["high_99"]),
                "highest": short(line["highest"]),
                "far out": line["far_out"],
            }
            for name, line in ((n, facts["ranges"][n]["together"]) for n in NAMES)
        ]
    )


def period_rows(facts: dict[str, Any], line: float) -> str:
    """Train next to tune, the most different feature first."""
    distance = facts["train_against_tune"]
    return rows_table(
        [
            {
                "feature": f"`{name}`",
                "middle in train": short(facts["ranges"][name]["train"]["middle"]),
                "middle in tune": short(facts["ranges"][name]["tune"]["middle"]),
                "average in train": short(facts["ranges"][name]["train"]["average"]),
                "average in tune": short(facts["ranges"][name]["tune"]["average"]),
                "missing, train": facts["ranges"][name]["train"]["missing"],
                "missing, tune": facts["ranges"][name]["tune"]["missing"],
                "distance": f"{distance[name]:.2f}",
                "clearly different": mark(distance[name] > line),
            }
            for name in sorted(NAMES, key=lambda name: -distance[name])
        ]
    )


def strength(pair: Pair) -> float:
    """The stronger of the two correlations of a pair."""
    return max(abs(value) for value in (pair.pearson or 0.0, pair.spearman or 0.0))


def pair_rows(pairs: Sequence[Pair], wanted: int) -> str:
    """The most alike pairs."""
    ordered = sorted(pairs, key=lambda pair: -strength(pair))[:wanted]
    return rows_table(
        [
            {
                "first": f"`{pair.first}`",
                "second": f"`{pair.second}`",
                "by plain values": EMPTY if pair.pearson is None else f"{pair.pearson:+.2f}",
                "by ranks": EMPTY if pair.spearman is None else f"{pair.spearman:+.2f}",
                "near-copy": mark(pair.near),
            }
            for pair in ordered
        ]
    )


def alarm_rows(f: Found) -> str:
    """The AUC of each feature, in the order of the plan, and of the column that knows."""
    lines = [*f.alarm, f.control]
    return rows_table(
        [
            {
                "column": f"`{line.name}`",
                "jumps": line.jumps,
                "crashed": line.crashed,
                "AUC": EMPTY if line.auc is None else f"{line.auc:.2f}",
                "either way": EMPTY if line.strength is None else f"{line.strength:.2f}",
                "alarm": mark(line.rings),
            }
            for line in lines
        ]
    )


def alarm_text(f: Found) -> str:
    """What the search for a leak found, for each feature that rang."""
    rang = [line.name for line in f.alarm if line.rings]
    if not rang:
        return "No feature rang, so no search was needed."
    found = f.alarm_explained
    return "\n".join(f"- `{name}` rang: {found.get(name, '**not explained**')}" for name in rang)


def guess_rows(facts: dict[str, Any], f: Found, settings: FeatureSettings) -> str:
    """Our guesses against what we found."""
    distance = facts["train_against_tune"].values()
    found = {
        "any_missing": ("jumps with any missing feature", facts["any_missing"] / f.jumps),
        "near_copies": ("near-copies", sum(pair["near"] for pair in facts["pairs"])),
        "highest_auc": ("highest AUC of one feature", max(line.strength or 0 for line in f.alarm)),
        "clear_differences": (
            "features that differ clearly between train and tune",
            sum(value > settings.clear_difference for value in distance),
        ),
        "short_past": (
            "jumps whose past high comes from a shorter history",
            facts["short_past"] / f.jumps,
        ),
    }

    def text(key: str, value: float) -> str:
        return f"{value:.1%}" if key in ("any_missing", "short_past") else f"{value:.2g}"

    return rows_table(
        [
            {
                "question": name,
                "guess": f"{text(key, low)} to {text(key, high)}",
                "found": text(key, value),
                "our guess was": "right" if low <= value <= high else "wrong",
            }
            for key, (name, value) in found.items()
            for low, high in [settings.guesses[key]]
        ]
    )


def year_rows(years: Sequence[dict[str, Any]]) -> str:
    """Middle values of four features by year."""
    if not years:
        return EMPTY
    return rows_table(
        [
            {name: str(value) if name == "year" else short(value) for name, value in row.items()}
            for row in years
        ]
    )


def near_text(facts: dict[str, Any], pairs: Sequence[Pair]) -> str:
    """What the rule for near-copies did."""
    near = [pair for pair in pairs if pair.near]
    if not near:
        return "**No pair is a near-copy.** Both sets stay as planned."
    gone = [
        f"`{name}` leaves the {title} set"
        for title, planned, kept in (
            ("crash", CRASH_SET, facts["crash_set"]),
            ("trapped", TRAPPED_SET, facts["trapped_set"]),
        )
        for name in planned
        if name not in kept
    ]
    listed = ", ".join(f"`{pair.first}` and `{pair.second}`" for pair in near)
    after = "; ".join(gone) if gone else "no set holds both, so both sets stay as planned"
    return f"**Near-copies:** {listed}. By the rule of the plan: {after}."


def build_report(
    f: Found,
    facts: dict[str, Any],
    pairs: Sequence[Pair],
    rules: Definitions,
    settings: FeatureSettings,
) -> str:
    """Put the report together."""
    gate = gate_lines(f)
    passed = all(ok for ok, _ in gate)
    counts = facts["jumps"]
    missing = {name: facts["ranges"][name]["together"]["missing"] for name in NAMES}
    with_gaps = [f"`{name}` {count}" for name, count in missing.items() if count]
    rang = any(line.rings for line in f.alarm)
    tests = [*f.leaks, f.raw]
    no_leak = {test.name for test in tests} >= set(STARTING) and not any(
        test.changed for test in tests
    )
    errors = [f"{count} {kind.replace('_', ' ')}" for kind, count in facts["errors_before"].items()]
    highest = max(f.alarm, key=lambda line: line.strength or 0)
    different = [
        name
        for name, value in facts["train_against_tune"].items()
        if value > settings.clear_difference
    ]
    parts = [
        "# Phase 5: what was known on the jump day",
        f"Made by `uv run exitrisk features` with rules version {rules.version}. Code commit "
        f"`{f.commit}`. The first real run used commit `{f.first['commit']}` and started at "
        f"{f.first['started_utc']}. The plan is `docs/feature_plan_phase5.md`. **Train and tune "
        "only. The years from 2022 on are sealed.**",
        "## 1. On one page",
        f"- **{f.jumps:,} jumps** ({counts['train']:,} train, {counts['tune']:,} tune), each "
        f"described by {len(NAMES)} facts that were known at the close of its day\n"
        f"- **{'No leak found' if no_leak else 'A LEAK CHECK FAILED, see part 3'}.** Cutting off "
        "the future, filling it with nonsense, a made-up later split and a cut of the raw files "
        f"changed {sum(len(test.changed) for test in tests)} values. That is no proof that none "
        "exists: part 3 says what the tests cannot see\n"
        f"- **A second program** gives {len(f.second_changed)} differences\n"
        f"- **The alarm** {'RANG, see part 4' if rang else 'did not ring'}. Its line is "
        f"{f.alarm_line}, and the strongest single feature is `{highest.name}` with "
        f"{highest.strength or 0:.2f}. 0.5 is a coin toss\n"
        f"- **Missing values:** {facts['any_missing']:,} of {f.jumps:,} jumps miss at least one "
        "feature\n"
        f"- **Train and tune are not alike** in {len(different)} of {len(NAMES)} features",
        "**What this does not show.** No feature was tested as a warning sign here, and there is "
        "no model. A feature without a leak can still be useless.",
        "## 2. The features",
        "The sets below are those of the plan after the rule for near-copies. They were chosen by "
        "reasoning. **The choice was not blind:** Phase 4 had already shown crash rates by price, "
        "size of the rise and heavy activity, and trapped rates by locked days. See the plan.",
        list_table(facts),
        "**Heavy activity showed no clear difference in Phase 4.** Its two parts, "
        "`turnover_multiple` and `upper_locked_days`, stay in for a fair test.",
        "## 3. Gate and leak checks",
        f"Gate: **{'PASSED' if passed else 'NOT PASSED'}**.",
        "\n".join(f"- {'yes' if ok else '**NO**'}: {text}" for ok, text in gate),
        "**How the tests work.** *Cut* deletes every row after the jump day and uses the function "
        "for one new jump. *Nonsense* fills the next "
        f"{settings.nonsense_days} trading days with random prices, trades and price breaks, drops "
        "the days after them, and uses the code that builds the whole list. *Later split* "
        "multiplies all adjusted prices of each stock by its own random number. These three start "
        "from the finished dataset. *Raw files* goes further back: it cuts the download itself, "
        "but only for some days.",
        "**What no test here can see:** a value that the publisher corrected or filled in later. "
        "The download was made in 2026. Gaps below 1e-12 are rounding and count as 0.",
        "**How independent is the second method?** It has its own steps and no project code. But "
        "it starts from the same clean dataset, the same jump list and the same list of price "
        "breaks. A mistake in those would be in both.",
        "Files that were read: "
        + ", ".join(f"`{name}`" for name in f.files_read)
        + ". The list of "
        "most traded stocks and the demerger file cover all years. Their rows after the cut are "
        "dropped while reading.",
        "## 4. The alarm",
        "Train only, jumps in the main rates. AUC is the chance that a crashed jump has the higher "
        'value. "Either way" is the larger of AUC and 1 - AUC. **This is an alarm for leaks. No '
        "feature was chosen, dropped or changed because of it, and it says nothing about how good "
        "a model will be.** The last line knows the future and shows that the alarm can ring. "
        "Missing values are left out, so a gap that gives something away would not ring.",
        alarm_rows(f),
        alarm_text(f),
        "## 5. Ranges, missing and extreme values",
        f"Train and tune together. Far out means more than {settings.far_out:g} times the width of "
        "the middle half away from it. If more than three quarters of the jumps share one value, "
        "every other value counts as far out. Nothing was removed or changed.",
        range_table(facts),
        "The largest rise, and a few more, may hold a price break and no real trading. The shape "
        "features are missing there, but `own_return` stays. Such jumps are not in the main rates. "
        "A very small `swing_during` is not a quiet stock: see limit 5.",
        "**Missing:** " + (", ".join(with_gaps) if with_gaps else "nothing") + ".",
        "**Values that are known but rest on less:**",
        f"- {facts['short_past']:,} jumps have a past high from fewer than "
        f"{settings.past_days - rules.activity.rise_days} days, because the data or the stock "
        "starts late, or because of a price break\n"
        f"- price errors that we know of lie in the {settings.past_days} days before, but not in "
        f"the rise: {', '.join(errors)}. They can move `swing_before` and `price_vs_past_high`\n"
        f"- {facts['earlier_jumps_not_covered']:,} jumps came so early that `earlier_jumps` can be "
        "too low\n"
        f"- {facts['first_possible_day']:,} jumps are on the very first possible day. Their rise "
        "may be old, but `old_rise` cannot know it",
        "## 6. Near-copies",
        f"Correlation above {settings.near_copy} in either direction, by plain values or by ranks, "
        f"on train. {len(pairs)} pairs were tried. " + near_text(facts, pairs),
        "The ten most alike pairs:",
        pair_rows(pairs, 10),
        "## 7. Train against tune",
        "Distance is the largest gap between the two cumulative curves, from 0 (alike) to 1. Above "
        f"{settings.clear_difference} we say clearly different. **This changes nothing in the "
        "list.** It warns that tune is another kind of market, and that later years may be another "
        "one again.",
        period_rows(facts, settings.clear_difference),
        "## 8. Our guesses",
        guess_rows(facts, f, settings),
        "## 9. Limits, worst first",
        "1. **Jumps of one day share two features.** `market_return` and `market_jump_share` are "
        "the same, or almost the same, for every jump of a day, so a model could learn days by "
        "heart. Phase 7 must keep whole quarters together when it checks itself\n"
        "2. **The features were not chosen blind,** and tune was seen in Phase 4. Only the sealed "
        "years are new\n"
        "3. **Corrections that the publisher made later** cannot be seen by any test here\n"
        "4. **Price limits are worked out, not given.** The locked days depend on them\n"
        "5. **The two swings measure how uneven the moves are, not how large.** The plan calls "
        "them the usual size of a daily move. Not exact: a stock that rises by its limit of "
        "5% every day has a swing near 0. The formula stays as planned\n"
        "6. **Rupees of 2012 are not rupees of 2021.** `raw_price` is not corrected for that\n"
        "7. **BZ trading is hidden before July 2014,** so `no_trade_days` can be too high and "
        "`trade_to_trade` too low there\n"
        "8. **A young stock may be an old company** that came from another exchange or came back",
        "## 10. Added later, after the first run",
        "A reviewer asked for the cut of the raw files, the two counts in part 5 and this table. "
        "No feature, formula or set changed because of it.",
        year_rows(facts["years"]),
        "**So the features tell a lot about the time.** `market_return` is almost a name for the "
        "day, and an empty `market_jump_share` means early 2012. No model may be judged on days it "
        "has already seen.",
    ]
    return "\n\n".join(parts) + "\n"


def read_list(copy: Path, data_dir: Path, raw_dir: Path) -> list[str]:
    """Every file that gives a value to a feature, a label or a check."""
    names = ["calendar", "events", "doubtful_days", f"jumps/{JUMPS}", f"jumps/{DROPPED}"]
    panels = sorted(file.stem for file in (copy / "panel").glob("*.parquet"))
    return [
        *(f"{copy.name}/{name}.parquet" for name in names),
        f"{copy.name}/panel: {panels[0]} to {panels[-1]}",
        f"{data_dir.name}/outcomes/jump_outcomes.parquet",
        f"{data_dir.name}/outcomes/results.json",
        f"{raw_dir.name}: {', '.join(DATE_OF)}, years up to the cut",
    ]


def run_features(data_dir: Path, raw_dir: Path) -> None:
    """Build, check, describe and report. Fail if the gate is not passed."""
    commit, plan = committed_version(), plan_commit(PLAN)
    config, rules = load_data_config(CONFIG_PATH), load_definitions()
    settings = config.features
    copy, folder, again = data_dir / COPY, data_dir / FOLDER, data_dir / "features_again"
    check_copy(data_dir, copy, rules)
    first = first_run(FIRST_RUN, commit, rules.version)
    metadata = {"code_commit": commit, "rules_version": rules.version, "plan": plan["commit"]}
    build_once(data_dir, again, rules, settings, metadata)
    rows = build_once(data_dir, folder, rules, settings, metadata)
    one, two = hashes(again), hashes(folder)
    shutil.rmtree(again)
    builds = {name: one.get(name) == two.get(name) for name in sorted({*one, *two})}
    write_checksums(folder)
    typer.echo(f"built twice, {rows.height} jumps, identical: {all(builds.values())}")

    last = last_date_used(copy)
    second_jumps, second_changed, gap = compare_second(copy, rows, last, rules)
    typer.echo(f"second method: {len(second_changed)} differences")
    raw = raw_test(
        raw_dir, data_dir / "features_raw", rows, config, rules, load_doubtful_days(rules)
    )
    typer.echo(f"raw files cut on {raw.days} days: {len(raw.changed)} changed")
    leaks = leak_tests(copy, rows, last, rules, settings, typer.echo)
    leaks.append(split_test(copy, rows, last, rules, settings))
    alarm, control = ring_alarm(data_dir, folder, rows, rules, settings.alarm)
    found = Found(
        commit=commit,
        first=first,
        plan=plan,
        jumps=rows.height,
        feature_columns=list(pl.read_parquet_schema(folder / FEATURE_FILE)),
        builds=builds,
        leaks=leaks,
        raw=raw,
        raw_days=settings.raw_cut_days,
        second_jumps=second_jumps,
        second_changed=second_changed,
        second_gap=gap,
        labels_match=same_labels(data_dir, folder),
        alarm=alarm,
        control=control,
        alarm_line=settings.alarm,
        alarm_explained=settings.alarm_explained,
        last_date=last,
        sealed_from=test_start(rules),
        files_read=read_list(copy, data_dir, raw_dir),
        files=checksums(folder),
    )
    facts, pairs = describe(rows, rules, settings)
    facts |= weak_spots(copy, rows, rules, settings)
    report = build_report(found, facts, pairs, rules, settings)
    REPORT.write_text(report, encoding="utf-8", newline="\n")
    numbers = {"checks": asdict(found), "facts": facts}
    text = json.dumps(numbers, indent=1, sort_keys=True, default=str) + "\n"
    NUMBERS.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"wrote {REPORT.as_posix()}")
    if not all(ok for ok, _ in gate_lines(found)):
        (folder / CHECKSUMS).unlink()  # So nobody can load features that did not pass.
        typer.echo("the gate is NOT passed")
        raise typer.Exit(1)
