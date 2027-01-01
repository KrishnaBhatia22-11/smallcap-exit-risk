# Phase 7: machine learning

Date: 2027-01-02. The owner approved this phase in advance. Phase 8, the final test, is not run. Nothing of this phase is pushed.

## Goal and gate result

Goal: find out whether a model finds crashes better than looking at the share price. "No" was a valid answer from the start. The gate is
about correctness, not about a good score.

**Gate: passed. Answer: not shown to be better than the share price.**

| condition | result |
|---|---|
| the plan came first | yes. Plan `a940f19` at 22:10, code `a11758f` at 22:44, first run after both |
| shuffled endings give luck | 19.7% to 22.6% on average. Allowed were 17% to 23%. None of 1,000, or 200 for LightGBM, was as good as the real ones |
| a planted future column is refused | yes, in three ways |
| the second implementation agrees | 42,656 answers, 0 differences |
| LightGBM repeats | yes, bit by bit, with one thread |
| two builds match | yes, every number and text. Only the printed commit differs |
| the model was frozen before tune was opened | yes. Tag `model-v1` on `d87c67c`, 23:55. The look at 00:06, India time |
| features, labels, rules and rule-v1 unchanged | yes |
| nothing of 2022 or later was read | the last jump opened is from 2021-08-13. The sealed file was not opened |
| ruff, format, mypy and pytest pass | yes, see below |

## The short story

1. We wrote a plan: two models, their settings, how to judge, and the exact words for each result.
2. The first run on train **failed the gate**. Three jumps that had risen by exactly 50% were refused when scored alone. It was rounding.
3. A fresh reviewer found no leak and no wrong number, but 13 weak points. The worst: the one look at tune would have been spent even
   after a failed check.
4. Everything was repaired, tests first. The weights of the model did not change.
5. Frozen, tagged, and then one look at tune. The lead of the model was gone.

## What was built

- the command `uv run exitrisk model`, which compares two models with the share price, and freezes one
- `model-v1` in `config/model_v1.json`: settings, facts, weights, learning years, package versions, checksum
- scoring of one new jump with reasons in simple words, which refuses missing or impossible facts
- a one-page model card, and an explanation for beginners

## Files and their purpose

| file | purpose |
|---|---|
| `docs/model_plan_phase7.md` | the plan. Never to be changed |
| `config/model_v1.json` | **the frozen model.** Never to be changed |
| `src/exitrisk/models/prepare.py`, `learners.py`, `model.py` | prepare facts, train, choose settings, walk forward |
| `src/exitrisk/models/calibration.py` | may it show percentages? |
| `src/exitrisk/evaluate/drawn.py` | ranges for differences |
| `src/exitrisk/reporting/model*.py` | the command, the questions, the guard around tune, the words and the charts |
| `src/exitrisk/proofs/second_model.py` | the second implementation |
| `reports/phase7_models.md`, `.json` | **the report,** and every number |
| `reports/phase7_tune_look.json` | the record of the one look |
| `docs/model_card.md`, `docs/phase7_explained.md` | one page about the model, and the simple explanation |

## How it works

1. **Load** jumps only through the guarded door.
2. **Prepare** each fact: logarithm, a middle value where one is missing, extremes cut off at 1% and 99%, common size. All learned from the
   learning years.
3. **Choose a setting** inside the learning years, by moving forward in time. A jump may only teach if its window had closed.
4. **Test** on each year from 2015 to 2019 and compare with the share price on the same jumps and the same draws.
5. **Choose, train on all of train, freeze.**
6. **Check everything on train. Only then** may tune open, and only with a flag and the tag.

## Real results

All from `reports/phase7_models.md`.

### Crashes among the riskiest 20% of jumps. Luck gives 20%

| | train, 2015 to 2019 | tune, one look | tune without Covid windows |
|---|---|---|---|
| R1 share price | 36.4% (30.1% to 41.9%) | **36.2%** (25.9% to 53.6%) | 43.4% (30.1% to 58.8%) |
| R3 points card | 37.5% | 27.0% | 41.0% |
| **M1 logistic regression, chosen** | **42.9%** (33.4% to 48.1%) | **23.7%** (7.5% to 65.0%) | 42.9% (17.4% to 69.2%) |
| M2 LightGBM | 41.0% (30.4% to 47.2%) | 27.2% (5.7% to 50.0%) | 35.7% (9.7% to 55.0%) |
| AUC of R1 and M1 | 0.661 and 0.721 | 0.640 and 0.542 | 0.734 and 0.736 |

### M1 minus the share price, in points

| | difference | range, quarters | range, quarters and stocks |
|---|---|---|---|
| train | +6.5 | -2.4 to +11.1 | -5.6 to +16.2 |
| tune | -12.5 | -25.4 to +20.5 | -30.4 to +26.7 |
| tune without Covid windows | -0.5 | -25.3 to +24.3 | -36.2 to +38.5 |

### The questions

| question | answer |
|---|---|
| A. more than the price? | inside groups of the same price it sorts better than luck on train, AUC 0.652 (0.605 to 0.693). But better than the exact price there is not shown: +0.120, and one range reaches -0.004 |
| B. without the price | M1 still finds 40.5%. No single group of facts is needed |
| C. seeds and years | M2 with 20 seeds: 36.8% to 41.6%. M1 is chosen without each of the eight years |
| D. more years | no gain. M1 found 48.0% with three years and 45.0% with five, in 100 crashes |
| E. which facts go with a higher estimate | below the old high, many other jumps lately, wilder before the rise, a larger rise, less trading, a cheaper share |
| F. whom does it miss | dear shares. 8 of the 10 worst misses cost more than Rs 300 |

**Percentages:** wrong in both periods. Found divided by expected is 1.97 on train and 0.59 on tune. So only low, medium or high.

**The rough trapped model** found 54.8% on train and 43.4% on tune, against 49.8% and 42.5% for the rough card. Not shown to be better. It rests on
100 cases, 97% of them at narrow price limits.

**Guesses:** 7 of 9 right. Tune was worse than guessed, and the order inside price groups better.

## What this does not show

1. **That machine learning cannot work here.** The ranges are wide. We can only say that we did not show a gain
2. **That the model is worse than the price.** On tune it was, but the range of the difference holds zero
3. **Why it fell back.** We did not search, because that would be a second look at tune
4. **That 42.9% is its true level.** We had seen these years in earlier phases, so they flatter

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| two models, at most 12 settings | a large search | with 254 crashes one of many would win by luck |
| both kinds of range above zero | one kind | ranges from quarters alone are a little narrow |
| freeze the model although it did not win | try until one wins | the next test needs a fixed object |
| no percentage | show it with a warning | people remember the number and not the warning |
| review before the look | after it | a mistake found later could not be repaired honestly |

## Real check output

```text
uv run ruff check
All checks passed!

uv run ruff format --check
223 files already formatted

uv run mypy
Success: no issues found in 156 source files

uv run pytest
exit code 0. 1,134 tests before the tag
```

One test was added after that run, and passes alone: 1,135 tests now. The code of the command did not change after the look.

Deliberate mistakes in a copy of the code:

| round | tried | caught | the rest |
|---|---|---|---|
| mine, before the repairs | 65 | 53 | 10 got through, 2 could not run because I was editing the files. One of the 10 changes nothing |
| mine, after the repairs, 12 of them again | 30 | 26 | 3 got a better test and are caught now. 1 only changes a word in the table of guesses, and stays without a test |
| the reviewer's | 23 | 4 | the important ones have tests now |

## Problems and fixes

Worst first.

1. **The one look would have been spent after a failed check.** The reviewer showed it with made-up data. Now every check on train must
   pass first
2. **A look that breaks off could have been finished by other code.** Now it is refused, and the numbers are saved before anything else
3. **The reasons pointed the wrong way** for 584 of 2,360 jumps in at least one sentence. The text named the middle jump, and the sum
   started from the average. Repaired. Estimates and groups were always right
4. **"It knows more than the price" was too strong.** The test in the plan is weak, because the price groups are wide. The report says so now
5. **The first page showed only the narrower range.** Both stand there now
6. **The first run failed its gate:** a rise of exactly 50% is stored as 0.4999999999999998
7. **Nonsense was accepted** when scoring one jump, such as 60 locked days in 30
8. **The speed of ranges:** an old test forbids typed numbers in rule files and stopped my first version

**Slips, logged openly**

- I edited code while deliberate mistakes were still running, so two of them had to be tried again
- My first text for beginners guessed why the model failed in 2020. We never measured that. Removed before the commit
- A later run prints "the one look at tune is written down" although it only compares. The record itself did not change

## What did not match the plan

| the plan says | what we did |
|---|---|
| inside price groups, compare with 0.5 | done, and also compared with the exact price. Added after the first run, decides nothing |
| refuse impossible values | sensible upper limits were added after the review |

## Limits

1. 254 crashes in train and 86 in tune, in a few waves. 2015 was learned from 41 crashes
2. Two models only. Others might do better, and then need new data to prove it
3. The second implementation adds up LightGBM's trees but does not train them
4. The same AI wrote the model, the second implementation and most tests
5. If somebody deleted the record of the look before it was in Git, tune could have been opened again. It is in Git now

## Five interview questions

**1. Did machine learning beat your simple rule?**
I could not show it. In 2015 to 2019 it found 43% of the crashes in the riskiest fifth and the price 36%. But the range of the difference
included zero, and in 2020 and 2021 the model found 24% and the price 36%.

**2. Why did you not try more models?**
With about 250 crashes, the best of fifty models is mostly the luckiest one. I fixed two before I started, and wrote down what I
would say if they lost.

**3. Your model says 15%. Can I trust that?**
No. In the first years twice as many crashed as it said, later about half. So it only says low, medium or high.

**4. How do you know that there is no leak?**
I mixed up the endings, and the score fell to about 20%. I hid a column from the future, and the loader refused it. Endings that were not yet
known before a test year cannot change any estimate; a test proves it. And a second program gets the same 42,656 answers.

**5. What was your worst mistake here?**
The command would have opened the test years even if an earlier check had failed. You can look at such data only once. A reviewer found it
before I used it.

## Commands

```powershell
uv run exitrisk model
uv run exitrisk model --open-tune
uv run exitrisk model --fact raw_price=33.55 --fact own_return=0.61
uv run pytest tests/test_model.py tests/test_model_command.py
```

`--open-tune` was used one time. The third command names the facts that are still missing.

## Next step

The owner answers open decisions 56 and 57. The final test stays closed.
