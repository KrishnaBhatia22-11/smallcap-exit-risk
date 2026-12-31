Original brief. Where it differs, phase1_approved_decisions.md wins.

---

Read CLAUDE.md, docs/data_card.md and reports/phase0_data_profile.md first.

GOAL OF PHASE 1
Turn the project's rules into exact, tested, locked definitions. Do NOT run them
on the real dataset and do NOT report any real jump or crash counts.

FIRST
Tell me which rules below are unclear, contradictory or impossible with our
columns. Then show your plan and wait for my approval.

DEFINITIONS TO LOCK
Trading calendar: every date on which NSE stocks traded in the dataset. A
"trading day" always means a day in this calendar.

No-trade day: the stock has no row on a trading day between its first and last
date. Keep the day, carry the last adjusted close forward, set volume to 0.

Small stock on day t: not in the top-500 liquidity list valid on day t, has at
least 60 trading days of history, traded on at least 45 of the last 60 trading
days, and has a raw close of Rs 5 or more.

Small-stock market return: the median one-day return of all small stocks that
traded on both that day and the previous trading day.

Jump: the first day t when the stock's 30-trading-day adjusted return minus the
compounded small-stock market return is 0.50 or more. After a jump, the same
stock cannot have another until 61 trading days later.

Price limits: infer them. Allowed limits are 2%, 5%, 10% and 20%. A move matches
if the raw close is within one price tick, or 0.1% of prev_close if larger, of
the limit price. Use the exchange's reported prev_close.

Upper-locked day: traded, high equals low, close above prev_close, matches a limit.
Lower-locked day: traded, high equals low, close below prev_close, matches a limit.

Entry: the adjusted close on the first trading day after the jump that traded
and was not upper-locked, within 5 trading days. If there is none, mark the jump
"not enterable". Keep it in the data and count it separately.

Outcome window: the 60 trading days after the entry day.

Crash: any adjusted close in the window at or below 0.60 times the entry price.

Trapped: 3 or more trading days in a row in the window that are lower-locked or
no-trade, with at least one lower-locked day. Report runs made only of no-trade
days separately.

Exit gap: the decision day is the first adjusted close at or below 0.90 times
entry. The exit is the adjusted close on the first later day that traded and was
not lower-locked. Exit gap = exit price / decision price - 1. If there is no
decision day, it is null. If there is no exit in the window, mark "no exit".

Stopped trading: no trades from some day in the window until the end of the
dataset, for at least 60 trading days. Keep it as its own outcome.

Incomplete: the window runs past the end of the dataset. Exclude it from rates,
but count it.

Time periods: train 2012-2019, tune 2020-2021, final test 2022 to September
2026. A jump belongs to a period by its jump date. Leave a gap of at least 60
trading days so no earlier outcome window overlaps the next period.

Sensitivity values, fixed now: jump 0.40, 0.50, 0.75. Crash 0.30, 0.40, 0.50.
Window 30, 60, 90 trading days.

TASKS
1. Write docs/definitions.md in simple words. For each rule give the exact
   rule, the reason, a small worked example and its weakness.
2. Write config/definitions.yaml with every number. No rule number may be typed
   directly in Python code.
3. Write a validated Pydantic loader in src/exitrisk/config.py.
4. Write small pure functions for: calendar gaps, limit detection, locked days,
   market return, jump detection, entry, crash, trapped, exit gap, stopped
   trading and incomplete windows.
5. Write tests BEFORE the functions, using tiny hand-made price tables:
   - a clear jump, and one just below 0.50
   - one long rise counts as a single jump
   - a new jump is allowed after exactly 61 trading days, not 60
   - a 1:1 bonus is not a crash
   - entry skips an upper-locked day
   - a jump with no entry in 5 days is "not enterable"
   - 2 locked days are not trapped, 3 are
   - 3 no-trade days alone are reported separately, not as trapped
   - exit gap when locked for several days, and when there is no exit
   - a stock that stops trading is kept
   - an incomplete window is excluded from rates but counted
   - deleting data after day t never changes whether day t is a jump
6. Write docs/finance_basics.md: explain price limits, circuits, splits,
   bonuses, delivery %, liquidity and survivorship bias to a beginner, with 10
   self-test questions and answers.
7. Add the choices and rejected options to docs/decisions.md.
8. Commit as "phase 1: lock definitions" and create the Git tag definitions-v1.

RULES FOR THIS PHASE
- Do not load real price files anywhere, including in tests.
- If a rule must change, ask me first and explain why.
- After the tag, any change needs a new version and a logged reason.

DONE WHEN
- every definition has at least one test
- ruff, mypy and pytest pass
- the tag definitions-v1 exists

FINISH WITH THE CLAUDE.md REPORT FORMAT, plus:
- a table of every definition, its number and its test
- the 3 weakest definitions and why
Then STOP. Do not start Phase 2.
