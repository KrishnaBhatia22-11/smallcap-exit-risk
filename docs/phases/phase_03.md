# Phase 3: find and check the jumps

Date: 2026-12-31. The owner was away and had approved the runs, the rule changes, the lock and the push in advance.
Phase 4 is not approved.

## Goal and gate result

Goal: run the jump rule on real data for the first time, and try hard to prove the list of jumps wrong.

**Gate: passed for rules version `1.1.0`, which is now locked** (tag `definitions-v1.1.0`).

| condition | result |
|---|---|
| at least 300 train and tune jumps | 3,497 |
| from at least 150 stocks | 1,241 |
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
4. With a new market rule, version `1.1.0-rc1` found 3,634 jumps. 418 of them still rose less than 50%, because the
   market fell and they did not.
5. The owner approved three last changes: a jump must also rise 50% itself, every demerger leaves the main results,
   and 134 days with doubtful prices count as price breaks.
6. We wrote the reasons and new guesses, committed them, and ran `1.1.0-rc2`: 3,497 jumps.
7. A fresh reviewer found nothing serious. We locked the rules as `1.1.0` with no other change, ran everything
   again, and got the same list.

Every older result is still in Git, unchanged.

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

## The three last changes

| change | why | effect on train and tune |
|---|---|---|
| the stock itself must rise 50% too | a stock that rises 30% while the market falls 25% did not rise sharply | 437 jumps left, 300 joined |
| every demerger leaves the main results | a price check found 3 to 6 of 98 adjustments that look or may be wrong | 3 jumps have one in their 30 days |
| 134 doubtful days count as price breaks | a price check found that our adjustment there is wrong or may be wrong | 2 jumps have one in their 30 days |

The last two do not change the list of jumps. They only decide which jumps stay out of the main results. More can
leave in Phase 4, if such a day lies in the 60 days after entry. We did not look.

## What was built

- The command `exitrisk jumps`: finds the jumps, runs every check, writes the report, ten charts and a check file.
- A second program that finds the jumps from the text of the rules, with other tools.
- A future test that cuts the real data after a day and works everything out again.
- Checks of the worked-out price limits against limits that do not exist.
- A hunt for false jumps, with nine marks.
- A sealed file for the test period, with a guard on the test prices too.
- The new market rule, the Rs 10 line, the own-rise rule, and a comparison of all three lists.
- The list of doubtful days, read with a checksum, and two marks for results "with and without".
- A summary of the price audit, and a roadmap.

## Files and their purpose

| file | purpose |
|---|---|
| `src/exitrisk/jumps/market.py` | the new market return |
| `src/exitrisk/jumps/build.py`, `seal.py` | the jump files, the sealed file and its guard |
| `src/exitrisk/jumps/problems.py` | events inside the 30 days before a jump |
| `src/exitrisk/jumps/periods.py` | train, tune, test, and the group for trapped results |
| `src/exitrisk/checks/` | every check, see its README |
| `src/exitrisk/reporting/jumps.py` | the command and the report |
| `config/definitions.yaml` | the rule numbers, version `1.1.0`, locked |
| `config/doubtful_days_v1.csv` | 134 days on which our prices are doubtful, with the evidence |
| `src/exitrisk/clean/doubtful.py`, `build_mark.py` | reads that list, and stamps the event files with the rules that made them |
| `src/exitrisk/jumps/marks.py` | the marks "seen late" and "heavy only through cheap locked days" |
| `config/data.yaml` | settings of the checks, the guesses and the limits of the warning signs |
| `reports/phase3_jumps.md` | all results |
| `reports/phase3_charts/`, `reports/phase3_manual_check.csv` | the owner's ten jumps |
| `reports/phase3_rules_1.0.0/`, `phase3_rules_1.1.0-rc1/` | the runs of the older rules, unchanged |
| `reports/price_audit.md` | what the price check compared, and what we may claim |
| `docs/ROADMAP.md` | the plan for all phases |
| `reports/phase2_price_check_web.md` | 10 of the 20 price rows, compared by the planning chat |
| `docs/phase3_explained.md` | everything in simple words, with one real train jump |

## How it works

1. **Is it small?** The stock must count as small 30 trading days before.
2. **Its own rise.** Adjusted close now, divided by the adjusted close 30 trading days earlier, minus 1.
3. **The market.** The middle 30-day return of all stocks that were small then and trade now.
4. **The jump.** The stock rose 0.50 or more itself, and rise minus market is 0.50 or more too, on a day with a trade.
5. **The wait.** The next jump of the same stock comes at least 61 trading days later, and only after a day on which
   point 4 was false.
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
| doubtful days are price breaks | correct the prices | no notice proves the right number, so a correction would be invented |
| comparison stocks must stay under 0.50 excess | the new two-part test for them too | a stock that beat the market by 60% is not a calm one to compare with |
| results with and without late and cheap-lock jumps | leave them out | that would be a choice made to look better |
| count warning signs by written line | by table row | two lines have two rows each |

The full list is in `docs/decisions.md`. Two questions for the owner, 44 and 45, are in `docs/open_decisions.md`.

## Real results

Everything here comes from `reports/phase3_jumps.md`, made by code. Train and tune only, unless noted.

**The three versions side by side**

| | 1.0.0 | 1.1.0-rc1 | 1.1.0 |
|---|---|---|---|
| jumps, train and tune | 5,025 | 3,634 | **3,497** |
| jumps, train | 3,380 | 2,518 | 2,414 |
| jumps, tune | 1,645 | 1,116 | 1,083 |
| different stocks | 1,394 | 1,256 | 1,241 |
| rose less than 50% themselves | 1,618 | 418 | 0 |
| average market return over 30 days | -6.1% | 0.3% | 0.3% |
| jumps, test, counts only | 2,914 | 2,109 | 1,988 |

| on the same stock and day | stayed | left | joined |
|---|---|---|---|
| 1.0.0 to 1.1.0-rc1 | 1,496 | 3,529 | 2,138 |
| 1.1.0-rc1 to 1.1.0 | 3,197 | 437 | 300 |

Many of these can be the same rise seen on another day. We do not count how many, because that would use prices after
a jump day.

**By year, train and tune**

| year | 1.0.0 jumps | stocks | rc1 jumps | stocks | **1.1.0 jumps** | stocks |
|---|---|---|---|---|---|---|
| 2012 | 209 | 193 | 170 | 158 | 164 | 153 |
| 2013 | 261 | 235 | 200 | 184 | 182 | 170 |
| 2014 | 713 | 548 | 541 | 438 | 533 | 433 |
| 2015 | 611 | 465 | 459 | 372 | 446 | 362 |
| 2016 | 538 | 419 | 402 | 332 | 383 | 320 |
| 2017 | 634 | 504 | 443 | 368 | 439 | 365 |
| 2018 | 301 | 271 | 217 | 202 | 194 | 181 |
| 2019 | 113 | 104 | 86 | 78 | 73 | 69 |
| 2020 | 864 | 634 | 593 | 476 | 566 | 457 |
| 2021 | 781 | 661 | 523 | 461 | 517 | 455 |

2012, 2019 and 2021 are part-years.

**Test period, counts only**

| year | 1.0.0 jumps | stocks | rc1 jumps | stocks | **1.1.0 jumps** | stocks |
|---|---|---|---|---|---|---|
| 2022 | 698 | 553 | 524 | 442 | 494 | 423 |
| 2023 | 652 | 535 | 460 | 398 | 455 | 394 |
| 2024 | 912 | 701 | 648 | 545 | 623 | 530 |
| 2025 | 423 | 375 | 312 | 279 | 276 | 250 |
| 2026 | 229 | 224 | 165 | 160 | 140 | 139 |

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
| second program, with the dropped jumps | 3,868 against 3,868, 0 differences |
| future test | 200 jumps and 200 ordinary stock-days, 360 cuts, 0 answers changed |
| two builds | 6 files, identical |
| a problem inside the 30 days | 9 jumps: 4 price breaks, 3 demergers, 2 rights issues |
| of these, because of a doubtful day or a demerger | 5 jumps. For 4 of them it is the only reason |
| a buyback, marked | 1 jump |
| one day gave 80% or more of the rise | 3 jumps |
| 10 or more days without a trade | 9 jumps |
| raw close under Rs 10 | 166 jumps |
| seen late | 121 jumps |
| no mark at all | 3,149 jumps |
| busiest 3 months | 8.1% of the jumps, out of 107 months |
| most frequent 10 stocks | 2.9% of the jumps |
| main, cheap and early group for trapped results | 2,751, 139 and 607 |
| heavy activity at 3 times | 43.3% |
| heavy only because of locked days under Rs 10 | 78 jumps, 37 of them in the main group |
| at least one comparison stock, and five | 99.4%, and 96.7% |
| at thresholds 0.40, 0.50 and 0.75 | 4,395, 3,497 and 1,451 |
| warning signs written in advance | 1 of 13 lines went off: the fake price limits |

**Guesses.** Of the 13 last guesses, 11 were right. We guessed too few jumps: 3,280 to 3,450 for train and tune, and
2,230 to 2,370 for train alone. We had expected that some jumps would join on another
day, but not 300 of them.

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
136 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 90 source files
(exit code 0)

> uv run pytest
........................................................................ [ 11%]
........................................................................ [ 23%]
........................................................................ [ 35%]
........................................................................ [ 46%]
........................................................................ [ 58%]
........................................................................ [ 70%]
........................................................................ [ 81%]
........................................................................ [ 93%]
........................................                                 [100%]
616 passed in 33.29s
(exit code 0)
```

## Problems and fixes

### Mistakes in the rules

- **The market line of version 1.0.0 ran too low.** Described above. All automatic checks had passed, because both
  programs followed the same wrong idea. Found by asking a simple question about the result.
- **A jump could be a stock that hardly rose.** After the market fix, 418 jumps still rose less than 50% themselves.
  The market had fallen and they had not. We had written this down as a warning sign, and the owner changed the rule.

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
- **The last round, on the code for version 1.1.0.** 238 mistakes were tried, 215 of them still fit the code, and my
  tests missed 10. Two of these change nothing. For the other 8 I added tests. The third reviewer tried 45 more, and
  11 got through. The worst: the marks "late" and "cheap locks" could have been saved wrongly without a test noticing,
  because the made-up market has no such jump. The saved marks were right. On the locked code all 238 were tried
  again: 23 no longer fit, 213 are caught, and the 2 that are left change nothing. 18 more, on what the reviewer found, are all caught.
- **Old events could meet new rules.** Nothing stopped `exitrisk jumps` from using event files that were built with
  another list of doubtful days. The third reviewer found it. The files now hold a checksum of the rules.
- **"Probably wrong" was too strong** for the 134 doubtful days. 84 of them have weak evidence only.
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
- **The third reviewer** got the same ban, and reported no price after a jump day. Two whole files were loaded before
  the rows from 2022 on were filtered out: the calendar and the list of doubtful days. Neither holds a jump.
- **Mine, while reading the price audit:** its text names some companies with a data error between 2022 and 2026, and
  how far their price moved on that day. The owner had asked me to read it. They are not jumps, and were used for
  nothing but the list of doubtful days.

### What the reviewers could not break

All three wrote the rules again from the text. The third one compared 3,868 jumps, 17,154 matches, every mark and every
flag, and rebuilt both older lists. There was no difference.

## Limits

- **3,497 jumps are not 3,497 separate pieces of evidence.** They come in waves.
- The checks show that the code follows the rule. They cannot show that the prices are right. A script compared the
  prices with NSE's own files and with Yahoo Finance. Neither is fully independent of our data, and Yahoo has few of
  the companies that stopped trading (`reports/price_audit.md`).
- The rules were changed twice after a first count. No outcome was known, but it is still a change after a look at data.
- 121 jumps are seen late. Phase 4 must show every main result with and without them. The mark misses two kinds of
  late jump, see open decision 44.
- Price limits are worked out from prices and never certain. Under Rs 10 they are doubtful, and 330 main jumps were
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
It can be. We had seen the number of jumps, but no crash or other ending, so we could not know if a change would
help our answer. We wrote the reason and new guesses first, committed them, and kept both old runs for everyone to
see. Now the rules are locked. After the first outcome is seen, a change needs a new version next to the old results.

**3. How do you know that no jump uses the future?**
We cut the real data after 360 days, calculated again, and compared 400 answers. None changed. It cannot test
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

## Lock

- `config/definitions.yaml` of `1.1.0` and of `1.1.0-rc2` differ in one line, the version
- the commit of the lock, `c37ab2e`, changes that line, its test and texts. No code
- a full run on that commit gave the same jumps, dropped jumps, matches, market returns and test counts as
  `1.1.0-rc2`, row by row
- the tag `definitions-v1.1.0` points to `c37ab2e`. No older tag was moved

## Next step

Stop. The rules are locked. Before Phase 4:

1. The owner answers open decisions 44 and 45, because a change to a rule is only possible before the first outcome.
2. The owner looks at the ten charts, with the 5 steps in `docs/phase3_explained.md`.
3. Phase 4 needs its own plan and approval.
