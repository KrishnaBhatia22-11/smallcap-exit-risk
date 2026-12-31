# Phase 1: define and test the rules

Date: 2026-12-31. The owner was away and had approved the phase in advance.

## Goal and gate result

Goal: turn the study's rules into exact definitions with tests, without running them on real data.

**Gate: passed.** Every rule has at least one test, and ruff, format, mypy and pytest pass. The tag is
`definitions-v1-rc1`. The rules are **not locked** until the owner has reviewed them.

No rule was run on real data. No real jump, crash or trapped case has been counted.

## What was built

- 22 definitions in simple words, each with a reason, an example and a weakness.
- One config file with every number, and a strict loader that refuses mistakes.
- Small functions for every rule, written after their tests.
- A beginner's guide to the finance terms, with 10 questions and answers.
- Expected results, written before any result exists.
- A list of choices the owner must review.

## Files and their purpose

| file | purpose |
|---|---|
| `config/definitions.yaml` | every rule number |
| `src/exitrisk/config.py` | reads and checks that file |
| `src/exitrisk/clean/` | calendar, no-trade days, security type, identity, price breaks, ex-dates |
| `src/exitrisk/jumps/` | small stock, market return, limits, locked days, jumps, periods |
| `src/exitrisk/outcomes/` | entry, crash, trapped, exit gap, stopped, weekly, exclusions |
| `src/exitrisk/evaluate/` | counts, rates and the 7 sensitivity runs |
| `docs/definitions.md` | the rules in words |
| `docs/open_decisions.md` | choices to review |
| `docs/expected_results.md` | what we expect and what would prove us wrong |
| `docs/finance_basics.md` | the finance terms |

## How it works

1. The clean functions turn source rows into one row per stock and trading day.
2. The jump functions work on all stocks at once. They look only backwards.
3. For each jump, `evaluate_jump` applies the outcome rules to that one stock.
4. `summarise` counts every jump once: in the rates, or under the reason it was left out.

## Decisions and rejected options

The full lists are in `docs/decisions.md` and `docs/open_decisions.md`. The most important ones:

| choice | rejected | why |
|---|---|---|
| complete silence is not weekly trading | the literal reading | it would hide the worst cases |
| exclusions never change which days are jumps | restart the wait after an excluded jump | that would use the future |
| a changed company code is not linked | link every symbol within 30 days | it could merge two companies |
| the config is the only place with numbers | constants in the code | two copies can differ |

## Real results

There are no data results in this phase, on purpose. Test facts:

| fact | value |
|---|---|
| definitions | 22 |
| test functions in the project | 153 |
| test cases that ran | 199 |

## Real check output

```text
> uv run ruff check
All checks passed!
(exit code 0)

> uv run ruff format --check
67 files already formatted
(exit code 0)

> uv run mypy
Success: no issues found in 48 source files
(exit code 0)

> uv run pytest
........................................................................ [ 36%]
........................................................................ [ 72%]
........................................................                 [100%]
200 passed in 3.64s
(exit code 0)
```

## Problems and fixes

### Found by rereading my own code

| problem | fix |
|---|---|
| Days with an unknown market return were removed before days were counted, so the 61-day wait could be wrong | A failing test first, then the fix |
| A test helper changed the factor but not the adjusted price | The helper was fixed |

### Found by changing each number a little

I changed every number in the config up and down in a scratch copy. For 7 of them, at least one change
went unnoticed. I added tests for the ones that matter. One change still passes: the rounding guard of
one billionth, moved by 10%.

### Found by a fresh reviewer

A separate agent with no knowledge of my reasoning tried to break the rules. Every finding was real.

| level | problem | what was done |
|---|---|---|
| high | A stock that locked twice and then vanished counted as "weekly" and left the main trapped rate | 3 weeks with a trade are needed, and a stock that stops is never left out |
| high | A jump with a rights issue and a price break was never put back in any version | New version `with_all_excluded`, and a count for each problem |
| medium | A stray later row could undo an identity link and change an old jump | Links use only what was known on that day; two future-deletion tests |
| medium | Two rows for one stock and day shifted every day count | This is now an error |
| medium | A misspelled event name excluded nothing, without a warning | Names come from a fixed list |
| medium | Missing ISINs crashed or merged stocks | This is now a clear error |
| medium | Many small code changes went unnoticed by the tests | New tests; the changes were tried again |
| low | Stocks that vanished right after a jump were not counted as stopped | Counted separately |
| low | Doubtful locked days under Rs 10 were not reported | Trapped cases that depend on them are counted |
| low | Counts for overlaps, buybacks and exit gaps were missing | Added |
| low | Nothing enforced the 2012 start | An earlier calendar is now an error |
| low | Two ways to misuse functions with added no-trade rows | One is handled, one is an error |
| low | One sentence in `open_decisions.md` was wrong | Corrected |

After the fixes, 31 deliberate code mistakes were tried. The tests caught 29. The other two do not
change any result.

## Limits

- A test can only check cases somebody thought of.
- The rules have not met real data. Phase 2 may show cases that need a new rule.
- There is no comparison group, so a crash rate alone cannot show that jumps are dangerous.
- "Small" means "less traded", because company size is not in the data.
- Price limits are inferred and never certain.

## Interview questions

**1. How do you prove that jump detection does not use the future?**
A test builds random stocks, finds the jumps, then deletes everything after a day and runs it again. The
jumps up to that day must be the same. This is repeated for many days. Stock identity has the same kind
of test.

**2. Why is being small checked 30 days before the jump?**
A jump brings heavy trading. That can push a stock into the top 500, so checking on the jump day would
remove some of the strongest jumps.

**3. Why must excluded jumps still start the 61-day wait?**
A jump may be excluded because of something that happens after it. If that changed which days are jumps,
the future would decide the past.

**4. What was the most useful bug the review found?**
A stock that locked twice and then vanished was treated as a weekly trader and left out of the trapped
rate. The worst cases were hidden, and the result looked better than it should.

**5. How do you know your tests are good?**
I broke the code on purpose. If a test still passed after a wrong change, I wrote a better test.

## Run it again

```powershell
uv sync
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
uv run exitrisk word docs/phases/phase_01.md
```

## Next step

The owner reviews `docs/definitions.md` and `docs/open_decisions.md`. After that the rules can be locked
with the tag `definitions-v1`. Phase 2 was approved in advance and follows directly.
