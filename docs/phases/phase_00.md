# Phase 0: project setup and data profile

Date: 2026-12-31.

## Goal and gate result

Goal: set up the project and prove the data can be used, without calculating any study result.

**Gate: passed, with open problems.** The files download, their checksums match, and the prices are
clean and complete enough to continue. The data also needs new rules in Phase 1, mainly for
unadjusted price breaks and for securities that are not companies.

## What was built

- A Python 3.12 project managed by uv, with a fixed list of package versions.
- A downloader that gets a pinned version, checks every file and never downloads twice.
- A coverage command that finds the dataset's real first and last dates.
- A profiler that checks the files and answers questions 6a to 6g with real rows.
- A converter from Markdown to Word.
- Tests, commit hooks and a GitHub workflow.

## Files and their purpose

| file | purpose |
|---|---|
| `config/data.yaml` | dataset version, file names and check settings |
| `src/exitrisk/cli.py` | the four commands |
| `src/exitrisk/ingest/download.py` | list, download, verify, write the manifest |
| `src/exitrisk/ingest/coverage.py` | real first and last dates, latest usable jump day |
| `src/exitrisk/ingest/checks.py` | small checks: duplicates, bad prices, missing days, price breaks |
| `src/exitrisk/ingest/answers.py` | answers to 6a to 6g |
| `src/exitrisk/ingest/profile.py` | builds the report |
| `src/exitrisk/ingest/markdown.py` | writes tables |
| `src/exitrisk/reporting/word.py` | makes the Word file |
| `reports/data_manifest.json` | size and checksum of every file |
| `reports/data_coverage.json` | dates of the whole dataset |
| `reports/phase0_data_profile.md` | the full data profile |

## How it works

1. `download` reads the pinned version from the config and asks Hugging Face for its file list.
2. It stops if a wanted file is not in that list.
3. A file already on disk with the right size and SHA-256 is skipped. Any other file is downloaded
   and checked. If the checksum is wrong, the file is deleted and the command stops.
4. `coverage` reads only the date columns of the first and last yearly files.
5. `profile` reads the local files, runs each check and writes one report.

## Decisions and rejected options

The full list is in `docs/decisions.md`. The most important ones:

| choice | rejected | why |
|---|---|---|
| pin one dataset version | always use the newest | results must be repeatable |
| compare all raw values once | trust the column names | names do not prove values |
| keep the demerger decision, marked "to be confirmed" | change it | only the owner changes decisions |
| estimate nothing for missing rows | guess a split | there is no evidence for a guess |

## Real results

Everything here is for NSE 2024 and comes from `reports/phase0_data_profile.md`, unless it says
otherwise. No jumps, crashes or study returns were calculated.

| fact | value |
|---|---|
| price rows | 547,291 |
| symbols | 2,437 |
| trading days | 249, from 2024-01-01 to 2024-12-31 |
| series | EQ 467,396, BE 74,144, BZ 5,751, SM 0, ST 0 |
| company shares, funds or ETFs, rights entitlements, DVR | 2,129, 251, 54, 3 symbols |
| duplicates, impossible prices, zero-volume rows | 0, 0, 0 |
| symbols with missing days between first and last row | 138, with 6,714 missing days |
| symbols whose last row is before 2024-12-31 | 161, including renamed stocks |

### Answers to 6a to 6g

| question | answer |
|---|---|
| a. Is the top-500 list monthly, with 500 each time? | Yes: 195 lists, all with 500. July to September 2011 have no list |
| b. Is only `adj_close` adjusted? | Yes: 0 differences between raw and adjusted files |
| c. What is `prev_close` on ex-dates? | The old price, on all 134 split and bonus ex-dates |
| d. Is `adj_close` always close times factor? | Yes, on all 547,291 rows |
| e. Do rows continue from EQ to BE? | Yes: 821 of 824 moves have no gap; the longest is 3 trading days |
| f. Does symbol history link renamed stocks? | Yes, by ISIN: 43 renames in 2024. But 564 symbols changed ISIN over time |
| g. How many actions? | demerger 11, rights 56, buyback 39, merger 0, other 2 |

### Dates of the whole dataset

From `reports/data_coverage.json`: prices, delivery and actions end on 2026-10-30. The last universe
list starts on 2026-10-01. The latest jump day that always has a full 60-day window is 2026-07-28.

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
34 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 21 source files
(exit code 0)

> uv run pytest
.................................                                        [100%]
33 passed in 0.81s
(exit code 0)
```

A fresh copy of exactly the committed files was also set up with `uv sync --locked`, and its tests
passed.

## Problems and fixes

| problem | fix |
|---|---|
| Printing tables failed with `UnicodeEncodeError: 'charmap' codec can't encode characters`, because Windows did not use UTF-8 | It only hit a throwaway script. Project files are always written as UTF-8 |
| A throwaway script compared `year`, which only the raw file has, and failed with `ColumnNotFoundError` | The project code compares shared columns only and lists the others |
| 44 adjustments seemed to have no action | 40 were filed under a later symbol, so actions are now matched by ISIN and date too. The last 4 were on days with no price row or had both a new name and a new ISIN |
| mypy found 5 unsafe date texts and missing pyarrow types | Dates now go through one helper; pyarrow has a narrow exception |
| A Word test expected "Second" but the file had "2. Second" | The test was changed, because plain numbers are the design: Word's own numbering runs on between lists |
| The report first said weekly trading "is a trading rule" | Reworded: the data shows the pattern, not the reason |
| Claude first said the data covers the whole test period | Wrong. The owner corrected it, and the dates are now measured |

## Limits

- Only 2024 was profiled. Other years may have other problems: [X].
- Raw and adjusted prices were compared for 2024 only.
- The check for unadjusted price breaks uses a limit of 1.5 times, so smaller breaks are not found.
- A missing row can mean "no trade" or "bad row removed". We cannot tell which.
- The kind of security is read from the ISIN pattern, not from an official list.
- The GitHub workflow has never run, because nothing has been pushed.

## Interview questions

**1. Why pin the dataset to a commit instead of downloading the newest version?**
The publisher updates the files. With a fixed version and checksums, anyone can get exactly the same
files and the same results.

**2. How do you know the adjusted file really contains raw prices?**
I compared all 547,291 rows of the 2024 raw and adjusted files in every shared column and found 0
differences. I also checked split days, where `close` drops but `adj_close` uses the factor.

**3. What is the most dangerous data problem you found?**
Price breaks that nobody adjusted. One stock goes from 9.85 to 965.50 with no recorded action. A
jump detector would call that a huge rise, although holders did not gain it.

**4. Why does it matter that the publisher removes zero-volume rows?**
A missing row then has two meanings: nobody traded, or a bad row was removed. The study asks whether
people could sell, so this uncertainty has to be stated.

**5. Why can the last months of data not be used fully?**
An outcome needs up to 65 trading days after the jump. For later jumps we have not seen the ending
yet. Counting them as "no crash" would make the crash rate look too low.

## Run it again

```powershell
uv sync
uv run exitrisk download --years 2024 --raw
uv run exitrisk coverage
uv run exitrisk profile --years 2024
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
uv run exitrisk word docs/phases/phase_00.md
```

## Next step

The owner reviews this record and answers the open questions in `docs/PROJECT_STATE.md`. Phase 1
starts only after approval.
