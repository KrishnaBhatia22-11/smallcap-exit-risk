# Phase 5: what was known on the jump day

Date: 2027-01-01. The owner approved this phase in advance. Phase 6 is not started and not approved. Nothing of this phase
is pushed.

## Goal and gate result

Goal: describe every jump of 2012 to 2021 using only facts known at the close of the jump day, so that Phases 6 and 7 can
estimate risk fairly. No model and no rule was made.

**Gate: passed,** in the first run and again in the last one.

| condition | result |
|---|---|
| the plan came first | yes. Plan `5974332`, code `e6d2e06`, first run after both. The plan file was never changed |
| no leak in any check | 0 changed values in the cut, the nonsense, the later split, and the cut of the raw files |
| the second method agrees | yes, 3,497 jumps with 20 features each, 0 differences |
| no outcome in the feature file | yes. Labels are in a file of their own |
| two builds match | yes, identical files |
| the alarm is explained | it did not ring. The highest value is 0.66, the line is 0.75 |
| nothing of 2022 or later was read | the last price is from 2021-12-31. The sealed file was not opened |
| ruff, format, mypy and pytest pass | yes, see below |

"No leak in any check" does not prove that there is no leak. See the limits.

## The short story

1. We wrote the plan: 20 features with formulas and reasons, two small sets, the rule for near-copies, and our guesses.
2. We wrote failing tests, then the code, and put mistakes into a copy of it. Then we committed it.
3. The first real run took 83 minutes, because every one of 1,418 jump days is worked out twice. It passed, and is kept
   unchanged.
4. While it ran, a fresh reviewer worked out all 69,940 values with other code: 0 differences. But the reviewer found 15
   weak points, most of them in what our text and our guards **claimed**.
5. We fixed them, tests first, and built a stronger leak test that starts from the raw download. Then we ran everything
   again, from commit `d0282ec`. Every feature and every label is the same as in the first run. Code compared them.

## What was built

- the command `uv run exitrisk features`
- a file with 20 features for each of 3,497 jumps, and a separate small file with labels, for training only
- a guard that is the only intended door to both files
- `features_for_jump`, one function that gives the same features for a single new jump
- four leak tests, a second program, an alarm, and a description of the features without outcomes

## Files and their purpose

| file | purpose |
|---|---|
| `docs/feature_plan_phase5.md` | the plan, written before any code. Never to be changed |
| `src/exitrisk/features/catalog.py`, `build.py` | the list of features, and how they are worked out |
| `src/exitrisk/models/inputs.py` | the guard |
| `src/exitrisk/evaluate/labels.py` | the three labels, from the saved outcomes |
| `src/exitrisk/checks/feature_future.py` | cut, nonsense and later split |
| `src/exitrisk/proofs/feature_raw.py` | cuts the raw download and builds everything again |
| `src/exitrisk/checks/second_features.py` | the second program |
| `src/exitrisk/proofs/feature_alarm.py` | the alarm, train only |
| `src/exitrisk/checks/feature_facts.py` | ranges, missing and far-out values, near-copies, train against tune |
| `src/exitrisk/reporting/features.py` | the command, the gate and the report |
| `reports/phase5_features.md`, `phase5_features.json` | **the report,** and every number behind it |
| `reports/phase5_first_run/` | the first run, unchanged |
| `docs/phase5_explained.md` | everything in simple words, with one real jump step by step |
| `data/processed/features/` | features, labels and checksums. Not in Git |

## How it works

1. **Read the copy that ends in 2021.** The command first checks that this copy equals the clean data of today and holds
   no sealed file.
2. **Find all jumps again** and compare them with the saved list.
3. **Look back from each jump day.** In the code every window counts days backwards from day t, so a later day cannot get in.
4. **Check that each value is possible,** for example 0 to 30 locked days.
5. **Save features and labels apart,** and write checksums.
6. **Try to break it:** second program, raw files, cut, nonsense, later split, alarm.
7. **Describe** the features, and write the report. If the gate fails, the checksums are removed, and nobody can load the
   files.

## The features

| feature | meaning | days | crash set | trapped set |
|---|---|---|---|---|
| `own_return` | how much the stock rose | t-30, t | yes | yes |
| `market_return` | how much the middle small stock rose | t-30, t | yes | |
| `largest_day_share` | share of the rise that came on its best day | t-30 to t | yes | |
| `days_since_high` | days since the highest close of the rise | t-29 to t | | |
| `fall_from_high` | how far below that close it is now | t-29 to t | yes | |
| `swing_before` | how uneven the daily moves were before the rise | t-90 to t-30 | yes | |
| `swing_during` | how uneven the daily moves were during the rise | t-30 to t | yes | |
| `turnover_multiple` | trading in the rise against normal | t-89 to t | yes | |
| `turnover_vs_market` | normal trading against the middle small stock | t-89 to t-30, t | yes | yes |
| `no_trade_days` | days without a trade | t-89 to t | | |
| `upper_locked_days` | days on which only buyers were left | t-29 to t | yes | yes |
| `lower_locked_days` | days on which only sellers were left | t-29 to t | | yes |
| `cheap_locked_days` | doubtful locked days, under Rs 10 | t-29 to t | | |
| `raw_price` | price of one share in rupees | t | yes | |
| `listed_days` | days since its first trade, at most 250 | first trade, t | | |
| `price_vs_past_high` | price now against its high before the rise | t-249 to t-30, t | yes | |
| `earlier_jumps` | its own jumps in the last 250 days | t-250 to t-1 | | |
| `market_jump_share` | how many other small stocks jumped lately | t-29 to t | yes | |
| `old_rise` | the rise began long before it was seen | all days to t | | |
| `trade_to_trade` | the exchange allows no same-day selling | t | | yes |

Both sets were chosen by reasoning, before the run. **Heavy activity showed no clear difference in Phase 4.** Its two parts
stay in the crash set for a fair test.

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| at most 12 and 5 features in the sets | use all 20 | 254 crashes and 100 trapped cases in train |
| no excess return | keep it | it is exactly own return minus market return |
| days that are only on our list of doubtful days are no price break | use the list | it was made in 2026, so nobody had it on the jump day |
| `listed_days` stops at 250 | count on | it would grow with the calendar year |
| turnover against other stocks of the same day | rupees | rupees grow with the years |
| of two near-copies, the first in the plan stays in a set | keep the one that fits better | that would be choosing by results |
| the alarm never changes a feature | drop weak features | the same |
| no alarm for trapped | run it too | the plan allows one look at outcomes, for crashes in train |
| the swings keep their formula, only the words change | change the formula | the plan is fixed |

The full list is in `docs/decisions.md`.

## Real results

All from `reports/phase5_features.md`.

### Leak checks

| check | jumps | days | changed values |
|---|---|---|---|
| cut: every later row deleted | 3,497 | 1,418 | 0 |
| nonsense in the next 95 days | 3,497 | 1,418 | 0 |
| a made-up later split for every stock | 3,497 | 1,418 | 0 |
| raw files cut, and everything built again. Added after the review | 50 | 20 | 0 |
| second program | 3,497 | | 0 |
| the reviewer's own code | 3,497 | | 0 |

### The alarm, train only

2,383 jumps, 254 crashed. The value is the larger of AUC and 1 - AUC. 0.5 is a coin toss.

| feature | value | | feature | value |
|---|---|---|---|---|
| `raw_price` | 0.66 | | `cheap_locked_days` | 0.53 |
| `swing_before` | 0.64 | | `earlier_jumps` | 0.53 |
| `turnover_vs_market` | 0.61 | | `old_rise` | 0.53 |
| `price_vs_past_high` | 0.60 | | `no_trade_days` | 0.52 |
| `own_return` | 0.59 | | `upper_locked_days` | 0.52 |
| `swing_during` | 0.58 | | `trade_to_trade` | 0.52 |
| `market_jump_share` | 0.58 | | `days_since_high` | 0.51 |
| `market_return` | 0.56 | | `fall_from_high` | 0.51 |
| `largest_day_share` | 0.53 | | `lower_locked_days` | 0.51 |
| `turnover_multiple` | 0.53 | | `listed_days` | 0.51 |

The return at the end of the window, which knows the future, gives 0.96. So the alarm can ring. **Nothing was chosen, dropped
or changed because of this table.**

### Missing and extreme values

- 28 of 3,497 jumps miss at least one feature: `market_jump_share` 21, `price_vs_past_high` 7, and 3 each for the three
  features that need a rise without a price break
- the largest `own_return`, 8.52, is a price break and no real trading. It is not in the main rates
- the largest `turnover_multiple` is 1,464: almost nothing was traded before
- 286 jumps have a past high from a shorter history, and 197 came so early that `earlier_jumps` can be too low
- nothing was removed, filled in or cut off

### Near-copies

One pair of 190: `days_since_high` and `fall_from_high`, -1.00 by ranks. No set holds both, so both sets stay as planned.

### Train against tune

Four features differ clearly. Distance goes from 0, alike, to 1.

| feature | middle in train | middle in tune | distance |
|---|---|---|---|
| `market_jump_share` | 0.060 | 0.096 | 0.38 |
| `market_return` | 4.0% | 10.5% | 0.34 |
| `own_return` | 60.7% | 67.6% | 0.26 |
| `largest_day_share` | 0.32 | 0.24 | 0.21 |

So 2020 and 2021 were a hotter market, and more stocks jumped together.

### Guesses

5 of 5 were right. The ranges were wide, and one was very close: 8% to 25% guessed for short histories, and 8.2% found.

## Real check output

```text
uv run ruff check
All checks passed!

uv run ruff format --check
185 files already formatted

uv run mypy
Success: no issues found in 128 source files

uv run pytest
864 passed
```

Deliberate mistakes in a copy of the code:

| round | tried | caught | what happened with the rest |
|---|---|---|---|
| before the first run | 66 | 59 | 3 change nothing. 3 were real gaps and got new tests. 1 showed a useless condition, which was removed |
| after the review | 82 | 76 | 2 real gaps, closed and then caught. 4 change nothing that matters |

The 4 that are left: dropping added rows after a last trade changes no feature; the two halves of the check for missing
market days each cover the other, together with the check for holes; and a curve distance that is the same from both sides.

## Problems and fixes

Worst first. The reviewer found the first ten.

1. **"No leak found" was fixed text.** The report would have printed it even with 1,500 changed values, next to a failed gate.
   Now it depends on the result.
2. **Our leak tests had a blind spot that we did not name.** They start from the finished dataset. A look-ahead made while it was
   built would be in every row. We now also cut the raw files on 20 days and build everything again: 0 changes.
3. **The guard only looked at names.** A label saved under the name of a feature, or a row of 2022 called "train", got in. Now it
   also checks checksums, and that each date fits its period.
4. **The loader gave train and tune together.** A careless step in Phase 7 could have learned from tune. Now one period
   must be named.
5. **The function for one new jump gave wrong numbers without an error** if the history had a hole, a double row or a late
   start. Now it refuses. It still cannot notice a stock that is missing completely.
6. **The swings were described wrongly,** also in the plan: "usual size of a daily move". They measure how uneven the
   moves are. The formula stays, the words changed.
7. **The features almost give away the date.** `market_return` has 1,409 different values on 1,418 days. The report now shows it.
8. **Our list of files that were read was wrong.** It left out two outcome files. Corrected.
9. **An empty text counted as an explanation** of an alarm. Now it does not.
10. **We counted 281 short histories. It is 286.** We had forgotten those that a price break cuts.
11. **My time guess was wrong.** I guessed 25 to 75 minutes for the leak tests. Each run took 83.
12. **The year table printed "2,012".** I saw it after the second run. The code is fixed and has a test. I corrected those ten
    labels in the report by hand, instead of running 83 minutes again. No number changed.
13. Before the first run, my tests missed 7 of 66 deliberate mistakes, for example near-copies of a feature that had already left.

One example of the reviewer was not exact: a list shifted by 21 days still looks at days before the jump, because the rule
uses it 30 days earlier. The blind spot is real all the same. Our test for it uses 45 days.

**Slips, logged openly**

- While refreshing `Project Files`, I overwrote an old `README.md` there. It was an old copy of `reports/README.md`, and it is
  restored from Git.
- One early count of the reviewer used the label column `future_in_main_rates` for tune as well as train. Only combined
  counts were seen, no rate. It was done again on train only.
- To test the guard, the reviewer loaded the tune training data once and printed the number of rows, 1,061.
- The reviewer saw that 63 stocks have added rows after their last trade in the copy. Those rows exist only because the
  stock traded again after 2021. They changed no feature, and the build now drops them.

## What did not match the plan

| the plan says | what we did |
|---|---|
| nonsense in every later day | nonsense in the next 95 days, and the later ones are dropped. The cut test drops all of them |
| the swings are the "usual size of a daily move" | they are a standard deviation, as the formula in the plan says. The words were not exact |
| three leak tests | four. The fourth was added after the review |

## Limits

1. **No test proves that there is no leak.** Values that the publisher of the data corrected later cannot be seen here. The
   download was made in 2026.
2. **Jumps of one day share two features,** or almost. A model could learn days by heart.
3. **The features were not chosen blind.** Phase 4 had shown some of them next to crashes, for tune too. Only the sealed years
   are new.
4. **The second program shares the clean dataset, the jump list and the price breaks** with the first. A mistake there would be
   in both. The reviewer found the jumps again with other code: 0 differences.
5. Price limits are worked out, not given. The locked days depend on them.
6. Rupees of 2012 are not rupees of 2021, and `raw_price` is not corrected.
7. Trading in the series BZ is hidden before July 2014.
8. Known price errors before the rise can move `swing_before` and `price_vs_past_high`: 22 jumps with a rights issue, 2 with
   a demerger that was not adjusted, 8 with a doubtful day.
9. We did not check if the exchange changed its smallest price steps in later years: [X].

## 5 interview questions with answers

**1. What is a leak, and how did you look for one?**
A leak is an input that secretly knows the future. I deleted everything after each of 3,497 jumps and worked out the features
again. I also filled the future with nonsense, imitated a later split, and rebuilt the dataset from a cut download. Nothing
changed. That makes a leak unlikely, but it is no proof.

**2. Why only 12 features?**
Because there are only 254 crashes in train. With many inputs a model finds patterns in luck. I chose them by reasons, in
writing, before I saw how they behave.

**3. You measured how well each feature separates crashes. Isn't that choosing by results?**
It would be, if I had used it to choose. It is an alarm: one fact alone that is too good smells like a leak. The plan said so
before the run, I used train only, and no feature was changed.

**4. What did your reviewer find that your tests did not?**
That my tests all started from the finished dataset. If the building step itself had looked ahead, they would have missed it. So
I added a test that starts from the raw files. The reviewer also found a sentence, "no leak found", that was printed
whatever the result was.

**5. What worries you about the next phase?**
Two features describe the whole market, so all jumps of one day share them. If I split jumps at random, a model could recognise
the day and look brilliant. I have to keep whole quarters together.

## Commands

```powershell
uv sync
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk outcomes
uv run exitrisk features
uv run exitrisk word docs/phases/phase_05.md
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

`exitrisk features` takes 1 hour and 25 minutes. It refuses to run if the code, the config or the plan is not committed.

## Next step

1. The owner reads the report and `docs/phase5_explained.md`, and answers open decisions 49 to 51.
2. Only then a plan for Phase 6, the simple rule.
