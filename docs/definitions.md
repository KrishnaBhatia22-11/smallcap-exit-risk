# Definitions

**The rules are LOCKED. Version `1.1.0`, tag `definitions-v1.1.0`, locked on 2026-12-31.**

**No rule changes after the first outcome is seen.** The only way to change one is a new version, with a reason in
`docs/decisions.md` and the owner's approval, and the results of the old version stay visible next to the new ones.

| version | what the owner approved | what we had seen by then |
|---|---|---|
| `1.0.0`, tag `definitions-v1` | the first locked rules | nothing. No rule had been run on real data |
| `1.1.0-rc1` | the market return (rule 6) and cheap shares (rule 14) | the number of jumps, but no outcome |
| `1.1.0-rc2` | the stock's own rise (rules 7 and 8), doubtful days (rule 18), all demergers (rule 19), and results that are always shown (rule 26) | the number of jumps, but no outcome |
| `1.1.0`, tag `definitions-v1.1.0` | the lock. No rule and no number differs from `1.1.0-rc2` | the number of jumps, but no outcome |

Every number lives in `config/definitions.yaml`. The owner's answers are in `docs/open_decisions.md`.

Words used everywhere:

- **Day t** is the day being checked. **Day t-30** is 30 trading days earlier.
- **Adjusted close** is the close made comparable across splits, bonuses, dividends and adjusted
  demergers.
- **Traded** means the stock has a real row in the source data on that day.

## Summary table

| rule | number | tests, in `tests/` |
|---|---|---|
| Trading calendar | 1 company trade | `test_clean_rules.py`: `calendar_is_every_date`, `needs_at_least_one_company`; `test_panel.py`: `session_without_companies` |
| No-trade day | none | `test_clean_rules.py`: `no_trade_days_are_added_only`, `added_days_cannot_look` |
| Security type | ISIN `INE` and `01` | `test_clean_rules.py`: `only_ordinary_shares` |
| Stock identity | 30 calendar days | `test_clean_rules.py`: `new_symbol_under`, `new_isin_under`, `reused_symbol`, `already_traded_elsewhere`, `different_kind`, `company_code_is_seven`, `chain_of_split`, `new_symbol_and_isin`, `going_back_to_an_older_symbol`, `funds_of_one_fund_house`, `two_fitting_old`, `two_new_stocks`, `still_trades`, `last_trade_before_the_new_isin`, `never_changes_a_join`, `later_stray_row`, `deleting_the_future_never_changes_an_identity` |
| Small stock | 60, 45 of 60, Rs 5, top 500 | `test_jump_rules.py`: `history_needs_60`, `needs_45`, `raw_close_must`, `no_trade_day_uses`, `top_list_member`, `fund_is_never` |
| Market return | 30 days, list of day t-30, at least 30 stocks | `test_jump_rules.py`: all tests with `market_return` in the name |
| Jump | 30 days, own return 0.50 and excess 0.50 | `test_jump_rules.py`: `clear_jump`, `both_returns`, `no_jump_on_a_day`, `excess_is_stock`, `eligibility_is_checked`, `deleting_the_future` |
| Next jump | 61 days and a traded day on which the stock was not in a jump | `test_jump_rules.py`: `one_long_rise`, `new_jump_after_61`, `needs_the_excess_to_fall`, `either_return_ends`, `fall_on_a_no_trade`, `wait_counts` |
| Price limit | 2, 5, 10, 20%; Rs 0.05 or 0.1%; dividend of 2% | `test_jump_rules.py`: `each_limit`, `tolerance_is`; `test_clean_rules.py`: `limit_is_unknown` |
| Locked day | under Rs 10 is low confidence | `test_jump_rules.py`: `upper_and_lower`, `not_locked_when`, `unknown_limit`, `under_10_rupees`, `no_trade_day_is_never` |
| Entry | 5 days | `test_outcome_rules.py`: six `entry` tests |
| Outcome window | 60 days | `test_outcome_rules.py`: `window_is_exactly_60` |
| Crash | fall of 0.40 | `test_outcome_rules.py`: `crash_at_exactly`, `crash_outside`, `bonus_is_not_a_crash` |
| Trapped | 3 days in a row; main results from 2014-07-01 and from Rs 10 | `test_outcome_rules.py`: `two_locked_days`, `locked_and_no_trade`, `only_no_trade_days`, `run_must_be_inside`, `depends_on_silence`, `trapped_days_start`, `low_confidence_locked`, `jump_date_decides`, `early_jumps_count`, `early_exit_gaps`, `cheap` |
| Exit gap | fall of 0.10 | `test_outcome_rules.py`: all tests with `exit` in the name |
| Stopped trading | 60 silent days; mass stop from 10 companies | `test_outcome_rules.py`: all tests with `stop` in the name, `came_back_under`; `test_clean_rules.py`: `stop_labels`, `mass_stop` |
| Weekly trading | 1 day a week, 3 weeks | `test_outcome_rules.py`: all tests with `weekly` in the name, `short_holiday_week`, `total_silence` |
| Price break | 1.5 times; above 1.25 after an adjusted action; every join; 134 doubtful days | `test_clean_rules.py`: `price_break_starts`, `adjusted_bonus`, `small_dividend`, `large_step_left`; `test_panel.py`: `events_hold`, `first_day_after_a_join`; `test_doubtful_days.py`: all tests |
| Corporate actions | none | `test_outcome_rules.py`: `what_excludes`, `windows_for_exclusions`, `exclusions_cover`, `result_versions`, `two_reasons`, `unknown_event_name` |
| Incomplete | 60-day window, 5 entry days | `test_outcome_rules.py`: `no_entry_yet`, `incomplete_and_not_enterable` |
| Overlapping windows | none | `test_outcome_rules.py`: `overlapping_windows` |
| Time periods | drop the last 95 days | `test_jump_rules.py`: `periods_drop`; `test_outcome_rules.py`: `end_of_a_period` |
| First possible jump | the 90th trading day | `test_jump_rules.py`: `first_possible_jump` |
| Sensitivity | 7 runs | `test_outcome_rules.py`: `seven_runs`, `crash_falls_mean` |
| Comparison group | 5 matches, factor 2, 60 days | `test_comparison_rules.py`: all tests |
| Heavy activity | 3 times (also 2 and 5), or 5 locked days in 30 | `test_pattern_rules.py`: the first ten tests |
| Pump-and-dump-like pattern | none of its own | `test_pattern_rules.py`: the tests after the heading `The pattern` |
| Results that are always shown | none | `test_marks.py`: all tests; `test_outcome_rules.py`: `result_versions` |

---

## 1. Trading calendar

**Rule.** Every date on which at least one company share traded. The dates are numbered 0, 1, 2 and so
on. Short and weekend sessions stay if companies traded. A date on which only funds traded is not a
trading day, and its rows are left out and counted. "60 days" always means 60 steps in this list.

**Reason.** Weekends and holidays should not count as waiting time, and neither should a session in
which no company could trade.

**Example.** Monday and Wednesday have trades and Tuesday is a holiday. Wednesday is one trading day
after Monday.

**Weakness.** Special sessions, such as the one-hour Diwali session, count as full days.

## 2. No-trade day

**Rule.** A trading day between a stock's first and last row on which it has no row. We add a marked
row: `traded` is false, volume is 0, the raw prices are empty, and the last adjusted close is
carried forward.

**Reason.** Days on which nobody could sell are the point of the study. They must not vanish.

**Example.** A stock closes at 10 on Monday, has no row on Tuesday and closes at 12 on Wednesday.
Tuesday gets a marked row with adjusted close 10 and volume 0.

**Weakness.** A missing row can also mean the publisher removed a bad row. We cannot tell which.

## 3. Security type

**Rule.** Only ordinary company shares are studied: the ISIN starts with `INE` and has `01` as its
8th and 9th characters. Funds, ETFs, rights entitlements, DVRs and anything unknown are left out of
jumps and of the market return, and are counted.

**Reason.** An ETF or a one-week rights entitlement is not a small company.

**Example.** `INE753W20010` has `20` in those places. It is a rights entitlement, so it is left out.

**Weakness.** It reads a code pattern, not an official list. One DVR, GATECHDVR (`INE224E01036`), has an
ordinary-looking ISIN, so it is named in the config. Others could exist.

## 4. Stock identity

**Rule.** Rows share one `stock_id` if they share an ISIN. A new ISIN under the same symbol is also
the same stock if it starts at most 30 calendar days after the old one ended, has the same company
code (the first 7 characters) and kind, and has never traded before.

A new ISIN under a **new symbol** is also the same stock if all of this is true: it is a company, the
company code and kind match, the old stock's last trade was 1 to 30 calendar days earlier, the new ISIN
never traded before, and exactly one old stock fits. If more than one old stock fits, or one old stock
fits two new ones on the same day, nothing is joined.

Everything else that looks like a link is listed as doubtful and is not linked. The `stock_id` is the first ISIN. A link uses only
what was known on the first day of the new ISIN, so later rows can never change it. Rows without an
ISIN are not guessed: they stop the build.

**Reason.** A split usually creates a new ISIN. Without a link, the old one would look as if it had
stopped trading.

**Example.** Symbol AAA changes from `INE111A01011` to `INE111A01029` one day later: one stock. If
AAA moves to `INE222B01011`, that is another company: two stocks.

**Weakness.** A company that returns after more than 30 days with a new ISIN becomes a new stock. The
old one is labelled "came back later" (rule 16). Prices before and after a join under a new symbol cannot
be compared, because the publisher's adjustment starts again there and some companies restructured while
they were away. So the first day after such a join is a price break (rule 18). If an old ISIN trades again
after the join, the build stops with an error.

## 5. Small stock on a day

**Rule.** All of these are true, counting the day itself:

- it is an ordinary company share
- it is not in the top-500 trading-value list valid on that day
- it has at least 60 trading days of history
- it traded on at least 45 of the last 60 trading days
- its last real raw close is Rs 5 or more

If no list is valid on that day, the stock does not count as small.

**Reason.** This leaves out large stocks, very new stocks, stocks that hardly trade, and prices so low
that one tick is a big move.

**Example.** A stock with 59 days of history is not small today. Tomorrow it can be.

**Weakness.** "Small" here means "less traded". We have no company size.

## 6. Small-stock market return

**Rule.** The market's 30-day return on day t is the median of the 30-trading-day adjusted returns,
from day t-30 to day t, of all company stocks that were small on day t-30 and traded on day t. It is
unknown if there are fewer than 30 such stocks.

**Reason.** It shows what a typical small stock did, so a rise of the whole market is not called a
jump. It uses the same stocks, the same days and the same return as the jump rule. Using the list of
day t-30 matters: today's list would drop stocks that fell below Rs 5 since then and make the market
look better than it was.

**Example.** Over 30 days three stocks return -4%, 2% and 90%. The median is 2%.

**Changed in 1.1.0.** Before, we took the median one-day return of each day and linked 30 of them.
That line drifts downward, because small stocks fall more often than they rise, and their rises are
larger than their falls. The middle of one day misses the large rises. So jumps were too easy to reach. A small example is in `docs/phase3_explained.md`.

**Weakness.** A stock that does not trade on day t is left out, also if it stopped trading in between.
A stock that had no trade on day t-30 itself is measured from its last close before.

## 7. Jump

**Rule.** The first day t on which all of these are true:

- the stock traded on day t
- it was small on day t-30
- its **own return**, the adjusted return from day t-30 to day t, is 0.50 or more
- its **excess return**, the own return minus the market's 30-day return on day t (rule 6), is 0.50 or more
- it may have a new jump (rule 8)

A stock is **in a jump** on a day if both returns are 0.50 or more.

**Reason.** A rise of half in about six weeks is a rise people notice, and 0.50 above the market means that it was
not just a good time for all small stocks. Being small is checked on day t-30, because the jump itself can push a
stock into the top 500. Nothing after day t is used.

**Example.** A stock goes from 100 to 170 while the market gains 10%. The excess is 0.70 - 0.10 =
0.60, and its own return is 0.70, so this is a jump. If a stock gains 40% while the market falls 15%, the excess is
0.55, but the stock itself rose less than half. That is not a jump.

**Changed in 1.1.0.** Version `1.1.0-rc1` asked only for the excess. Then 418 of its 3,634 jumps had risen less than
50% themselves: they passed because the middle stock fell. That is not a sharp price rise.

**Weakness.** The jump is seen only when both returns reach 0.50, which can be well after the rise began. A stock
already in a jump when it becomes eligible is seen late. Rule 26 says how we show these jumps.

## 8. Next jump of the same stock

**Rule.** At least 61 trading days after the last jump, and only if the stock was **not in a jump** (rule 7) on at
least one traded day in between: its own return, its excess return or both were below 0.50. A day on which the
market return is unknown does not count for this. Jumps that could not be entered, or that are later excluded, still
start the wait.

**Reason.** One long rise must not be counted many times. Exclusions depend on later events, so they
must not change which days are jumps.

**Example.** Jump on day 0, and the excess falls to 0.40 on day 31. Day 60 cannot be a jump; day 61
can. If both returns stayed at 0.50 or more all the time, there is no second jump.

**Weakness.** With late entries or the 90-day window, two windows can still overlap. They are flagged.

## 9. Price limits

**Rule.** The allowed limits are 2%, 5%, 10% and 20%. The raw close matches a limit if it is within
Rs 0.05 of the limit price, or within 0.1% of `prev_close` if that is larger. If two limits match,
the nearest one is used. On the ex-date of a split, bonus, demerger or rights issue the limit is
unknown. It is also unknown if the dividends of that day are 2% or more of the last raw close, or if a
dividend's amount is missing. If the stock did not trade on the ex-date, this moves to its next traded
day.

**Reason.** The data has no price limits. On these ex-dates `prev_close` still shows the old price, so
a limit worked out from it would be wrong.

**Example.** `prev_close` is 100, so the 5% limit is 105. A close of 104.96 matches; 104.90 does not.

**Weakness.** At low prices Rs 0.05 is a large step, so matches can be accidents. The real limit that
day is never known for certain.

## 10. Locked days

**Rule.** Upper-locked: the stock traded, its high equals its low, it closed above `prev_close`, and
the close matches a limit. Lower-locked: the same, but it closed below `prev_close`. A locked day
with a raw close under Rs 10 is marked low confidence. A day with an unknown limit is never locked.

**Reason.** One price all day at the limit is the clearest sign that only one side wanted to trade.

**Example.** `prev_close` is 100 and every trade is at 95. Holders could hardly sell: lower-locked.

**Weakness.** It is strict. A stock that trades at 97 and then sticks at 95 all afternoon is not
counted. A single small trade at 95 is counted.

## 11. Entry

**Rule.** The adjusted close on the first of the next 5 trading days on which the stock traded and was
not upper-locked. If there is none, the jump is "not enterable": it is kept and counted, but is not
in the rates. If the reason is that the stock stopped trading, that is counted separately. If the data ends before the 5 days are over, it is "incomplete".

**Reason.** A buyer cannot buy while a stock is upper-locked.

**Example.** Jump on day 0, upper-locked on days 1 and 2, normal on day 3. Entry is on day 3.

**Weakness.** It assumes the buyer gets the closing price in any amount, without cost.

## 12. Outcome window and incomplete

**Rule.** The 60 trading days after the entry day. If they run past the end of the data, the jump is
"incomplete": counted, but not in the rates, even if it has already crashed.

**Reason.** Counting only the crashes we have already seen would make the rate too high. Counting the
rest as "no crash" would make it too low.

**Example.** Entry on day 1: the window is days 2 to 61. A fall on day 62 does not count.

**Weakness.** Crashes after day 60 are not seen.

## 13. Crash

**Rule.** Any real trade in the window closes at or below 0.60 times the entry price, adjusted.

**Reason.** Losing 40% in about three months is a crash in plain words. Adjusted prices stop a split or
bonus from looking like one.

**Example.** Entry at 100. A close of 60.00 is a crash; 60.01 is not. After a 1:1 bonus the raw price
halves but the adjusted price does not, so there is no crash.

**Weakness.** It ignores falls inside the day, and it says nothing about a later recovery.

## 14. Trapped

**Rule.** 3 or more trading days in a row, inside the window, that are lower-locked or no-trade, with
at least one lower-locked day. Silent days after the stock's last row count as no-trade, but cases
that depend on them are flagged. Cases that depend on low-confidence locked days (raw close under
Rs 10) are flagged too. Runs made only of no-trade days are reported separately.

The main trapped results use jumps from 2014-07-01 onward whose raw close on day t is Rs 10 or more.
Two groups are shown separately: cheaper jumps from 2014-07-01 onward, and all jumps before that date.
The same goes for the exit gap (rule 15) and the pattern (rule 25). Crash results use every year and
every price. A match must be in the same group as its jump, by its own raw close on day t.

**Reason.** Several days without a chance to sell is the risk the study asks about. The one
lower-locked day shows that sellers were waiting. In the earlier years many rows are missing from the
data, so "no trade" is less certain there. For very cheap shares almost any one-price day looks locked,
because one price step is close to a limit.

**Example.** Lower-locked, no trade, no trade: trapped. Three no-trade days: not trapped, but counted
in the separate group.

**Weakness.** A no-trade day may be a removed bad row, a trading halt, or a day nobody cared.

## 15. Exit gap

**Rule.** The decision day is the first real trade in the window that closes at or below 0.90 times
entry. The exit is the first later day in the window on which the stock traded and was not
lower-locked. Exit gap = exit price / decision price - 1. Without a decision day it is empty. Without
an exit day in the window it is "no exit", and the days remaining are stored.

**Reason.** It measures what waiting to sell cost someone who had decided to sell.

**Example.** Decision at 90, two locked days, exit at 60. The gap is 60 / 90 - 1 = -33%.

**Weakness.** A decision on the last window day is always "no exit". The days remaining show this.

## 16. Stopped trading

**Rule.** The stock's first silent day is inside the window, and it never trades again up to the end of
the data.

- If a new stock with the same company code starts later, it is "came back later", not "stopped".
- Otherwise, with at least 60 silent days it is "stopped". With fewer it is "stop unconfirmed".
- A stop is a "mass stop" if 10 or more companies share the last trade date.

Stopped stocks stay in the denominator. We also report the crash rate as if every stopped stock had
crashed. Every stopped result is given with mass stops and without them. "Without" means that those
jumps are left out completely.

These labels use the future. They must never be a feature.

**Reason.** Leaving these stocks out would hide some of the worst cases (survivorship bias).

**Example.** The last trade is on day 4 and the data ends 60 days later: stopped.

**Weakness.** We do not know why it stopped. A merger can be good for holders.

## 17. Weekly trading

**Rule.** Split the window into weeks, Monday to Sunday, and count only market days inside the window.

- A week with fewer than 2 such market days is skipped. It does not count and does not break a run.
- A week counts if the stock traded on at most one day.
- The window is flagged if 3 or more counted weeks come in a row and the stock traded in at least 3 of
  them.
- A window in which the stock stops trading for good is never flagged.

The main trapped rate leaves flagged windows out. The rate with them is reported too, and so is the
rate that also leaves out windows with complete silence.

**Reason.** Some stocks seem to be allowed to trade once a week. Four quiet days a week would make them
look trapped all the time. Complete silence is different: it can be the worst outcome of all, so it
is not left out.

**Example.** Trades on three Mondays in a row and on nothing else: flagged. One trade and then silence
for 8 weeks: not flagged.

**Weakness.** Holders of weekly stocks really cannot sell on most days, so the main rate may be too
low. The flag also covers the whole window: a real 3-day lock in week 1 is left out if weeks 7 to 9
look weekly. That is why both rates are reported.

## 18. Unexplained price break

**Rule.** The open is at least 1.5 times, or at most 1/1.5 of, the last adjusted close, after any
adjustment is applied. On the day of an adjusted action the limit is stricter: a step above 1.25 times,
or below 1/1.25, is a break too. The first day after a join under a new symbol and ISIN is always a break,
whatever the step (rule 4). Every day on the **list of doubtful days**, `config/doubtful_days_v1.csv`, is a break
too, whatever the step. That list has 134 days from 2012 to 2026 on which a price check found that our adjustment
or our list of actions is wrong or may be wrong (`reports/price_audit.md`). 50
days have strong evidence and 84 weak. No price is changed because of it. The rules hold the checksum of the file,
so another list needs a new version.

A jump is left out of the main rates if there is a price break from the first day of its
return to the end of its outcome window. We count these jumps and also show results with them.

**Reason.** Normal limits stop most stocks from moving more than 20% in a day. A bigger step usually
means an adjustment is missing. A doubtful day has a smaller error, but it is an error we know of.

**Example.** Last close 9.85, next open 965.50, no action: a break. A 1:1 bonus with the right factor is
not a break.

**Weakness.** It misses smaller errors, and it can catch a real move after a long halt. The column
`price_break` in the panel holds only the 1.5 rule. The full list is in `events.parquet`. Most doubtful days are
missing dividends of a few percent, so some good jumps are left out too. The price check could not find a missing
dividend for a stock that Yahoo does not cover.

## 19. Corporate actions

**Rule.** A jump is left out of the main rates if there is a demerger of any kind, a rights issue or a merger from the
first day of its return to the end of its outcome window. A demerger counts also if the publisher adjusted the price
for it. Buybacks stay in and are flagged. We count these jumps, and the ones with a demerger apart. We also show
results with these jumps put back, with only the demergers put back, with price-break jumps put back, and with
everything put back. A jump with both problems is counted once as left out, and in the separate count of each
problem.

**Reason.** These events move the price without a real gain or loss for holders. The adjustment for a demerger is an
estimate from one opening price. A price check found that 3 of 98 look wrong, and that up to 6 may be.

**Changed in 1.1.0.** Before, a jump with an adjusted demerger stayed in and was only flagged.

**Example.** The jump is on day 100. A rights issue on day 71 excludes it; one on day 70 does not,
because the return compares day 100 with the close of day 70.

**Weakness.** Most demergers are adjusted well, so some good jumps are left out. Mergers may not be marked in the data
at all.

## 20. Time periods

**Rule.** Train 2012 to 2019, tune 2020 to 2021, test 2022 to the end of the data. A jump belongs to the
period of its jump date. Jumps in the last 95 trading days of each period are dropped and counted.

**Reason.** 95 days = 5 to enter + the longest window of 90. No outcome can then reach into the next
period, and every run uses the same jumps.

**Example.** The last usable jump has exactly 95 trading days after it inside its period.

**Weakness.** About four and a half months of jumps are lost in each period.

## 21. First possible jump

**Rule.** The 90th trading day of the calendar: 60 days of history, then 30 days of return.

**Reason.** The study uses data from 2012 onward, so early 2012 is a warm-up.

**Example.** If day 0 is the first trading day of 2012, no jump can come before day 89.

**Weakness.** Older companies also have to wait, although they had history before 2012.

## 22. Sensitivity runs

**Rule.** One base run, then six runs that change one value each: jump 0.40 or 0.75, crash fall 0.30 or
0.50, window 30 or 90. The crash falls mean 0.70, 0.60 and 0.50 times the entry price. The two jump runs change the
line for the excess return only. The stock's own return must be 0.50 or more in every run, because one value changes
at a time.

**Reason.** It shows whether the answer depends on numbers we picked.

**Example.** The run "crash 0.3" keeps the jump at 0.50 and the window at 60.

**Weakness.** It does not test two changes at once. With 0.40, a jump is added only if the market
itself rose, or if an earlier jump moved the 61-day wait. The mark for late jumps (rule 26) always uses 0.50.

## 23. Comparison group

**Rule.** For each jump on day t, a stock can be a match if all of this is true:

- it is a company that was small on day t-30
- it traded on day t
- its excess return on day t is known and below the jump threshold (0.50 in the base run)
- it had no jump from day t-60 to day t

This is stricter than "not in a jump": a stock that beat the market by 0.50 is no match, even if its own rise was
smaller.

Two values known on day t-30 must be close to those of the jump: the median daily turnover over days
t-89 to t-30, with no-trade days as 0, and the last raw close. Each must be within a factor of 2. We
take up to 5 with the smallest `|ln(turnover ratio)| + |ln(price ratio)|`. Ties go to the lower
`stock_id`. One stock can match several jumps. Jumps without a match are counted.

A match follows the same entry, window, outcome and exclusion rules, starting on day t. A match that
these rules leave out is counted and **not** replaced. For each jump we first average its matches, so
every jump counts once. We compare only jumps that have a usable match, and also show the rate of all
jumps.

**Reason.** "20% crashed" means little alone. Similar stocks that did not jump show what is normal. A
stock that jumps **after** day t stays in, because on day t nobody could know that.

**Example.** A jump has matches of which 1 in 4 crashed. It adds 0.25 to the comparison side, and 0 or 1
to the jump side.

**Weakness.** Two values cannot make stocks truly alike. A difference is not proof that the jump caused
it. A match may also start its own jump inside its window, which makes the difference look smaller.

## 24. Heavy activity

**Rule.** Known on day t. At least one of these is true:

- the median daily turnover of days t-29 to t is at least 3 times the median of days t-89 to t-30
- the stock was upper-locked on 5 or more of the days t-29 to t

No-trade days count as 0 turnover. We also report 2 and 5 times. Without enough history, or if the
earlier median is 0, the turnover part is unknown.

**Reason.** A rise with much more trading than usual, or with day after day of only buyers, is
different from a quiet rise. It uses nothing after day t, so it may be a feature.

**Example.** The normal day is Rs 10 lakh and the middle day of the rise is Rs 30 lakh: heavy.

**Weakness.** Good news also brings heavy trading. At low prices, upper-locked days can be accidents of
rounding. So we count the jumps that are heavy only because of locked days under Rs 10.

## 25. Pump-and-dump-like pattern

**Rule.** Pattern = jump + heavy activity + bad ending. A bad ending is a crash or being trapped. Main
results use the same jumps as the main trapped results (rule 14): from 2014-07-01 onward and from Rs 10.
The main share leaves weekly windows out, and a second one puts them back.

**Reason.** It describes the shape people worry about: a sharp, busy rise and then a fall or no way out.

**Example.** A jump with 4 times the usual turnover that falls 45% in 30 days shows the pattern.

**Weakness.** It describes prices, not intentions. **It never means that a stock was manipulated.** The
ending is known only later, so the pattern is an outcome and must never be a feature.

## 26. Results that are always shown

**Rule.** These jumps stay in the main results. Next to them we always show the same results without them:

- jumps that are **seen late**. On its last traded day before the jump day, the stock was already in a jump (rule 7),
  but could not have one, because it was not small 30 days before that day.
- jumps that are heavy **only through cheap locked days**. They are heavy at 3 times (rule 24). Their turnover is
  below 3 times or unknown, and without the locked days under Rs 10 they have fewer than 5 upper-locked days. This
  matters for the pattern (rule 25).

We never show one trapped rate for all prices together. `main`, `cheap` and `earlier` (rule 14) are always separate.
`earlier` is the one group that holds every price, so its trapped results must always say so.

**Reason.** A buyer on the day of a late jump comes long after the rise began, and a locked day under Rs 10 can be an
accident of rounding. Taking them out would be a choice made to look better. Hiding them would be worse.

**Example.** A new stock is up 80% on its 70th day of trading and stays there. It can have its first jump on its
90th day. That jump is late.

**Weakness.** The marks are only as good as the two definitions above. A stock that fell back for one day before the
jump day is not marked late. Two more kinds of jump come long after their rise began and are not marked: a new jump
that had to wait for the 61 days of rule 8, and a jump on the very first day on which the market return is known.
