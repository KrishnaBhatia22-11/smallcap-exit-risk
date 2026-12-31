# Phase 2: build the clean dataset, 2012 to 2026

Date: 2026-12-31. The owner was away and had approved the phase in advance.

## Goal and gate result

Goal: turn the source files into one clean, checked table for 2012 to 2026, without calculating any
study result.

**Gate: passed except manual price check.** Every automatic check passes. The owner still has to compare
20 random rows in `reports/phase2_manual_check.csv` with another source by hand.

No jump, locked day, crash, trapped case, exit gap or rate was calculated, not even as a quick check.

## What was built

- A download of all years, with every checksum verified.
- One table with one row per stock and trading day, saved as one Parquet file per year.
- A calendar, a list of stocks, a checked list of corporate actions and a list of events.
- One command, `uv run exitrisk panel`, that builds, checks and reports.
- A quality report with 12 problems, worst first.
- 20 random rows for the owner to check by hand.
- A README in every folder, and a data dictionary.

## Files and their purpose

| file | purpose |
|---|---|
| `src/exitrisk/clean/build.py` | builds the dataset one year at a time |
| `src/exitrisk/clean/corporate.py` | matches actions to stocks and checks the adjustment |
| `src/exitrisk/clean/sessions.py` | marks weekend and short sessions |
| `src/exitrisk/clean/verify.py` | checks the result against the source; picks the manual rows |
| `src/exitrisk/clean/memory.py` | measures the most memory used |
| `src/exitrisk/reporting/quality.py` | the `panel` command and the quality report |
| `src/exitrisk/clean/identity.py`, `calendar.py`, `security.py` | from Phase 1, extended |
| `tests/test_panel.py` | builds the whole dataset from a tiny fake download |
| `docs/panel_schema.md` | every column explained |
| `reports/phase2_data_quality.md` | counts and problems |

## How it works

1. A first look reads every year once and keeps only small summaries: which symbol used which ISIN and
   when, and which days the market was open.
2. Each symbol and ISIN pair gets a `stock_id`. Doubtful pairs are listed, not linked.
3. Each corporate action is matched to a stock that existed on its date.
4. Then the years are built one by one. The last row of each stock is handed to the next year, so a gap
   over New Year is filled correctly.
5. The real change of the adjustment factor is compared with what the notice says it should be.
6. The result is compared with the source files. If one check fails, the command stops with an error.

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| added rows have empty prices | copy the last price into all price columns | they must never look like real trades |
| companies cut in two are listed, not joined | join them by company code | the approved rule does not allow it, and joining flatters the results |
| an action is "adjusted" only if the numbers agree | trust the type of action | a notice is not proof |
| tiny-price breaks are reported, and the rule is unchanged | change the rule | only the owner changes rules |
| one DVR is named in the config | trust its ISIN | the owner excluded DVRs |
| memory is measured with a Windows call | add a package | no new packages |

Eight new questions for the owner are numbers 18 to 25 in `docs/open_decisions.md`.

## Real results

Source: `reports/phase2_data_quality.md`, made from the pinned dataset version. These describe the data.
There are no study results: jump rate [X], crash rate [X], trapped rate [X].

| fact | value |
|---|---|
| rows | 6,863,438 |
| real trades | 6,620,195 |
| added no-trade rows | 243,243 |
| stocks | 3,819, of which 3,197 are companies |
| trading days | 3,677, from 2012-01-02 to 2026-10-30 |
| weekend or short sessions | 29, all kept |
| raw and adjusted 2012 | equal in all 379,065 rows and 11 columns |
| first possible jump day | 2012-05-09, the 90th trading day |
| company price breaks | 2,031, of which 1,974 follow a price of Rs 0.50 or less |
| companies silent for more than 60 days at the end | 563 |
| companies cut in two | 70 |
| build time and memory | about 10 seconds and 2.4 to 2.5 GB at most |

| year | trading days | rows | real trades | added rows | stocks |
|---|---|---|---|---|---|
| 2012 | 252 | 392,352 | 379,065 | 13,287 | 1,601 |
| 2013 | 250 | 393,240 | 352,115 | 41,125 | 1,603 |
| 2014 | 244 | 384,547 | 366,370 | 18,177 | 1,601 |
| 2015 | 248 | 388,616 | 369,708 | 18,908 | 1,662 |
| 2016 | 247 | 399,679 | 383,076 | 16,603 | 1,689 |
| 2017 | 248 | 413,218 | 396,376 | 16,842 | 1,742 |
| 2018 | 246 | 420,648 | 406,387 | 14,261 | 1,755 |
| 2019 | 245 | 423,735 | 408,521 | 15,214 | 1,805 |
| 2020 | 252 | 444,415 | 428,336 | 16,079 | 1,863 |
| 2021 | 248 | 459,300 | 445,386 | 13,914 | 2,019 |
| 2022 | 248 | 494,930 | 481,855 | 13,075 | 2,121 |
| 2023 | 246 | 519,239 | 505,879 | 13,360 | 2,256 |
| 2024 | 249 | 561,207 | 547,291 | 13,916 | 2,420 |
| 2025 | 249 | 606,819 | 594,690 | 12,129 | 2,653 |
| 2026 | 205 | 561,493 | 555,140 | 6,353 | 3,044 |

Real trades equal the source rows in every year. There is no difference to explain.

**INFIBEAM and VERTOZ.** Their factors near 10 are right. Both later joined 10 shares into 1, so old
prices are multiplied by 10 to compare with today's. INFIBEAM is now called CCAVENUE. Its change on
2026-10-19 was worked out by the publisher from the price step, not from a notice.

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
90 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 55 source files
(exit code 0)

> uv run pytest
........................................................................ [ 31%]
........................................................................ [ 62%]
........................................................................ [ 93%]
................                                                         [100%]
232 passed in 4.26s
(exit code 0)
```

Other checks that were run:

| check | result |
|---|---|
| 9 checks against the source, for each of 15 years | 0 problems |
| recount of every row with pyarrow and plain Python, no project code | same rows, stocks, days and breaks; 0 differences |
| five builds in a row | identical files |
| build with 2 threads and with 16 | identical files |
| fresh clone, with every file downloaded again | data files byte-identical, all checks pass |
| 11 deliberate mistakes put into a copy of the code | all 11 caught by the tests |

## Problems and fixes

### Found by me

- My own check joined on a column name that exists twice and reported 2,676 false problems. Fixed.
- A split filed together with a bonus used only the split ratio, so 21 actions were wrongly "unclear".
- Actions after a stock's last trade, such as mergers, were dropped from the events.
- Reading year by year cut identity stretches at 31 December. The report listed 204 doubtful pairs
  instead of 51, and 2 actions lost their stock. No `stock_id` was wrong. I found it because two counts
  did not agree.
- The identity table had ties in random order. Fixed before it could change a file.

### Found by a fresh reviewer

- **High.** I reported 15 companies cut in two. The right number is 70. Long gaps were not listed.
- **Medium.** GATECHDVR counted as an ordinary company.
- **Medium.** My report said that tiny-price breaks could make the rates too low. The data shows they
  cannot remove any jump, because such cheap stocks cannot jump under the rules.
- **Medium.** I blamed missing adjustments for all 57 other breaks. 30 of them follow a long silence and
  may be real moves.
- **Medium.** Five parts of the code could be broken without a test failing. They now have tests.
- **Low.** Two dividends of DTIL were matched to another company.
- **Low.** The top-500 list includes the turnover of its own first day. The data card said otherwise.

The reviewer also confirmed the carried prices, event days and price breaks with separate code.

## Limits

- An added no-trade row does not prove that nobody could sell. The source may have left the row out.
- The reason why a stock stopped trading is not in the data.
- Price limits are not in the data.
- No price has been compared with another source yet. That is the manual check.
- The build works year by year, but memory still reaches 2.4 to 2.5 GB. With 2 threads instead of 16 it needs
  about 1.2 GB.
- The GitHub workflow has never run, because nothing has been pushed.

## Interview questions

**1. Why do you need your own `stock_id`?**
A split usually gives a company a new ISIN, and a rename gives it a new symbol. Neither follows a stock
through time. My `stock_id` links them when the company code matches and the gap is at most 30 days.

**2. Why add rows for days without a trade?**
The study asks if holders could sell. A day without a trade is part of the answer, so it must be
visible. The rows are marked and have no prices, so they cannot be mistaken for trades.

**3. How do you know the dataset is right?**
I compared every row with the source, then counted everything again with a different tool and no shared
code. I also put mistakes into a copy of the code to see if the tests notice. A check against an
outside source is still open.

**4. What is the most dangerous problem in this data?**
Silence looks like failure. 563 companies stopped trading, but some merged and at least 70 came back
under a new code. Counting all of them as failures would make the results look worse than the truth.

**5. How could this dataset leak the future into a model?**
An added row exists only because the stock traded again later. Adjusted price levels contain later
splits. The list of stocks knows the last trading day. The schema lists all such columns.

## Run it again

```powershell
uv sync
uv run exitrisk download --years 2012-2026
uv run exitrisk download --years 2012,2024 --raw
uv run exitrisk panel
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
uv run exitrisk word docs/phases/phase_02.md
```

## Next step

The owner checks the 20 rows by hand and answers the open decisions. Then the rules can be locked as
`definitions-v1`. Phase 3 starts only after approval.
