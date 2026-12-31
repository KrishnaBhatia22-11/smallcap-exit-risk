# Phase 3: find and check the jumps

Date: 2026-12-31. The owner was away and had approved this run and the two rule changes in advance. Phase 4 is not
approved.

## Goal and gate result

Goal: run the jump rule on real data for the first time, and try hard to prove the list of jumps wrong.

**Gate: passed for rules version `1.1.0-rc1`.** The version is not locked. Two owner's checks are open: the ten
charts, and the 10 price rows from 2012 to 2020.

| condition | result |
|---|---|
| at least 300 train and tune jumps | 3,634 |
| from at least 150 stocks | 1,256 |
| spread over several years: 5 years with 10 or more jumps | 10 years |
| the second method agrees | yes, 0 differences |
| the future test passes | yes, 0 answers changed |
| both builds match | yes |
| no outcome was calculated | yes. The command loads no code for outcomes, and stops the gate if it does |
| ruff, format, mypy and pytest pass | yes, see below |

**No entry, crash, trapped case, exit gap, stop or pattern was calculated on real data.** The test period stayed
sealed: only jumps and stocks per year are known.

## The short story

1. We wrote down guesses, warning signs and the method, and committed them.
2. The first run, with rules `1.0.0`, found 5,025 jumps. Every automatic check passed.
3. Then we asked a simple question: if a jump means +50%, why did 1,618 of the jumps rise less than 50%? The market
   line was wrong. It ran far too low.
4. The owner approved a new market rule and a price line of Rs 10 for the main trapped results. The first run
   stays in Git unchanged.
5. We wrote the reasons and new guesses, committed them, and ran again: 3,634 jumps.

## The market mistake, with a small example

Three stocks, three days:

| | day 1 | day 2 | day 3 | all three days |
|---|---|---|---|---|
| stock A | **+10%** | -1% | -1% | +7.8% |
| stock B | -1% | **+10%** | -1% | +7.8% |
| stock C | -1% | -1% | **+10%** | +7.8% |
| middle of the day | -1% | -1% | -1% | linked: **-3.0%** |

Every stock gained 7.8%. The old rule took the middle stock of each day and linked the days, so it said that the
market lost 3.0%. The big rises are never in the middle, so it never saw them. The new rule takes the middle of the
last column.

In the real data, small stocks fell on 51.9% of their days and rose on 45.2%, but an average rise was 2.6% and an
average fall 2.1%. So the old line said -6.1% per 30 days, and the new one says +0.3%. A jump is "stock minus market".
With a line 6 points too low, jumps were too easy.

## What was built

- The command `exitrisk jumps`: finds the jumps, runs every check, writes the report, ten charts and a check file.
- A second program that finds the jumps from the text of the rules, with other tools.
- A future test that cuts the real data after a day and works everything out again.
- Checks of the worked-out price limits against limits that do not exist.
- A hunt for false jumps, with nine marks.
- A sealed file for the test period, with a guard on the test prices too.
- The new market rule, the Rs 10 line, and a comparison of the old and new list.

## Files and their purpose

| file | purpose |
|---|---|
| `src/exitrisk/jumps/market.py` | the new market return |
| `src/exitrisk/jumps/build.py`, `seal.py` | the jump files, the sealed file and its guard |
| `src/exitrisk/jumps/problems.py` | events inside the 30 days before a jump |
| `src/exitrisk/jumps/periods.py` | train, tune, test, and the group for trapped results |
| `src/exitrisk/checks/` | every check, see its README |
| `src/exitrisk/reporting/jumps.py` | the command and the report |
| `config/definitions.yaml` | the rule numbers, version `1.1.0-rc1` |
| `config/data.yaml` | settings of the checks, the guesses and the limits of the warning signs |
| `reports/phase3_jumps.md` | all results |
| `reports/phase3_charts/`, `reports/phase3_manual_check.csv` | the owner's ten jumps |
| `reports/phase3_rules_1.0.0/` | the first run, unchanged, with its counts and a checksum of its list |
| `reports/phase2_price_check_web.md` | 10 of the 20 price rows, compared by the planning chat |
| `docs/phase3_explained.md` | everything in simple words, with one real train jump |

## How it works

1. **Is it small?** The stock must count as small 30 trading days before.
2. **Its own rise.** Adjusted close now, divided by the adjusted close 30 trading days earlier, minus 1.
3. **The market.** The middle 30-day return of all stocks that were small then and trade now.
4. **The jump.** Rise minus market is 0.50 or more, on a day with a trade.
5. **The wait.** The next jump of the same stock comes at least 61 trading days later.
6. **The seal.** Train and tune are worked out from data that ends in 2021. One function reads later prices, writes
   the test jumps into a sealed file and gives back their counts per year.
7. **The checks.** Everything else tries to break the list.

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| middle 30-day return | link daily medians; link daily means | the first drifts down; a mean follows a few extreme stocks |
| keep the first run in Git | overwrite it | nobody can say that a bad result was hidden |
| main trapped results from Rs 10 | drop cheap jumps; pick a price after seeing results | cheap jumps are shown apart, and the price was fixed first |
| a match must be in the same price group | let every match count | doubtful locked days would come back in through the matches |
| compare old and new on the same stock and day only | look for jumps that moved | that uses prices after a jump day |
| jumps that are seen late only get a mark | remove them | that would be a rule change, and only the owner may do that |
| count warning signs by written line | by table row | two lines have two rows each |

The full list is in `docs/decisions.md`. Open questions for the owner are 36 to 43 in `docs/open_decisions.md`.

## Real results

Everything here comes from `reports/phase3_jumps.md`, made by code. Train and tune only, unless noted.

**Old against new**

| | rules 1.0.0 | rules 1.1.0-rc1 |
|---|---|---|
| jumps, train and tune | 5,025 | 3,634 |
| jumps, train | 3,380 | 2,518 |
| jumps, tune | 1,645 | 1,116 |
| different stocks | 1,394 | 1,256 |
| rose less than 50% themselves | 1,618 (32.2%) | 418 (11.5%) |
| average market return over 30 days | -6.1% | 0.3% |
| jumps, test, counts only | 2,914 | 2,109 |

On the same stock and day, 1,496 jumps stayed, 3,529 left and 2,138 joined. Many of these can be the same rise seen
on another day. We do not count how many, because that would use prices after a jump day.

**By year**

| year | old jumps | old stocks | new jumps | new stocks | stayed | left | joined |
|---|---|---|---|---|---|---|---|
| 2012 | 209 | 193 | 170 | 158 | 100 | 109 | 70 |
| 2013 | 261 | 235 | 200 | 184 | 122 | 139 | 78 |
| 2014 | 713 | 548 | 541 | 438 | 198 | 515 | 343 |
| 2015 | 611 | 465 | 459 | 372 | 201 | 410 | 258 |
| 2016 | 538 | 419 | 402 | 332 | 189 | 349 | 213 |
| 2017 | 634 | 504 | 443 | 368 | 183 | 451 | 260 |
| 2018 | 301 | 271 | 217 | 202 | 116 | 185 | 101 |
| 2019 | 113 | 104 | 86 | 78 | 50 | 63 | 36 |
| 2020 | 864 | 634 | 593 | 476 | 209 | 655 | 384 |
| 2021 | 781 | 661 | 523 | 461 | 128 | 653 | 395 |

2012, 2019 and 2021 are part-years.

**Test period, counts only**

| year | old jumps | old stocks | new jumps | new stocks |
|---|---|---|---|---|
| 2022 | 698 | 553 | 524 | 442 |
| 2023 | 652 | 535 | 460 | 398 |
| 2024 | 912 | 701 | 648 | 545 |
| 2025 | 423 | 375 | 312 | 279 |
| 2026 | 229 | 224 | 165 | 160 |

**How often a fake limit matches, for every 100 matches with a real one**

| price | luck rate |
|---|---|
| under Rs 5 | 84.2% |
| Rs 5 to 10 | 11.1% |
| Rs 10 to 20 | 7.2% |
| Rs 20 or more | 3.2% |
| all prices together | 46.0% |

Rs 10 to 20 is under 10%, so the owner's line of Rs 10 stays. This was measured before the new run.

**Other results**

| question | answer |
|---|---|
| second program, with the dropped jumps | 4,029 against 4,029, 0 differences |
| future test | 200 jumps and 200 ordinary stock-days, 358 cuts, 0 answers changed |
| two builds | 6 files, identical |
| a problem inside the 30 days | 4 jumps |
| an adjusted demerger or a buyback, marked | 4 jumps |
| one day gave 80% or more of the rise | 9 jumps |
| 10 or more days without a trade | 9 jumps |
| raw close under Rs 10 | 191 jumps |
| seen late | 133 jumps |
| no mark at all | 3,249 jumps |
| busiest 3 months | 7.7% of the jumps, out of 108 months |
| most frequent 10 stocks | 2.9% of the jumps |
| main, cheap and early group for trapped results | 2,847, 156 and 631 |
| heavy activity at 3 times | 42.4% |
| heavy only because of locked days under Rs 10 | 82 jumps, 38 of them in the main group |
| at least one comparison stock, and five | 99.4%, and 96.5% |
| at thresholds 0.40, 0.50 and 0.75 | 5,478, 3,634 and 1,451 |
| warning signs written in advance | 1 of 10 lines went off: the fake price limits |

**Guesses.** Of the 11 new guesses, 10 were right. One of these was no real guess, because an extra check had already
counted 3,634. The share of the busiest months was guessed too high. Of the 9 first guesses, 6 fit the new list too.

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
126 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 83 source files
(exit code 0)

> uv run pytest
........................................................................ [ 13%]
........................................................................ [ 26%]
........................................................................ [ 39%]
........................................................................ [ 52%]
........................................................................ [ 65%]
........................................................................ [ 79%]
........................................................................ [ 92%]
..........................................                               [100%]
546 passed in 36.44s
(exit code 0)
```

## Problems and fixes

### Mistakes in the rules

- **The market line of version 1.0.0 ran too low.** Described above. All automatic checks had passed, because both
  programs followed the same wrong idea. Found by asking a simple question about the result.

### Mistakes of mine

- **Wrong count of warning signs.** The first report said that 0 of 5 went off. It left out the fake price limits,
  which had gone off. The right count is 1 of 6. A reviewer found it. A test now fails if a written sign is missing.
- **A forbidden sentence in my second report.** It told how many old jumps fell into the wait after a new jump.
  That says something about prices after a jump day. It is not an outcome, and it was used for nothing, but the owner
  had just forbidden it. A reviewer found it. The sentence and its code are gone. It can still be read in Git, in
  commit `07129ae`, because we do not rewrite history.
- **Tests that looked good and were not.** I put deliberate mistakes into a copy of the code. Of the first 63, my
  tests missed 13, mostly because the made-up market never moved. Of 67 in the changed code they missed 7. The
  second reviewer's 46 had 12 survivors, 3 of them in the rate code for Phase 4. In the last round, 131 mistakes still
  fit the code, and all of them are caught.
- An extra check missed a price adjustment right after a day without a trade. Found while fixing something else.
- The text about the test-price guard claimed too much, and one report line said "the list" where only yearly counts
  were compared. Both now do what they say.

### Slips of the reviewers, logged openly

- **The first reviewer** counted jumps that have another jump 5 to 60 days before or after. That used prices after
  some jump days. The run was stopped and the owner was asked. The owner decided that it is not an outcome: it says
  nothing about entry, crash, trapped or exit. The number was not passed on and not looked at.
- **The second reviewer** got the ban in writing. The first script still linked old jumps to new ones on earlier
  days. The automatic check blocked it before it ran. The same reviewer printed the opening price of 9 rows from 2022
  to 2026 from the owner's price check file. They are not jumps, and were used for nothing.

### What the reviewers could not break

Both wrote the rules again from the text. The second one compared 4,029 jumps, 17,796 matches and 2,479 market days
and found no difference.

## Limits

- **3,634 jumps are not 3,634 separate pieces of evidence.** They come in waves.
- The checks show that the code follows the rule. They cannot show that the prices are right. For 2012 to 2020 no
  price has been checked against another source.
- The rule was changed after the first count. No outcome was known, but it is still a change after a look at data.
- 133 jumps are seen late, and 418 come partly from a falling market. Phase 4 should show results without them too.
- Price limits are worked out from prices and never certain. Under Rs 10 they are doubtful, and 329 main jumps were
  under Rs 10 when their rise began.
- The publisher may have corrected factors and lists later. The future test cannot see that.
- The sealed file stops accidents. It does not stop somebody who wants to look.

## Interview questions

**1. Your first run passed every check, and it was still wrong. How did you find the mistake?**
I looked at the jumps and asked if they made sense. A jump should be a rise of about 50%, but a third had risen less.
So the market line had to be low. I compared it with the middle 30-day return and it was 6 points lower. My second
program could not find this, because it followed the same rule. Two programs check the code. Only a sanity check of
the result can test the idea.

**2. Is it not cheating to change a rule after seeing the data?**
It can be. We had seen the number of jumps, but no crash or other ending, so we could not know if the change would
help our answer. We wrote the reason and new guesses first, committed them, and kept the old run for everyone to see.

**3. How do you know that no jump uses the future?**
We cut the real data after 358 days, calculated again, and compared 400 answers. None changed. It cannot test
values that the publisher corrected later, and the report says so.

**4. What is the luck rate, and why does it matter?**
The data has no price limits, so we guess them from prices. We also test limits that do not exist. If these match
as often, a match means nothing. Under Rs 5 they match 84% as often as real ones, so the main trapped results start
at Rs 10.

**5. Why do you put mistakes into your own code?**
A test that never fails proves nothing. I break a copy of the code on purpose and see if a test notices. My first
tests missed 13 of 63 mistakes. That told me exactly which tests to add.

## Commands

```powershell
uv sync
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk word docs/phases/phase_03.md
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

`exitrisk jumps` takes about 20 minutes. It refuses to run if the code or the config is not committed.

## Next step

Stop. The owner looks at the ten charts, checks the 10 open price rows from 2012 to 2020, and answers open decisions
36 to 43. Then the rules can be locked as `1.1.0`. Phase 4 needs its own plan and approval.
