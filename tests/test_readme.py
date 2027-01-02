"""The README and the guided tour: every number, every link, and the README of every folder."""

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).parents[1]
PAGES = ["README.md", "docs/START_HERE.md"]


@cache
def load(name: str) -> Any:  # noqa: ANN401
    """One file of numbers, as the commands wrote it."""
    text = (ROOT / name).read_text(encoding="utf-8")
    return yaml.safe_load(text) if name.endswith(".yaml") else json.loads(text)


def text_of(name: str) -> str:
    """A page as one line, so that a line break never hides a sentence."""
    return " ".join((ROOT / name).read_text(encoding="utf-8").split())


def quoted(name: str, sentence: str) -> str:
    """The first group of a pattern in a report. It fails if the report does not say it."""
    found = re.search(sentence, text_of(name))
    assert found, f"{name} does not say: {sentence}"
    return found[1].rstrip(",")


def percent(value: float) -> str:
    """0.0978 becomes 9.8%."""
    return f"{100 * value:.1f}%"


def points(value: float) -> str:
    """0.0539 becomes +5.4."""
    return f"{100 * value:+.1f}"


def band(ends: list[float]) -> str:
    """A 95% range in percent."""
    return f"{percent(ends[0])} to {percent(ends[1])}"


def gap(ends: list[float]) -> str:
    """A 95% range of a difference, in points."""
    return f"{points(ends[0])} to {points(ends[1])}"


def readme_outcomes() -> list[str]:
    """What the README says about crashes, trapped holders and winners."""
    four, later = load("reports/phase4_results.json"), load("reports/phase4_added_later.json")
    crash, stuck = four["main"]["together"], four["trapped"]["together"]
    sold, up = four["exit"]["main"]["jumps"], four["winners"]["higher"]["together"]
    close = later["rise_swings"]["crash"]["together"]
    levels, below = later["locked_levels"], later["below_entry"]
    narrow, all_stuck = levels["2%"] + levels["5%"], sum(levels.values())
    rate, normal = percent(crash["rate"]), percent(crash["match_rate"])
    found = quoted("reports/phase3_jumps.md", r"find \*\*([\d,]+) jumps")
    n, middle = f"{crash['jumps']:,}", four["winners"]["return_at_end"]["median"]
    judged, shown = int(stuck["bad"]), int(crash["bad"])
    seen = {part: int(four["main"][part]["all_bad"]) for part in ("train", "tune", "together")}
    assert all_stuck == below["trapped"] == stuck["all_bad"]
    assert round(100 * (1 - crash["rate"])) == 90
    assert 2 < crash["rate"] / crash["match_rate"] < 2.5  # "About twice as common."
    return [
        f"**{rate}** of {n} sharp rises ended in a crash",
        f"had not jumped it was **{normal}**",
        f"after **{percent(stuck['rate'])}** of the jumps they could not sell",
        f"For similar shares it was **{percent(stuck['match_rate'])}**",
        f"We found {found} jumps. In {n} of them",
        f"each of {sold['windows']:,} jumps",
        f"we use {stuck['jumps']:,}: from July 2014",
        f"(the {judged} and {all_stuck - judged} more, which have no similar share",
        f"{seen['together']} were counted: {seen['train']} in",
        f"2012 to 2019 and {seen['tune']} in 2020 and 2021",
        f"{seen['together'] - shown} of them had no similar share",
        f"so the main table shows {shown}.",
        "About 90 of 100 did **not** crash",
        f"{shown} of {n} | **{rate}** | {band(crash['rate_range'])} |",
        f"{crash['matches']:,} cases | **{normal}** | {band(crash['match_range'])} |",
        f"**{points(crash['difference'])} points** | {gap(crash['difference_range'])} |",
        f"{points(close['difference'])} points ({gap(close['difference_range'])})",
        f"**{stuck['bad']:.0f} of {stuck['jumps']:,} jumps ({percent(stuck['rate'])}) left",
        f"against {percent(stuck['match_rate'])} for similar shares",
        f"{points(stuck['difference'])} points ({gap(stuck['difference_range'])})",
        f"in {narrow} of all {all_stuck} cases",
        f"In {sold['decided']:,} cases",
        f"{sold['sold_next_day']:,} of them could sell on the next trading day",
        f"{percent(up['rate'])} of the jumps stood more than 5% **higher** "
        f"({band(up['rate_range'])}). For similar shares it was {percent(up['match_rate'])}",
        f"had lost {percent(-middle)}",
        f"**Not {n} separate proofs.**",
        f"from only {four['quarters']} quarters",
        f"Everything comes from {four['quarters']} quarters",
        f"{rate} against {normal}",
        f"hid that {100 * narrow / all_stuck:.0f}% of trapped cases",
        f"In {below['not_below_entry']} of {all_stuck} cases",
    ]


def readme_contest() -> list[str]:
    """What the README says about the simple rule and machine learning."""
    six, seven = load("reports/phase6_rule.json"), load("reports/phase7_models.json")
    old, new = six["train"]["candidates"]["R1"], six["tune"]["all"]["candidates"]["R1"]
    rows = {"high": "under Rs 20", "medium": "Rs 20 to under Rs 80", "low": "Rs 80 or more"}
    told = []
    for group, price in rows.items():
        cells = [one["groups"][group] for one in (old, new)]
        shown = [f"{c['bad']} of {c['jumps']}, {percent(c['rate'])}" for c in cells]
        told.append(f"| {price} | {group} | {shown[0]} | {shown[1]} |")
    high = [one["groups"]["high"] for one in (old, new)]
    assert all(one["rate"] < 0.5 for one in high)
    told.append(f"{high[0]['bad']} of {high[0]['jumps']} crashed in 2015 to 2019")
    told.append(f"{high[1]['bad']} of {high[1]['jumps']} in 2020 and 2021")
    train, tune = seven["train"]["lines"], seven["tune"]["all"]["lines"]
    for name in ("R1", "M1", "M2"):
        one, two = train[name], tune[name]
        bold = ("**", "") if name == "M1" else ("", "**") if name == "R1" else ("", "")
        told.append(
            f"| {bold[0]}{percent(one['main'])}{bold[0]} ({band(one['range'])}) | "
            f"{bold[1]}{percent(two['main'])}{bold[1]} ({band(two['range'])}) |"
        )
    report = "reports/phase7_models.md"
    lead = quoted(report, r"\| M1 logistic regression \| \+([\d.]+) \| -2\.4 to \+11\.1 \|")
    lost = quoted(report, r"\| M1 logistic regression \| (-[\d.]+) \| -25\.4 to \+20\.5 \|")
    assert lead == f"{100 * (train['M1']['main'] - train['R1']['main']):.1f}"
    assert lost == f"{100 * (tune['M1']['main'] - tune['R1']['main']):.1f}"
    crashes = load("reports/phase4_results.json")["main"]["train"]["all_bad"]
    told += [
        f"led by {lead} points",
        "goes from -2.4 to +11.1,",
        f"behind by {lost.lstrip('-')} points, and that can be luck too (-25.4 to +20.5)",
        f'"your risk is {100 * high[0]["rate"]:.0f}%"',
        f"two models and {crashes:.0f} crashes",
    ]
    return told


def readme_data() -> list[str]:
    """What the README says about the data, the phases and the checks."""
    size, audit = "reports/phase2_data_quality.md", "reports/price_audit.md"
    three, state = "reports/phase3_jumps.md", "docs/PROJECT_STATE.md"
    four, seven = "docs/phases/phase_04.md", "docs/phases/phase_07.md"
    first = quoted(three, r"Version 1\.0\.0 found ([\d,]+) jumps")
    second = quoted(three, r"Version 1\.1\.0-rc1 found ([\d,]+)")
    last = quoted(three, r"find \*\*([\d,]+) jumps")
    added = quoted(state, r"added no-trade rows, marked \| ([\d,]+)")
    stopped = quoted(size, r"Found\.\*\* (\d+) companies are labelled stopped")
    agree = float(quoted(audit, r"\| ([\d.]+)% of 3,196,441 agree"))
    doubtful = load("config/definitions.yaml")["price_break"]["doubtful_days"]["rows"]
    windows = quoted(four, r"yes, ([\d,]+) windows, 0 differences")
    answers = quoted(seven, r"agrees \| ([\d,]+) answers, 0 differences")
    shuffles = quoted("docs/phases/phase_06.md", r"give luck \| ([\d,]+) shuffles: 20\.0%")
    rules = quoted("docs/phases/phase_01.md", r"\| definitions \| (\d+) \|")
    cut = quoted("docs/phases/phase_02.md", r"I reported 15 companies cut in two\. .* is (\d+)\.")
    fell = quoted("docs/phases/phase_02b.md", r"looked as if it fell (\d+)% on a day")
    assert int(quoted(seven, r"([\d,]+) tests now").replace(",", "")) > 1100
    assert len(load("reports/phase5_features.json")["facts"]["crash_set"]) == 12
    return [
        quoted(state, r"rows in the clean dataset \| ([\d,]+)") + " rows",
        quoted(state, r"on every trading day \| ([\d,]+)") + " are real trading days",
        quoted(state, r"\| stocks \| 3,804: ([\d,]+) companies") + " companies",
        f"marks {added} days without a trade",
        f"{int(agree * 10) / 10}% of daily moves agree",
        f"{stopped} companies stopped trading",
        f"On {doubtful} days our adjustment",
        f"{rules} rules, each with a test",
        quoted("docs/phases/phase_02.md", r"for each of (\d+) years \| 0 problems")
        + " years built",
        f"we reported 15 companies cut in two. It was {cut}",
        f"one seem to fall {fell}% in a day",
        f"| {last} jumps |",
        f"so {first} jumps were found at first",
        f"{windows} outcome windows with 0 differences",
        f"{answers} model answers with 0 differences",
        f"{shuffles} times which jump crashed",
        f"The first list had {first} jumps, the second {second}, the locked one {last}.",
        "more than 1,100 tests",
    ]


def tour() -> list[str]:
    """What the guided tour says about its real share, and about the result."""
    story, card = "docs/phase4_explained.md", "docs/phase5_explained.md"
    start = quoted(story, r"close went from ([\d.]+) on 2017-12-11 to 33\.55 on 2018-01-23")
    jump = quoted(story, r"close went from 20\.80 on 2017-12-11 to ([\d.]+) on 2018-01-23")
    entry = quoted(story, r"Entry is its close, \*\*([\d.]+)\*\*")
    low = quoted(story, r"On 2018-01-31 the close was ([\d.]+)\.")
    sold = quoted(story, r"sells\*\* one day later at ([\d.]+)\.")
    end = quoted(story, r"On 2018-03-08, trading day 28 after entry, the close was ([\d.]+)\.")
    market = quoted(story, r"The middle small stock gained ([\d.]+)%")
    busy = quoted(card, r"\*\*([\d.]+) times\*\*: `turnover_multiple`")
    usual = quoted(card, r"Its normal trading is \*\*([\d.]+)\*\* times")
    rise, line = float(jump) / float(start) - 1, f"{0.6 * float(entry):.2f}"
    assert float(low) <= 0.9 * float(entry) and float(end) <= float(line)
    facts = load("reports/phase4_results.json")
    crash, tune = facts["main"]["together"], load("reports/phase7_models.json")["tune"]["all"]
    n, bad, rate = f"{crash['jumps']:,}", f"{crash['bad']:.0f}", percent(crash["rate"])
    windows = quoted("docs/phases/phase_04.md", r"yes, ([\d,]+) windows, 0 differences")
    found = quoted("reports/phase3_jumps.md", r"find \*\*([\d,]+) jumps")
    return [
        "about 90 of 100 jumps did not",
        f"closing price was **Rs {jump}**",
        f"when it cost **Rs {start}**",
        f"from {start} to {jump}: **{points(rise)}%**",
        f"{100 * rise:.1f} minus {market}: **{100 * rise - float(market):.1f} points**",
        f"one of {found} in 2012 to 2021",
        f"closing price, Rs {entry}",
        f"{entry} x 0.60 = **Rs {line}**",
        f"closed at {low}, more than 10% under entry",
        f"sells at {sold}, a loss of {percent(1 - float(sold) / float(entry))}",
        f"closed at {end}, under",
        f"| Rs {jump} |",
        f"| {percent(rise)} |",
        f"| {busy} times |",
        f"| {usual} times |",
        f"one of {n} jumps that could be compared, and one of **{bad}** that crashed. "
        f"{bad} of {n} is **{rate}**",
        f"averages: **{percent(crash['match_rate'])}**",
        f"The difference is {points(crash['difference'])} points",
        f"from {gap(crash['difference_range'])}.",
        f"share price held {percent(tune['lines']['R1']['main'])} of the crashes",
        f"by the model held {percent(tune['lines']['M1']['main'])}",
        f"{windows} windows, 0 differences",
        f"in {len(facts['fakes']['sets'])} tries",
        quoted("reports/phase2_data_quality.md", r"### (12)\. A few actions") + " problems",
    ]


def rule_numbers() -> set[str]:
    """Numbers of the locked rules, in the way a page writes them."""
    rules = load("config/definitions.yaml")
    fall, limit = rules["outcome"]["crash_fall"], rules["price_limit"]["levels"]
    return {
        f"{100 * rules['jump']['own_threshold']:.0f}%",
        f"{100 * rules['jump']['excess_threshold']:.0f}",
        f"{rules['jump']['return_days']}",
        f"{rules['outcome']['window_days']}",
        f"{100 * fall:.0f}%",
        f"{100 * rules['outcome']['decision_fall']:.0f}%",
        f"{100 * limit[0]:.0f}%",
        f"{100 * limit[1]:.0f}%",
        f"{rules['small_stock']['min_raw_close']:.0f}",
        "500",  # The list of the 500 most traded securities.
        "95%",  # The name of the ranges.
        "0",
    }


# Numbers that are no result: examples of the word list, steps, and time and space measured by hand.
PLAIN = {
    "README.md": {
        *("10", "20", "5", "4"),  # steps, facts, matches, from 4% to 10%
        *("4%", "6", "5B", "2b", "12", "50%"),  # the same example, phases, facts of the model
        *("100", "170", "40", "45", "9", "60", "95"),  # examples of the word list
        *("65", "53"),  # the made-up story, worked out in a test of its own
        *("20%", "26%", "80"),  # luck, and the lines of the rule
        *("33.55", "11", "24", "2.5", "3.12"),  # the example, Windows, memory, Python
        *("1", "2", "3", "7"),
    },
    "docs/START_HERE.md": {
        *("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "15", "20"),
        *("100", "80", "90", "24", "31", "23"),  # a split, the rule, days before, dates
    },
}
MEASURED = re.compile(r"\b(?:about )?\d+(?:\.\d+)? (?:GB|hours?|minutes?|seconds)\b")
YEAR = re.compile(r"(?<![\d,.])20[12]\d(?!\d|,\d)")


def without(page: str, told: list[str]) -> str:
    """The page without links, code, years, measured times, and every sentence already checked."""
    text = re.sub(r"```.*?```", " ", (ROOT / page).read_text(encoding="utf-8"), flags=re.S)
    text = " ".join(text.split())
    for one in sorted(told, key=len, reverse=True):
        text = text.replace(one, " ~ ")
    text = re.sub(r"\]\([^)]*\)|`[^`]*`|\b\d+\. (?=\[)", " ", text)
    return YEAR.sub(" ", MEASURED.sub(" ", text))


CHECKED = {
    "README.md": [*readme_outcomes(), *readme_contest(), *readme_data()],
    "docs/START_HERE.md": tour(),
}


@pytest.mark.parametrize("page", PAGES)
def test_every_result_on_the_page_is_that_of_the_reports(page: str) -> None:
    text = text_of(page)
    assert [one for one in CHECKED[page] if one not in text] == []


@pytest.mark.parametrize("page", PAGES)
def test_no_other_number_stands_on_the_page(page: str) -> None:
    left = re.findall(r"\d[\d,.]*\d%?[a-zA-Z]?|\d%?[a-zA-Z]?", without(page, CHECKED[page]))
    assert sorted(set(left) - PLAIN[page] - rule_numbers()) == []


def test_a_wrong_number_is_noticed() -> None:
    text = text_of("README.md")
    wrong = text.replace("**9.8%**", "**9.7%**")
    assert wrong != text
    assert any(one not in wrong for one in CHECKED["README.md"])


def test_the_made_up_story_is_worked_out_right() -> None:
    limit = load("config/definitions.yaml")["price_limit"]["levels"][1]
    assert load("config/definitions.yaml")["jump"]["own_threshold"] <= 65 / 40 - 1
    assert f"the price is Rs {65 * (1 - limit) ** 4:.0f}," in text_of("README.md")


def anchors(page: Path) -> set[str]:
    """The names GitHub gives to the headings of a page."""
    text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
    plain = [
        re.sub(r"\[([^]]*)\]\([^)]*\)|[`*]", r"\1", h) for h in re.findall(r"(?m)^#+ (.+)$", text)
    ]
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in plain}


def readmes() -> list[Path]:
    """Every README of the repo, and the guided tour."""
    parts = ["agent", "api", "config", "docs", "mcp_server", "reports", "src", "tests", "web"]
    inside = [one for part in parts for one in (ROOT / part).rglob("README.md")]
    return [ROOT / page for page in PAGES] + [p for p in inside if "node_modules" not in p.parts]


def test_every_link_inside_the_repo_leads_somewhere() -> None:
    broken = []
    for page in readmes():
        text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
        for link in re.findall(r"\]\(([^)\s]+)\)", text):
            if link.startswith("https://"):
                continue
            name, _, anchor = link.partition("#")
            target = (page.parent / name).resolve() if name else page
            if not target.exists() or (anchor and anchor not in anchors(target)):
                broken.append(f"{page.relative_to(ROOT).as_posix()}: {link}")
    assert broken == []


def test_each_folder_readme_names_its_files() -> None:
    missing = []
    for page in readmes()[2:]:
        text = page.read_text(encoding="utf-8")
        for one in page.parent.iterdir():
            hidden = one.name.startswith((".", "__")) or one == page
            if one.is_file() and not hidden and one.name not in text:
                missing.append(one.relative_to(ROOT).as_posix())
    assert missing == []
