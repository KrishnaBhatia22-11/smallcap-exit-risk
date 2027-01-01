# Phase 6: the simple rule

Date: 2027-01-01. The owner approved this phase in advance. Phase 7 is not started and not approved. Nothing of this phase is
pushed.

## Goal and gate result

Goal: a rule that a person can use without a computer. Machine learning must beat it. The gate is about correctness, not about a
good score.

**Gate: passed.**

| condition | result |
|---|---|
| the plan came first | yes. Plan `4ddda40`, code `824cdd3`, first run after both. The plan was never changed |
| shuffled endings give luck | 1,000 shuffles: 20.0% to 22.1% on average. Allowed were 17% to 23% |
| the second implementation agrees | 15,276 answers, 0 differences |
| two builds match | yes, identical files, compared byte by byte |
| the rule was frozen before tune was opened | yes. `rule-v1` in Git since 19:54, tagged, look at 20:28, India time |
| features, labels and rules unchanged | yes, by checksum, by count and by comparison with the tag `definitions-v1.1.0` |
| nothing of 2022 or later was read | the last jump opened is from 2021-08-13. The sealed file was not opened |
| ruff, format, mypy and pytest pass | yes, see below |

## The short story

1. We wrote the plan: four rules for a crash, one rough card for trapped, how to judge, how to choose, what counts as failure.
2. Tests first, then the code, then a commit. The first run used train only. It chose the share price and wrote the frozen rule.
3. **We did not open tune yet.** First a fresh reviewer and 76 deliberate mistakes went over the code, because a bug found after the
   one look could not be repaired honestly.
4. The reviewer found no wrong number, and 13 weak points. Two were about the look itself. We fixed them, tests first.
5. We tagged `rule-v1` and opened tune one time. Nothing about the rule changed after that.

## What was built

- the command `uv run exitrisk rule`: judges the rules on train. Only with `--open-tune`, a commit and a tag does it open tune
- `rule-v1`, frozen in `config/rule_v1.json`
- scoring of one new jump: `uv run exitrisk rule --fact raw_price=33.55`. It opens no data

## Files and their purpose

| file | purpose |
|---|---|
| `docs/rule_plan_phase6.md` | the plan, written before any code. Never to be changed |
| `config/rule_v1.json` | **the frozen rule** and the frozen trapped card. Never to be changed |
| `src/exitrisk/models/rule.py` | the rules, their rounding, and how they learn |
| `src/exitrisk/models/walk_forward.py` | learn on earlier years, test on the next; ranges; shuffles |
| `src/exitrisk/evaluate/ranking.py` | the main score, AUC and average precision |
| `src/exitrisk/reporting/rule.py`, `rule_study.py` | the command, the guard around tune, the gate and the report |
| `src/exitrisk/proofs/second_rule.py` | the second implementation |
| `reports/phase6_rule.md`, `.json` | **the report,** and every number |
| `reports/phase6_tune_look.json` | the record of the one look: commit, time and numbers |
| `docs/phase6_explained.md` | everything in simple words, with two real jumps scored step by step |

## How it works

1. **Load train** through the guarded door of Phase 5.
2. **Walk forward.** For each year from 2015 to 2019 learn on earlier jumps only. A jump may teach only if the longest possible window
   after it ends before the test year begins.
3. **Score.** Sort each year by risk, take the riskiest 20%, count the crashes in there. Ties are split fairly.
4. **Choose** the simplest rule within 2 points of the best, then learn it on all of train, and freeze it.
5. **Try to break it:** shuffles, second implementation, leaving out each year, single scoring.
6. **Open tune** only if asked, and only if the frozen file is in Git, has its tag, and is what train gives today. The look is
   written down before the file is opened.

## The rule

| price of one share on the jump day | risk |
|---|---|
| under Rs 20 | high |
| Rs 20 to under Rs 80 | medium |
| Rs 80 or more | low |

Inside these groups the rule also has lines at Rs 40 and Rs 200, which only matter for the order.

**The rough card for being trapped.** 1 point for at least one upper-locked day in the rise, 1 point if normal trading is under 0.2
times that of the middle small stock. 0 points low, 1 medium, 2 high.

## Real results

All from `reports/phase6_rule.md`.

### Main score: share of crashes among the riskiest 20%. Luck gives 20%

| rule | train, 2015 to 2019 | 95% range | tune | 95% range | tune without Covid windows | 95% range |
|---|---|---|---|---|---|---|
| R0 everybody the same | 20.0% | | 20.0% | | 20.0% | |
| **R1 share price, chosen** | **36.4%** | 30.1% to 41.9% | **36.2%** | 25.9% to 53.6% | **43.4%** | 30.1% to 58.8% |
| R2 nine boxes | 27.3% | 18.4% to 30.1% | 13.0% | 7.2% to 26.8% | 18.8% | 11.3% to 31.3% |
| R3 points card | 37.5% | 31.3% to 42.7% | 27.0% | 16.8% to 51.0% | 41.0% | 24.0% to 56.5% |
| trapped card | 49.8% | 42.6% to 58.3% | 42.5% | 36.2% to 49.7% | 42.1% | 35.0% to 49.7% |

AUC of R1: 0.661 in train, 0.640 in tune, 0.734 without Covid windows. Average precision: 0.241, 0.137 and 0.084.
R0, which is luck, gets 0.165, 0.093 and 0.044.

The choice was made on train only. R0, R2 and R3 on tune are for information.

### Groups of R1

| group | train, 2015 to 2019 | tune | tune without Covid windows |
|---|---|---|---|
| low | 50 of 625, 8.0% | 20 of 465, 4.3% | 4 of 435, 0.9% |
| medium | 83 of 599, 13.9% | 30 of 364, 8.2% | 19 of 339, 5.6% |
| high | 77 of 291, 26.5% | 36 of 232, 15.5% | 19 of 202, 9.4% |

### Groups of the trapped card

| group | train, 2015 to 2019 | tune |
|---|---|---|
| low | 22 of 851, 2.6% | 18 of 516, 3.5% |
| medium | 37 of 483, 7.7% | 68 of 346, 19.7% |
| high | 34 of 111, 30.6% | 43 of 139, 30.9% |

It learned from 1,700 jumps with 100 trapped ones, and for 2015 from only 150 with 5. Most trapped cases are at narrow limits, so this
card may only find stocks with narrow limits.

### Other proofs

- **Shuffles:** none of 1,000 was as good as R1, R3 or the trapped card. 5 were as good as R2
- **Without one whole year:** R1 is chosen in all eight cases
- **Year by year,** R1 found between 24.7% (2018) and 50.7% (2017)
- **Guesses:** 5 of 7 right. The high group of train and the trapped card were better than we guessed

## What this does not show

1. **That the rule works in new years.** Its facts were chosen after we had seen crash rates by price in these same years, tune
   included. Only 2022 and later can test it
2. **That "held up" means much.** By the words of our plan the rule held up. But 669 of 1,000 shuffles would have held up
   too. What counts more is that the whole range lies above 20%
3. **That a jump makes cheap shares dangerous.** Cheap shares crash more often without a jump too
4. **That R1 is better than R3.** The range of their difference on train goes from -2.9 to +4.8

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| four rules, written down first | try many | with many tries one wins by luck |
| cut points from facts only, rounded | cut where crashes differ most | that would fit luck |
| R1, although R3 scored 1.1 points more | R3 | the plan: within 2 points the simpler one. R3 needs a spreadsheet |
| review before the one look | look first | a bug found later could not be repaired honestly |
| `--open-tune`, a tag, and a record written first | open tune as soon as the file is in Git | the next ordinary run would have spent the look |
| keep the weak words "held up", and show next to them how easy they are | change the plan | the plan is fixed |

## Real check output

```text
uv run ruff check
All checks passed!

uv run ruff format --check
204 files already formatted

uv run mypy
Success: no issues found in 142 source files

uv run pytest
1005 passed in 245.08s (0:04:05)
```

Deliberate mistakes in a copy of the code, for Phases 5B and 6 together:

| round | tried | caught | what happened with the rest |
|---|---|---|---|
| before the review | 76 | 65 | 4 change nothing. 7 were real gaps |
| after the review | 20, with the 7 gaps | 19 | the last one was a weak test of mine. Repaired, and then caught |

## Problems and fixes

Worst first. The reviewer found the first six.

1. **An ordinary run would have opened tune.** The frozen rule was already in Git, and that was the only condition. Anybody who ran the
   command again to repair a sentence would have spent the one look. Now it needs `--open-tune` and the tag
2. **The record of the look was written after the look.** With an error in between, tune would have been open and nobody would know.
   Now it is written first, never replaced, and a deleted record is noticed
3. **"It held up" is easy to earn by luck.** The plan stays as it is, and the report says how often luck passes
4. **The plan's main warning was missing in the report:** the scores on train are flattering. It is there now
5. **One sentence of the gate was false:** it called the end of the calendar "the last jump"
6. **Scoring one jump accepted nonsense,** such as a price of -5, and said "high risk". Now it refuses
7. **Two builds gave the same numbers, but the rows of a table in another order.** I saw it only after the look. Repaired with a test. No
   number changed
8. **An old test stopped my first code:** I had typed a number into a file for rules. Repaired
9. **Three starts of the first run failed** because one line was too long. In one of them the command was started all the same, and
   the guard refused, because the code was not in Git. No data was opened

**Slips, logged openly**

- The frozen file was committed once (`5c4a4f2`) before it had its tag and before the review. It was not changed since
- The code for reports changed once after the look, for number 7. The rule, the scores and the record did not

## What did not match the plan

| the plan says | what we did |
|---|---|
| the average of every candidate under shuffles between 17% and 23% | the trapped card had to pass too |
| the command refuses tune if the file is not in Git | it also needs a flag and the tag. Stricter, after the review |
| nothing about it | ranges by the second implementation with other draws, at most 0.3 points apart |

## Limits

1. Tune has 7 quarters and 86 crashes, and 44 of them have a window that can touch the Covid months
2. Ranges draw quarters only and keep the learned rule as it is. The reviewer drew stocks too: R1 on train is then 26.8% to 45.4%
3. The crash rates of the groups changed a lot between the periods. They are no probabilities
4. A share price can be changed by a split without any change in the company. The rule uses the price that people saw on that day
5. The same AI wrote both implementations

## Five interview questions

**1. What is your rule, in one sentence?**
After a sharp rise of a thinly traded stock, a share under Rs 20 was in the high-risk group, Rs 20 to 80 medium, and Rs 80 or more
low. The riskiest 20% of jumps by that order held 36% of the crashes, where luck gives 20%.

**2. Why build a simple rule before machine learning?**
To have something honest to beat. If a model with twelve facts does not beat one look at the price, the model is not worth its
trouble, and I will say so.

**3. Why did you take the rule with the lower score?**
The points card was 1.1 points better, inside the noise. I had written down before that within 2 points the simpler rule wins. On
2020 and 2021 the simple one then did better, but that is one look at seven quarters, and I do not make much of it.

**4. How do you know that your score is not a mistake in the code?**
I mixed up the endings 1,000 times inside each quarter. Then the rule must fall to about 20%, and it did. A second implementation
gave the same 15,276 answers, and a reviewer worked the train numbers out again with own code. None of that proves that the rule works in
new years.

**5. Your plan said "held up". Why are you not happy with it?**
Because I checked how easy it is. Pure luck passes that test two times out of three. I did not change the plan after seeing
results, so I report both: it passed, and passing is cheap. The stronger sign is the range, which stays above 20%.

## Commands

```powershell
uv run exitrisk rule
uv run exitrisk rule --open-tune
uv run exitrisk rule --fact raw_price=33.55
uv run pytest tests/test_rule.py tests/test_rule_command.py
```

`--open-tune` was used one time. Since then the plain command shows the recorded numbers and checks that it gets the same.

## Next step

The owner reads the report and answers open decisions 52 to 55. Phase 7, the models, is not started.
