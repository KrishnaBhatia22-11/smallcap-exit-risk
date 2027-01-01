# Phase 4: what happened after the jumps?

Date: 2027-01-01. The owner approved this phase in advance. Phase 5 is not started and not approved.

## Goal and gate result

Goal: run the locked outcome rules, version `1.1.0`, on real data for the first time, and answer one question: **do
stocks crash more often after a jump than similar stocks that did not jump?**

**Answer: yes, in 2012 to 2021.** 9.8% of 3,426 jumps crashed, against 4.4% of similar stocks. The difference is +5.4
points, with a 95% range of +3.9 to +7.1. Train and tune point the same way. This is a comparison. It does not show
that the jump caused a crash.

**Gate: passed.** The gate is about correctness, not about a nice result.

| condition | result |
|---|---|
| the plan came first | yes. Plan `daeafaa`, code `2d0c02f`, first run after both. The plan file was never changed |
| all numbers add up | yes, for all 3,497 jumps |
| the second method agrees | yes, 20,651 windows, 0 differences |
| both builds match | yes, identical files |
| the check of the 95% ranges works | yes, the lowest case held the truth in 90.8%. The pass mark was 90% |
| no sealed data was used | yes. The last price used is from 2021-12-31 |
| ruff, format, mypy and pytest pass | yes, see below |

No rule was changed. The rule files are the same as at the tag `definitions-v1.1.0`, byte for byte,
and so is the older code of every rule.

## The short story

1. We wrote the plan: the main result, the exact words we may use, the extra checks, and new guesses.
2. We wrote the code and the tests on made-up stocks, put mistakes into a copy of the code, and closed the gaps.
3. We committed the plan, then the code, and only then ran it on real data. That run is kept unchanged.
4. A second program, 20 sets of fake jumps, a check of the ranges and 20 charts found no mistake in the results.
5. A fresh reviewer calculated everything again and agreed on every number. But the reviewer showed that our **text**
   claimed too much in several places.
6. We fixed the text, the charts and the tests, and put the reviewer's new questions into a separate part, "Added
   later". Every planned number is the same as in the first run. Code compared them.

## What was built

- the command `uv run exitrisk outcomes`
- a copy of the clean data that ends on 2021-12-31, with the stop labels worked out again from that copy
- outcomes for every jump and every match, one row each
- 95% ranges that draw whole quarters
- a second program, fake jumps, a check of the ranges, and 20 charts for the eye
- a report, 5 charts and a check file for the owner

## Files and their purpose

| file | purpose |
|---|---|
| `docs/analysis_plan_phase4.md` | the plan, written before any result. Never to be changed |
| `src/exitrisk/outcomes/build.py`, `history.py` | the copy that ends in 2021, and the stop labels from that copy |
| `src/exitrisk/outcomes/windows.py`, `later.py` | the outcome of each jump and match, and where the price went |
| `src/exitrisk/evaluate/paired.py` | each jump next to the average of its matches |
| `src/exitrisk/evaluate/resample.py` | the 95% ranges |
| `src/exitrisk/evaluate/swings.py`, `waited.py` | two planned extra checks |
| `src/exitrisk/proofs/` | the second program, fake jumps, the check of the ranges, and the 20 cases |
| `src/exitrisk/reporting/outcomes.py`, `outcome_results.py`, `outcome_charts.py` | command, results, charts |
| `src/exitrisk/reporting/added_later.py` | questions that came after the first run |
| `reports/phase4_outcomes.md` | **the report** |
| `reports/phase4_results.json`, `phase4_added_later.json` | every number behind it |
| `reports/phase4_charts/`, `phase4_cases/` | 5 charts, and 20 single jumps |
| `reports/phase4_manual_check.csv` | the owner's check file. **Not filled in yet** |
| `reports/phase4_first_run/` | the first run, unchanged |
| `docs/phase4_explained.md` | everything in simple words, with two real cases |
| `data/processed/outcomes/` | one row per jump and per match. Not in Git |

## How it works

1. **Cut off the future.** All data after 2021-12-31 is left out before anything is worked out.
2. **Entry.** The first day on which somebody could really buy, at most 5 trading days after the jump.
3. **Watch 60 trading days.** Crash, trapped, exit gap, stopped, weekly trading, and events that exclude the jump.
4. **Do the same for the matches.**
5. **Compare.** Average the matches of each jump, subtract, and average over the jumps. Each jump counts once.
6. **How sure?** Draw 37 quarters with replacement, 10,000 times, and see where the answer lands in 95% of the draws.
7. **Try to break it.**

The saved columns that know the future start with `future_`. They may never become features.

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| work from a copy that ends in 2021 | filter dates in each step | one forgotten filter would be enough to spoil it |
| stop labels worked out again | use the saved ones | the saved ones know what happened until 2026 |
| draw whole quarters | treat each jump as separate | on made-up waves, single jumps held the truth in only 69% to 85% of the cases |
| counts only under 30 jumps or 30 bad endings | show every rate | a rate from a few cases jumps around |
| the group `earlier` gets counts only | a rate with a warning | decision 45 of the owner |
| no ranges in the tables by year | show them | a year has 4 quarters. Such ranges held the truth in only 73% to 79% of made-up cases |
| reviewer's new checks under "Added later" | put them into the main result | they were thought of after the results were seen |
| proofs in their own folder | loosen two old guard tests | the tests keep outcome code away from the jump code |

The full list is in `docs/decisions.md`.

## Real results

All from `reports/phase4_outcomes.md`. Train is 2012 to 2019, tune is 2020 and 2021.

### From found to used

| | train | tune | together |
|---|---|---|---|
| jumps in the list | 2,414 | 1,083 | 3,497 |
| could not be bought within 5 days | 9 | 16 | 25 |
| window not complete | 0 | 0 | 0 |
| demerger, rights issue or merger | 15 | 1 | 16 |
| price break or doubtful day | 7 | 5 | 12 |
| **in the main rates** | 2,383 | 1,061 | 3,444 |
| no usable match | 14 | 4 | 18 |
| **compared** | 2,369 | 1,057 | 3,426 |

### Jumps against similar stocks

| | jumps | bad | after jumps | similar stocks | difference, points | 95% range |
|---|---|---|---|---|---|---|
| crash, train | 2,369 | 250 | 10.6% | 4.4% | +6.1 | +4.1 to +8.2 |
| crash, tune | 1,057 | 85 | 8.0% | 4.3% | +3.8 | +2.6 to +5.1 |
| **crash, together** | 3,426 | 335 | 9.8% | 4.4% | +5.4 | +3.9 to +7.1 |
| trapped, train | 1,637 | 87 | 5.3% | 1.4% | +3.9 | +2.8 to +5.3 |
| trapped, tune | 956 | 110 | 11.5% | 2.9% | +8.6 | +6.5 to +11.6 |
| **trapped, together** | 2,593 | 197 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 |

Tune has 7 quarters, so its ranges are too narrow. We use tune for the direction only. Trapped is for the main group:
from July 2014 on and from Rs 10. The cheap group stands apart: 40 of 133 trapped, 30.1% against 13.2%. The earlier
group has counts only: 45 of 599 jumps.

### Other planned results

| question | result |
|---|---|
| pump-and-dump-like pattern, main group | 191 of 2,701 jumps, 7.1% (5.3% to 9.1%) |
| heavy activity and crashes | 10.2% with, 9.6% without: +0.7 (-2.6 to +3.8). No clear difference |
| heavy activity and trapped | 10.2% with, 7.3% without: +2.8 (-0.1 to +6.3). No clear difference |
| trapped among crashes, and among the others | 24.8% and 6.6% |
| exit gap after a fall of 10% | middle -0.7%, worst -53.0%. 52 of 1,893 were worse than -10% |
| could sell on the next day | 1,785 of 1,898 |
| stopped trading | 16 of 3,444 jumps, 5 of them on mass-stop days. Too few to judge |

### The winners

| after 60 trading days | jumps | similar stocks |
|---|---|---|
| more than 5% higher | 39.8% | 44.9% |
| about the same | 13.1% | 17.9% |
| more than 5% lower | 47.1% | 37.2% |
| middle return | -2.9% | +2.1% |
| average return | +6.6% | +8.7% |

The middle jump was 17.4% above entry at its best close. The largest rise was 871%.

### Does it hold?

| check | crash difference, points |
|---|---|
| fake jumps, average of 20 sets | -0.0, and 0 of 20 ranges leave out zero |
| matches with similar swings before the rise, planned | +5.0 (+3.5 to +6.7) |
| leaving out each year | +4.6 to +5.9, always above zero |
| leaving out each month | +4.9 to +5.6 |
| 9 versions of the exclusions | +5.0 to +5.6 |
| 7 sensitivity runs | +1.6 to +12.3, always above zero |
| without the 108 jumps that waited out the 61 days | +5.3 (+3.8 to +6.9) |
| **added later:** matches with similar swings during the rise | **+3.8 (+2.3 to +5.3)** |
| **added later:** only the first jump of each stock | +3.4 (+1.8 to +5.1) |
| **added later:** without the 5 strongest quarters | +3.7 (+2.8 to +4.7) |

### Guesses

18 of 18 guesses were right. We take no credit: most ranges were wide. Of the written warning signs none went off, but
the claim "heavy activity goes with bad endings" is **not supported**, because its ranges hold zero.

## Answers to the questions of the gate

**1. Is there enough for a model?** For crashes, yes: 254 bad cases in train and 86 in tune, against 100 and 30 needed.
For trapped, only just: exactly 100 in train and 129 in tune. One case fewer and the answer would be no.

**2. Is it strong enough for a research paper? Maybe.**

- For it: the plan came first, the main answer held in every check, and every number can be made again
- Against it: jumps and matches are not alike. Part of the gap goes with how wild the stocks already were. The price
  limits are worked out, not given. The evidence comes from 37 quarters
- Still open: the sealed years from 2022 on, and a look at what others have already published. We have not done that
  search, so we cannot say if this is new: [X]

**3. The strongest honest sentence today:** "In 2012 to 2021, 9.8% of 3,426 jumps closed 40% or more below entry within
60 trading days, against 4.4% for stocks with similar turnover and price. That is +5.4 points, with a 95% range of +3.9
to +7.1. Against stocks that also swung as much during the rise, a check we added later, the gap is about +4."

**What we must never say:** that a jump causes a crash, that a stock was manipulated, that we can predict, that trapped
means a loss, or that heavy activity is a warning sign.

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
166 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 114 source files
(exit code 0)

> uv run pytest
........................................................................ [  9%]
........................................................................ [ 19%]
........................................................................ [ 29%]
........................................................................ [ 39%]
........................................................................ [ 49%]
........................................................................ [ 59%]
........................................................................ [ 69%]
........................................................................ [ 79%]
........................................................................ [ 88%]
........................................................................ [ 98%]
.........                                                                [100%]
729 passed in 59.22s
(exit code 0)
```

## Problems and fixes

No mistake was found in the rules or in any planned number. The mistakes were in tests, text and charts.

### What the reviewer found

The reviewer worked in a copy of the repo, with a written ban on everything after 2021-12-31, and kept it.

| finding | what we did |
|---|---|
| The planned check of similar swings looks only at days before the rise. During it, jump stocks swing much more, and with matches like that the gap falls to about 4 points | said on the first page. New part "Added later" |
| "Heavy activity goes with bad endings" was marked as fine, although the ranges hold zero | now "not supported" |
| Ranges of single years and of tune are not 95% ranges | removed for years, a warning at tune, and measured |
| Trapped was described like a loss. 105 of 229 were not below entry when they were trapped first | said on the first page, and counted |
| Chart axis marks were rounded, so 2.5% was shown as 2% | fixed, with a test |
| The plan's rule "fewer than 30 bad endings" was not used in 13 lines of the breakdowns | fixed, with a test |
| "The comparison is fair" claimed too much. Fake jumps only test the calculation | reworded |
| 5 quarters give 42% of the difference, and half of the tune crashes come from 2020-Q1 | added to the limits |
| One table was not in the plan | the report says so |
| Jumps that were dropped at the end of train crashed more often. With them the gap would be +5.7. This is the reviewer's own number, not made by our code | written here |
| 63 added rows and the price factors in the copy could hint at later years | added to the limits. They change no result |

**What the reviewer tried and could not break:** leaving out the 10 strongest stocks (+4.7), dates (+4.7), months (+3.2)
and quarters (+3.1), stricter matches (+5.1 to +5.6), a later entry (+3.4 to +4.8), and only the series EQ (+4.3). These
are the reviewer's own numbers.

### Mistakes put into the code on purpose

| round | tried | caught | got through |
|---|---|---|---|
| mine, before the first run | 60 | 45 | 15, one of them harmless |
| mine, second list, 14 repeated | 60 | 37 | 23, two of them harmless |
| the 21 harmful ones again, after new tests | 21 | 21 | 0 |
| the reviewer's | 41 | 33 | 8 |
| those and new ones, after new tests | 21 | 20 | 1: it matters only if two prices are exactly equal |
| the last change | 8 | 7 | the same one |

The worst of the reviewer's 8: a table could have shown the rate of all jumps under the heading "jumps compared", and no
test would have noticed. The real table was right.

### Mistakes of mine

- I first put the proofs into the folder `checks`. Two old tests forbid outcome code there, and they failed. I moved the
  code and left the tests alone.
- My first made-up market had no full window in tune, so some tests proved nothing. Fixed before the first run.
- The chart of trapped cases said "train, 2012 to 2019", but that group starts in July 2014.
- In some charts the text "can sell" and a legend covered a line.
- The first fix for "trapped below entry" looked only at the first trap of each window. KEMROCK was first trapped above
  entry and later again below it. Now both are counted.
- The reviewer found 5.5% of the jumps trapped below entry, and our report says 4.2% for the first trap and 4.6% for any
  trap. A recount explains it: the reviewer counted a holder who was below entry on any day of a trap, 142 jumps. We
  look at the third blocked day, 109 and 118 jumps. All three counts are right.
- I ran the command three times on real data, because of these fixes to text and charts. The planned numbers were the
  same each time.
- The commits of the plan and of the code are one second apart. Git proves that the plan came before the results. It
  does not prove that it came before the code.

### The 20 cases

I compared all 20 with the raw rows and the charts. All follow the rules. One looked wrong at first: GTNTEX had two days
without a trade around a day with a single price. But that day's fall was 3.5%, which is no price limit, so "not
trapped" is right. **The owner has not checked any of them yet.**

## Limits

Worst first. The full list is in the report.

1. Jumps and matches are alike in turnover and price only. A difference is not proof that the jump caused it.
2. 3,426 jumps are not 3,426 separate pieces of evidence. They come from 37 quarters.
3. The 95% ranges are a little too narrow, most of all in tune.
4. The rules were changed twice after jumps had been counted, though before any outcome was known.
5. Trapped results depend on price limits that we work out ourselves. Most trapped cases are in stocks at a 5% limit.
6. Nobody knows from this data why a stock stopped.
7. Entry and exit are on paper: closing prices, any amount, no costs.

## Interview questions

**1. How do you know that you did not look for a nice result?**
The plan was committed before the first run. It names the main result, the words we may use, and what would show us
wrong. The first run is kept unchanged. Everything we thought of later stands apart and supports no main claim.

**2. Why compare with similar stocks?**
9.8% means little alone. Small stocks crash anyway. Similar stocks on the same days crashed in 4.4% of the cases, so the
market mood of those days is in both numbers.

**3. You have 3,426 jumps. Why is your range so wide?**
Because they come in waves. When small stocks fall together, hundreds of jumps crash for one reason. I draw whole
quarters, not single jumps. On made-up data I showed that drawing single jumps gives ranges that are far too narrow.

**4. What is the weakest point of your result?**
Jump stocks are wilder than their matches. My planned check looked only at the days before the rise. A reviewer
pointed out the days during it. With matches that were as wild then, the gap falls from 5.4 to about 3.8 points. So part
of it goes with wildness, and I say that on the first page.

**5. Your second program agreed everywhere. Does that prove the result?**
No. It shows that the code follows the written rules. It cannot show that the rules are wise or the prices right. That
is why I also used fake jumps, charts, and a reviewer who tried to break it.

## Commands

```powershell
uv sync
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk outcomes
uv run exitrisk word docs/phases/phase_04.md
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

`exitrisk outcomes` takes about 10 minutes. It refuses to run if the code, the config or the plan is not committed.

## Next step

1. The owner reads the report and `docs/phase4_explained.md`, looks at some of the 20 charts, and answers open decisions
   46 to 48.
2. Only then a plan for Phase 5, features that were known on the jump day.
