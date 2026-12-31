# Definitions

Version `1.0.0-rc2`. **Not locked yet:** the owner must review these rules first. Every number lives
in `config/definitions.yaml`. Choices made without the owner are in `docs/open_decisions.md`.

Words used everywhere:

- **Day t** is the day being checked. **Day t-30** is 30 trading days earlier.
- **Adjusted close** is the close made comparable across splits, bonuses, dividends and adjusted
  demergers.
- **Traded** means the stock has a real row in the source data on that day.

## Summary table

| rule | number | tests, in `tests/` |
|---|---|---|
| Trading calendar | none | `test_clean_rules.py`: `calendar_is_every_date` |
| No-trade day | none | `test_clean_rules.py`: `no_trade_days_are_added_only`, `added_days_cannot_look` |
| Security type | ISIN `INE` and `01` | `test_clean_rules.py`: `only_ordinary_shares` |
| Stock identity | 30 calendar days | `test_clean_rules.py`: `new_symbol_under`, `new_isin_under`, `reused_symbol`, `already_traded_elsewhere`, `different_kind`, `company_code_is_seven`, `chain_of_split`, `changing_together`, `later_stray_row`, `deleting_the_future_never_changes_an_identity` |
| Small stock | 60, 45 of 60, Rs 5, top 500 | `test_jump_rules.py`: `history_needs_60`, `needs_45`, `raw_close_must`, `no_trade_day_uses`, `top_list_member`, `fund_is_never` |
| Market return | list of day t-1 | `test_jump_rules.py`: four `market_return` tests |
| Jump | 30 days, 0.50 | `test_jump_rules.py`: `clear_jump`, `no_jump_on_a_day`, `excess_is_stock`, `eligibility_is_checked`, `deleting_the_future` |
| Next jump | 61 days and a fall below 0.50 | `test_jump_rules.py`: `one_long_rise`, `new_jump_after_61`, `needs_the_excess_to_fall`, `fall_on_a_no_trade`, `wait_counts` |
| Price limit | 2, 5, 10, 20%; Rs 0.05 or 0.1% | `test_jump_rules.py`: `each_limit`, `tolerance_is`; `test_clean_rules.py`: `limit_is_unknown` |
| Locked day | under Rs 10 is low confidence | `test_jump_rules.py`: `upper_and_lower`, `not_locked_when`, `unknown_limit`, `under_10_rupees`, `no_trade_day_is_never` |
| Entry | 5 days | `test_outcome_rules.py`: six `entry` tests |
| Outcome window | 60 days | `test_outcome_rules.py`: `window_is_exactly_60` |
| Crash | fall of 0.40 | `test_outcome_rules.py`: `crash_at_exactly`, `crash_outside`, `bonus_is_not_a_crash` |
| Trapped | 3 days in a row | `test_outcome_rules.py`: `two_locked_days`, `locked_and_no_trade`, `only_no_trade_days`, `run_must_be_inside`, `depends_on_silence`, `trapped_days_start`, `low_confidence_locked` |
| Exit gap | fall of 0.10 | `test_outcome_rules.py`: all tests with `exit` in the name |
| Stopped trading | 60 silent days | `test_outcome_rules.py`: three `stopped` tests, `stops_trading_is_kept`, `stop_counts_only`, `vanishes_after_its_jump` |
| Weekly trading | 1 day a week, 3 weeks | `test_outcome_rules.py`: all tests with `weekly` in the name, `short_holiday_week`, `total_silence` |
| Price break | 1.5 times | `test_clean_rules.py`: `price_break_starts`, `adjusted_bonus`, `small_dividend` |
| Corporate actions | none | `test_outcome_rules.py`: `what_excludes`, `windows_for_exclusions`, `exclusions_cover`, `result_versions`, `two_reasons`, `unknown_event_name` |
| Incomplete | 60-day window, 5 entry days | `test_outcome_rules.py`: `no_entry_yet`, `incomplete_and_not_enterable` |
| Overlapping windows | none | `test_outcome_rules.py`: `overlapping_windows` |
| Time periods | drop the last 95 days | `test_jump_rules.py`: `periods_drop`; `test_outcome_rules.py`: `end_of_a_period` |
| First possible jump | the 90th trading day | `test_jump_rules.py`: `first_possible_jump` |
| Sensitivity | 7 runs | `test_outcome_rules.py`: `seven_runs`, `crash_falls_mean` |

---

## 1. Trading calendar

**Rule.** Every date on which anything traded in the dataset. The dates are numbered 0, 1, 2 and so
on. "60 days" always means 60 steps in this list.

**Reason.** Weekends and holidays should not count as waiting time.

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
code (the first 7 characters) and kind, and has never traded before. Everything else that looks like
a link is listed as doubtful and is not linked. The `stock_id` is the first ISIN. A link uses only
what was known on the first day of the new ISIN, so later rows can never change it. Rows without an
ISIN are not guessed: they stop the build.

**Reason.** A split usually creates a new ISIN. Without a link, the old one would look as if it had
stopped trading.

**Example.** Symbol AAA changes from `INE111A01011` to `INE111A01029` one day later: one stock. If
AAA moves to `INE222B01011`, that is another company: two stocks.

**Weakness.** A company that returns after more than 30 days with a new ISIN becomes a new stock, and
the old one looks as if it stopped.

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

**Rule.** The median one-day adjusted return on day t of all stocks that were small on day t-1 and
traded on both days. It is unknown if there is no such stock.

**Reason.** It shows what a typical small stock did, so a rise of the whole market is not called a
jump. Using yesterday's list matters: today's list would drop stocks that fell below Rs 5 today and
make the market look better than it was.

**Example.** Three stocks return 1%, 2% and 90%. The median is 2%.

**Weakness.** Linking daily medians is not the same as the median 30-day return. Many quiet stocks can
pull the median towards zero.

## 7. Jump

**Rule.** The first day t on which all of these are true:

- the stock traded on day t
- it was small on day t-30
- its adjusted return from day t-30 to day t, minus the market return linked over the same 30 days,
  is 0.50 or more
- it may have a new jump (rule 8)

**Reason.** 0.50 above the market in about six weeks is a rise people notice. Being small is checked
on day t-30, because the jump itself can push a stock into the top 500. Nothing after day t is used.

**Example.** A stock goes from 100 to 170 while the market gains 10%. The excess is 0.70 - 0.10 =
0.60, so this is a jump.

**Weakness.** The jump is seen only when the 30-day excess reaches 0.50, which can be well after the
rise began. A stock already high when it becomes eligible is seen late.

## 8. Next jump of the same stock

**Rule.** At least 61 trading days after the last jump, and only if the excess was below 0.50 on at
least one traded day in between. Jumps that could not be entered, or that are later excluded, still
start the wait.

**Reason.** One long rise must not be counted many times. Exclusions depend on later events, so they
must not change which days are jumps.

**Example.** Jump on day 0, and the excess falls to 0.40 on day 31. Day 60 cannot be a jump; day 61
can. If the excess never fell below 0.50, there is no second jump.

**Weakness.** With late entries or the 90-day window, two windows can still overlap. They are flagged.

## 9. Price limits

**Rule.** The allowed limits are 2%, 5%, 10% and 20%. The raw close matches a limit if it is within
Rs 0.05 of the limit price, or within 0.1% of `prev_close` if that is larger. If two limits match,
the nearest one is used. On the ex-date of a split, bonus, demerger or rights issue the limit is
unknown. If the stock did not trade on the ex-date, this moves to its next traded day.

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

**Reason.** Several days without a chance to sell is the risk the study asks about. The one
lower-locked day shows that sellers were waiting.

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
the data. With at least 60 silent days it is "stopped". With fewer it is "stop unconfirmed". Stopped
stocks stay in the denominator. We also report the crash rate as if every stopped stock had crashed.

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
adjustment is applied. A jump is left out of the main rates if there is one from the first day of its
return to the end of its outcome window. We count these jumps and also show results with them.

**Reason.** Normal limits stop most stocks from moving more than 20% in a day. A bigger step usually
means an adjustment is missing.

**Example.** Last close 9.85, next open 965.50, no action: a break. A 1:1 bonus with the right factor is
not a break.

**Weakness.** It misses smaller errors, and it can catch a real move after a long halt.

## 19. Corporate actions

**Rule.** A jump is left out of the main rates if there is an unadjusted or unclear demerger, a rights
issue or a merger from the first day of its return to the end of its outcome window. Adjusted
demergers and buybacks stay in and are flagged. We also show results with these jumps put back, with
price-break jumps put back, with both put back, and without any demerger. A jump with both problems
is counted once as left out, and in the separate count of each problem.

**Reason.** These events move the price without a real gain or loss for holders.

**Example.** The jump is on day 100. A rights issue on day 71 excludes it; one on day 70 does not,
because the return compares day 100 with the close of day 70.

**Weakness.** The value used for an adjusted demerger is an estimate, and mergers may not be marked in
the data at all.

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
0.50, window 30 or 90. The crash falls mean 0.70, 0.60 and 0.50 times the entry price.

**Reason.** It shows whether the answer depends on numbers we picked.

**Example.** The run "crash 0.3" keeps the jump at 0.50 and the window at 60.

**Weakness.** It does not test two changes at once.
