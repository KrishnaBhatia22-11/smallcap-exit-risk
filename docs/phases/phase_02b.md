# Phase 2b: finish the rules

Date: 2026-12-31. The owner was away and had approved this run in advance. Phase 3 is not approved.

## Goal and gate result

Goal: put the owner's answers to 25 open decisions into the rules, add a comparison group and the
pump-and-dump-like pattern, and rebuild the dataset, all before any study result exists.

**Gate: passed.** Rules version `1.0.0-rc3`, tag `definitions-v1-rc3`. The rules are **not locked**: the
owner gives the tag `definitions-v1` after a review. The manual price check from Phase 2 is still open.

No jump, locked day, crash, trapped case, comparison, pattern or rate was calculated on real data.

## What was built

- Seven changed rules, each with a number in the config and a test.
- A comparison group: up to 5 similar small stocks for each jump, chosen without looking ahead.
- Heavy activity, known on the jump day.
- The pump-and-dump-like pattern, known only later.
- Labels for how each stock's history ends.
- A rebuilt dataset and quality report.
- The project title, and an explanation of what "small" means.

## Files and their purpose

| file | purpose |
|---|---|
| `config/definitions.yaml` | every rule number, now also for `activity` and `comparison` |
| `src/exitrisk/clean/identity.py` | joins a company that comes back with a new symbol and ISIN |
| `src/exitrisk/clean/calendar.py` | leaves out sessions in which no company traded |
| `src/exitrisk/clean/actions.py` | unknown price limit after a large dividend |
| `src/exitrisk/clean/breaks.py` | the stricter limit after an adjusted action |
| `src/exitrisk/clean/stops.py` | the labels stopped, came back later and mass stop |
| `src/exitrisk/jumps/comparison.py` | finds the matches of each jump |
| `src/exitrisk/features/activity.py` | heavy activity |
| `src/exitrisk/evaluate/comparison.py` | averages the matches, then compares |
| `src/exitrisk/evaluate/pattern.py` | counts the pattern |
| `src/exitrisk/evaluate/rates.py` | trapped results from July 2014, and stops with and without mass stops |
| `tests/test_comparison_rules.py`, `tests/test_pattern_rules.py` | tests for the new rules |

## How it works

**Changed rules**

| decision | rule now | number | main tests |
|---|---|---|---|
| 9 | the market return needs enough stocks, else it is unknown | 30 stocks | `needs_at_least_30_stocks` |
| 18 | join a new symbol and ISIN if code and type match and one old stock fits | 1 to 30 calendar days | `new_symbol_and_isin`, `two_fitting_old`, `never_changes_a_join` |
| 18 | longer gaps: "came back later", not "stopped" | none | `stop_labels`, `came_back_under` |
| 19 | mass stop; results with and without | 10 companies | `mass_stop` |
| 20 | main trapped results start later; crashes use every year | 2014-07-01 | `jump_date_decides`, `early_jumps_count` |
| 21 | a trading day needs a company trade | 1 company | `needs_at_least_one_company` |
| 22 | limit unknown after a large dividend | 2% of the last raw close | `limit_is_unknown_from_a_dividend` |
| 25 | large step after an adjusted action is a price break | above 1.25, below 1/1.25 | `large_step_left` |

**New rules**

| rule | numbers | main tests |
|---|---|---|
| comparison group | factor 2, 5 matches, no jump in 60 days, turnover over 60 days | all of `test_comparison_rules.py` |
| heavy activity | 3 times (also 2 and 5), or 5 upper-locked days in 30 | the first ten tests of `test_pattern_rules.py` |
| pump-and-dump-like pattern | heavy activity and a crash or trapped case | the last tests of `test_pattern_rules.py` |

**The comparison group, step by step**

1. Take a jump on day t.
2. List all small stocks that traded that day and did not jump in the last 60 days.
3. Keep those with a similar price and similar trading 30 days earlier.
4. Take the 5 nearest. A stock that jumps later stays in, because on day t nobody could know that.
5. Follow each match with exactly the same rules as the jump.
6. Average the matches of each jump first, so a jump with 5 matches does not count 5 times.

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| every join is a price break (decision 26, waits for the owner) | trust steps under 1.5 times | the publisher's adjustment starts again there |
| only companies are joined | every kind of security | in a fund's ISIN the code names the fund house |
| a match that is left out is not replaced | take the sixth-nearest | the reason lies after day t |
| the jump date itself decides if trapped results are main | a separate list of dates | nobody can forget to pass it |
| a test stops `features/` from using outcomes or stop labels | trust ourselves | those know the future |
| the build stops if a joined ISIN trades again later | guess which price is right | a loud error is better than quiet damage |

The full list of open choices is in `docs/open_decisions.md`, items 26 to 35.

## Real results

These are counts about the data only. Sources: `reports/phase2_data_quality.md`, the built files, and a
comparison of the old and new dataset made for this record.

| fact | before | now | why |
|---|---|---|---|
| rows | 6,863,438 | 6,862,047 | see the next rows |
| real trades | 6,620,195 | 6,620,181 | 14 fund trades of Sunday 2012-11-11 are out |
| added no-trade rows | 243,243 | 241,866 | 1,552 rows of that Sunday are out; 175 rows fill the gaps of joined companies |
| trading days | 3,677 | 3,676 | no company traded on 2012-11-11 |
| stocks | 3,819 | 3,804 | 15 joins |
| companies | 3,197 | 3,182 | 15 joins |
| companies labelled stopped | [X], no label before | 494 | 18 of them are a mass stop on 2015-01-29 |
| companies that came back later | [X], no label before | 55 | every gap is 31 days or more |
| stock-days with an unknown price limit | 1,535 | 4,483 | dividends of 2% or more, or without an amount |
| price break events | 2,136 | 2,153 | 9 joins with a large step, 6 other joins, FEL and LAKSHVILAS |

No price of any trade that was in both datasets changed.

| check | result |
|---|---|
| 9 checks against the source, for 15 years | 0 problems |
| recount with pyarrow and plain Python, sharing no code | rows, prices, joins, stop labels, unknown limits and break events: 0 differences |
| builds repeated | data files identical, also with 2 threads instead of 16 |
| 71 deliberate mistakes in a copy of the code | 60 caught; 8 change no result; 3 were aimed at code that is gone |
| the owner's manual check file | unchanged |

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
98 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 62 source files
(exit code 0)

> uv run pytest
........................................................................ [ 20%]
........................................................................ [ 41%]
........................................................................ [ 62%]
........................................................................ [ 82%]
...........................................................              [100%]
347 passed in 8.77s
(exit code 0)
```

## Problems and fixes

### Found by me

- My first join code stopped on any renamed company. A test caught it.
- One sentence in the quality report would have printed the name of a variable instead of a number. There
  is now a test for that.
- Some tables in the quality report changed their order from run to run. The numbers were right. Fixed,
  with a test.

### Found by a fresh reviewer

- **High.** Prices cannot be compared across the new joins. The publisher's adjustment starts again there.
  CASTROL looked as if it fell 68% on a day on which it opened 4% higher. In 6 of the 15 joins nothing
  would have caught it. Now every join is a price break.
- **Medium.** My text for decision 26 gave only half of the reason, and said that no notice explains the
  steps. MONNETISPA has one. Corrected.
- **Medium.** A company that went back to an older symbol was not joined, against the owner's rule. Fixed.
  It changes nothing in today's data.
- **Medium.** The distance formula of the comparison group was right but not really tested. 40 of the
  reviewer's 71 mistakes were not noticed by my tests. I added tests.
- **Medium.** If an old ISIN trades again after a join, the build stops. This was not written down. It is
  now, as decision 35.
- **Low.** Early weekly windows were left out of a rate without a count. Now counted.
- **Low.** The test that protects features did not cover the stop labels. Now it does.

The reviewer also wrote the matching rule again from the owner's words. On 12 random made-up markets, 2,099
jumps with matches gave 0 differences.

## Limits

- Two values, price and turnover, do not make two stocks truly alike. A difference will not prove a cause.
- The pattern describes prices. It never shows that anybody manipulated a stock.
- Upper-locked days at low prices can be accidents of rounding, and they count for heavy activity.
- The reason why a stock stopped trading is still not in the data.
- The rules have run on made-up tables only. How many jumps will have a match is [X].
- The manual price check is still open, and the GitHub workflow has never run.

## Interview questions

**1. Why do you need a comparison group?**
If 15% of jumps crash, that sounds bad. If 15% of similar quiet stocks also crash, the jump tells us
nothing. The comparison group shows what is normal at that time.

**2. Why do you keep a comparison stock that jumps a week later?**
On the jump day nobody could know that. Removing it would use the future and would make the comparison
group look calmer than it really was.

**3. Why average the matches of each jump first?**
Otherwise a jump with 5 matches would count 5 times and a jump with 1 match once. Each jump should have
the same weight on both sides.

**4. Heavy activity may be a feature, but the pattern may not. Why?**
Heavy activity uses only days up to the jump. The pattern contains the ending. A model that sees the
ending would look perfect and be useless.

**5. What was the most important mistake you found?**
Joining two halves of a company looked harmless. But the adjusted prices started again at the join, so
one company seemed to lose 68% in a day. My own checks compared rows with the source and could not see it.
An independent reviewer did.

## Run it again

```powershell
uv sync
uv run exitrisk panel
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
uv run exitrisk word docs/phases/phase_02b.md
```

## Next step

1. The owner finishes the 20 rows in `reports/phase2_manual_check.csv`.
2. The owner reviews the rules and answers items 26 to 35 in `docs/open_decisions.md`.
3. The owner approves the tag `definitions-v1`. Only then comes a plan for Phase 3.
