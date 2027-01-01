# The clean dataset: schema and data dictionary

Made by `uv run exitrisk panel` from the files in `data/raw`. It is saved in `data/processed` and is
never committed. Building it twice gives identical files.

| file | one row is | key |
|---|---|---|
| `panel/panel_YYYY.parquet` (one per year, 2012 to 2026) | one stock on one trading day | `stock_id`, `date` |
| `calendar.parquet` | one trading day: a date on which at least one company traded | `date` |
| `stocks.parquet` | one stock | `stock_id` |
| `actions.parquet` | one corporate action from the source | none; the source can repeat a notice |
| `events.parquet` | one event that can keep a jump out of the main rates | `stock_id`, `date`, `kind`, `ex_date` |

**Two kinds of panel row.** `traded = true` is a real row from the source, unchanged. `traded = false`
is a row we added, because the market was open and this stock has no row. An added row is not proof
that the stock could not trade: the source may have left the row out.

## Panel

"Empty" means null. It never means 0.

| column | type | meaning | on an added row |
|---|---|---|---|
| `stock_id` | text | our own name for the stock: its first ISIN. It stays the same after a rename or a new ISIN | filled |
| `date` | date | trading day | filled |
| `day` | whole number | number of the trading day; 2012-01-02 is 0. Use it to count days | filled |
| `traded` | true/false | true for a real trade row | false |
| `symbol`, `isin` | text | as they were on that day | carried from the last trade |
| `series` | text | EQ, BE or BZ | empty |
| `security_type` | text | company, fund, rights_entitlement, dvr or other | filled |
| `is_company` | true/false | the study uses only rows where this is true | filled |
| `open`, `high`, `low`, `close`, `last` | number | raw prices in rupees | empty |
| `prev_close` | number | previous close given by the exchange, not adjusted | empty |
| `volume` | whole number | shares traded | 0 |
| `turnover`, `trades` | number | rupees traded and number of trades | empty |
| `adj_factor_cumulative` | number | makes old prices comparable with new ones | empty |
| `adj_close` | number | `close` times the factor. Includes dividends | last real value, carried |
| `last_raw_close` | number | the last real raw close, up to and including this day | last real value, carried |
| `in_top_list` | true/false | in the top-500 list valid that day. Empty if no list is valid | filled |
| `top_list_rank` | whole number | place in that list; empty if not in it | filled |
| `delivery_qty`, `delivery_pct` | number | shares really handed over. Empty for every BE and BZ row | empty |
| `last_traded_date` | date | the trade before this one | empty |
| `open_step` | number | adjusted open divided by the last adjusted close | empty |
| `price_break` | true/false | `open_step` is at least 1.5, or at most 1/1.5. The complete list of breaks is in `events.parquet` | false |
| `limit_known` | true/false | false when a split, bonus, demerger, rights issue or a dividend of 2% or more takes effect that day | filled |

## Calendar

| column | meaning |
|---|---|
| `day`, `date` | number and date of the trading day |
| `instruments`, `companies` | how many securities and company shares traded |
| `turnover` | total rupees traded |
| `company_session` | always true. Sessions without a company trade are left out: only 2012-11-11, with 14 fund rows |
| `weekend` | Saturday or Sunday |
| `turnover_share` | turnover divided by the middle value of the 21 sessions around it |
| `short_session` | `turnover_share` is under 0.35 |

## Stocks

| column | meaning |
|---|---|
| `stock_id`, `symbol`, `name`, `isin` | our name, and the latest symbol, name and ISIN |
| `all_symbols`, `all_isins` | every symbol and ISIN it used |
| `first_traded_date`, `last_traded_date` | first and last real trade in this dataset |
| `traded_days`, `no_trade_days` | real rows and added rows |
| `silent_days_at_end` | trading days after its last trade. **Not** a sign of failure by itself |
| `security_type` | as in the panel |
| `later_stock_id` | the next stock with the same company code, if one starts after this one ends |
| `stop_label` | `trading`, `came_back_later`, `stopped` (60 or more silent days) or `stop_unconfirmed` |
| `mass_stop` | true if it is stopped and 10 or more companies share its last trade date |

## Actions

The source columns are kept. These were added:

| column | meaning |
|---|---|
| `stock_id` | the stock it belongs to; empty if not found |
| `matched_by` | `isin`, `symbol`, `isin_outside_history` (the stock did not trade in this data around the ex-date) or `unmatched` |
| `source` | `actions`, or `demerger_factors` if only that file has it |
| `demerger_factor`, `demerger_status` | the publisher's own decision |
| `effective_date` | the first real trade on or after the ex-date |
| `last_raw_close` | the raw close before it |
| `factor_change` | how much the adjustment factor really changed that day |
| `expected_change`, `expected_together` | the change this action should cause, and all actions of that day together |
| `status` | `adjusted`, `not_adjusted` or `unclear` |
| `step_left` | the adjusted open divided by the last adjusted close on the effective date |
| `leftover_break` | true if the action is `adjusted` but `step_left` is above 1.25 or below 1/1.25 |

`status` is `adjusted` when the real change is within 1% of the expected one. Rights issues, buybacks,
mergers and meetings are always `not_adjusted`, because the publisher never adjusts them.

## Events

| column | meaning |
|---|---|
| `stock_id`, `date`, `day` | the stock and the day the event reaches its price |
| `kind` | `adjusted_demerger`, `unadjusted_demerger`, `unclear_demerger`, `rights`, `merger`, `buyback` or `price_break` |
| `ex_date` | the official date; empty for a price break |

A `price_break` event is one of four things: a step of 1.5 times or more, a `leftover_break`, the first day after a
join under a new symbol and ISIN, or a day in `config/doubtful_days_v1.csv`.

Both `events.parquet` and `doubtful_days.parquet` hold a checksum of the rules that made them. `exitrisk jumps`
refuses to run if it does not fit the rules of today.

If a stock never traded again, the event sits on the first trading day from its ex-date.

## `doubtful_days.parquet`: one row per day of the error list

`stock_id`, `date` and `day` say which day it is, and `type` what is probably wrong. `already_a_break` is true if the
day was a price break without the list too.

## Jump files

Made by `uv run exitrisk jumps` in `data/processed/jumps`. Train and tune only, unless noted. Each file holds the
code commit and the rules version in its metadata. The files of rules `1.0.0` and `1.1.0-rc1`
are kept beside them, in `data/processed/jumps_rules_<version>`, on the owner's computer.

| file | one row is |
|---|---|
| `jumps.parquet` | one jump |
| `dropped_jumps.parquet` | one jump in the last 95 trading days of a period. Same columns. It still starts the wait |
| `matches.parquet` | one comparison stock of one jump |
| `market_return.parquet` | one trading day up to the end of 2021 |
| `test_counts.parquet` | one test year, with `year`, `jumps` and `stocks` only |
| `test_jumps.sealed` | the test jumps. **Never open it before the final test.** It is a guard and a log, not encryption |

**Jumps**

| column | meaning |
|---|---|
| `stock_id`, `symbol`, `series` | the stock, as it was on the jump day |
| `period` | `train` or `tune` |
| `start_date`, `date`, `day` | day t-30, the jump day t, and the number of day t |
| `stock_return`, `market_period_return`, `excess_return` | the 30-day returns up to day t, as fractions |
| `last_raw_close` | the raw close on day t |
| `turnover_multiple` | median turnover of the 30 days of the rise, divided by that of the 60 days before |
| `upper_locked_days` | upper-locked days in the 30 days |
| `heavy_2x`, `heavy_3x`, `heavy_5x` | heavy activity at 2, 3 and 5 times. 3 is the main one |
| `heavy_by_locked_days` | true if 5 or more upper-locked days alone make it heavy |
| `sure_locked_days` | upper-locked days in the 30 days, without the low-confidence ones |
| `heavy_only_cheap_locks` | true if the jump is heavy only because of low-confidence locked days. Results are shown with and without |
| `late` | true if the stock was already in a jump on its last traded day before, but could not have one. Results are shown with and without |
| `result_group` | where its trapped results belong: `main`, `cheap` (under Rs 10) or `earlier` (before 2014-07-01) |
| `has_price_break`, `has_adjusted_demerger`, `has_unadjusted_demerger`, `has_unclear_demerger`, `has_rights`, `has_merger` | this event is inside the 30 days |
| `has_problem` | any of the six. Such a jump stays out of the main rates |
| `flag_buyback`, `is_flagged` | these only mark a jump. It stays in the rates |

**Matches:** `stock_id`, `date` and `day` name the jump, `match_id` the comparison stock, `rank` its place from 1 to
5. `turnover_distance` and `close_distance` are the logarithms of the two ratios, and `distance` is their sum.

**Market return:** `market_period_return` is the middle 30-day return that ends on `date`. `market_stocks` is the
number of stocks behind it. The return is empty with fewer than 30 stocks.

## Outcome files

Made by `uv run exitrisk outcomes` in `data/processed/outcomes/`, for train and tune only, from a copy of the data that
ends on 2021-12-31 (`data/processed/open_until_2021/`).

**Every column that starts with `future_` knows the future. None may ever become a feature.**

| file | one row per |
|---|---|
| `jump_outcomes.parquet` | jump. It has all columns of the jump file, and the ones below |
| `match_outcomes.parquet` | match of a jump. `jump_stock_id` and `day` name the jump, `stock_id` the match. And the columns below |
| `results.json`, `added_later.json` | the numbers of the report |

| column | meaning |
|---|---|
| `future_status` | `complete`, or why there is no full window: it could not be bought, or the data ends too early |
| `future_entry_day`, `future_entry_date`, `future_entry_price` | the first day on which somebody could buy, and its adjusted close |
| `future_window_end` | the last day of the 60-day window |
| `future_crashed`, `future_crash_day` | a close 40% or more below entry, and its first day |
| `future_trapped` | 3 or more blocked days in a row, at least one of them locked at the lower limit |
| `future_trapped_from_silent_tail`, `future_trapped_from_low_confidence` | trapped only because of silence after the last trade, or because of locked days under Rs 10 |
| `future_no_trade_only_run` | 3 or more days without a trade and no locked day. Not trapped |
| `future_stop_status`, `future_mass_stop`, `future_silent_days_at_end` | did it stop trading, as seen on 2021-12-31 |
| `future_exit_status`, `future_decision_day`, `future_exit_day`, `future_exit_gap`, `future_days_remaining` | the sale after a fall of 10%, and the days that were left at the decision |
| `future_weekly`, `future_weekly_or_silent` | traded about once a week. The second counts silent windows too |
| `future_other_action`, `future_demerger`, `future_price_break`, `future_buyback` | events that leave a jump out, or only mark it |
| `future_return_at_end`, `future_highest_rise` | return on the last day of the window, and the highest close, both against entry |

## Feature files

Made by `uv run exitrisk features` in `data/processed/features/`, for train and tune only. The exact formulas are in
`docs/feature_plan_phase5.md`.

| file | what is inside |
|---|---|
| `features.parquet` | one row per jump: `stock_id`, `date`, `day`, `period` and the 20 features. **No outcome** |
| `labels_for_training.parquet` | `stock_id`, `day` and three labels. **It knows the future** |
| `checksums.json` | says which two files passed the checks. Without it they cannot be loaded |

The first four columns only say which jump a row is. They may never be an input. Load the files only with
`exitrisk.models.inputs`, which refuses labels, dates, unknown names, changed files and sealed periods.

| column | meaning | empty if |
|---|---|---|
| `own_return`, `market_return` | 30-day return of the stock, and of the middle small stock | never |
| `largest_day_share` | share of the rise that came on its best day, in logarithms | a price break lies in the rise |
| `days_since_high`, `fall_from_high` | days since the highest close of the rise, and how far below it the price is | as above |
| `swing_before`, `swing_during` | standard deviation of the daily moves. **How uneven they are, not how large** | too few moves |
| `turnover_multiple` | middle turnover in the rise, divided by that of the 60 days before | the lower number is 0 |
| `turnover_vs_market` | normal turnover, divided by that of the middle small stock of the day | never expected |
| `no_trade_days` | days without a trade in the last 90 days | never |
| `upper_locked_days`, `lower_locked_days` | locked days in the rise, from Rs 10 | never |
| `cheap_locked_days` | locked days in the rise under Rs 10. Doubtful | never |
| `raw_price` | the price really paid, in rupees | never |
| `listed_days` | trading days since the first trade, at most 250 | never |
| `price_vs_past_high` | price against its highest close from day t-249 to t-30 | a price break in the rise, or under 60 days |
| `earlier_jumps` | its own jumps in the 250 days before | never |
| `market_jump_share` | jumps of other stocks in 30 days, per small stock | before trading day 118, so in early 2012 |
| `old_rise`, `trade_to_trade` | 0 or 1: the rise began long before, and series BE or BZ | never |

| label | meaning |
|---|---|
| `future_in_main_rates` | the jump counts in the main crash rate of Phase 4 |
| `future_crashed` | crashed. Empty if the jump is not in the main rates |
| `future_trapped` | trapped. Empty outside the main group, and for windows with weekly trading |

## Columns that know the future

Never use these as an input to a rule or a model:

- **Every column that starts with `future_`** in the outcome files.
- Everything in `stocks.parquet`. The last trade date, the stop labels and the latest name are only known
  later.
- `turnover_share` and `short_session` in the calendar. They look at days after the session.
- `status` and `factor_change` in actions, before the action's effective date.
- **The added rows themselves.** An added row exists only if the stock traded again later. On the day
  itself, nobody could know that. So "days without a trade so far" may be counted, but the fact that
  a row exists must not be used as a sign that the stock survived.
- The level of `adj_close` and `adj_factor_cumulative`. Later splits change old values. Only ratios
  between two days are safe, and the Rs 5 rule must use raw prices. Even a ratio is **not** safe across a
  `price_break` event: the publisher's factor starts again where a stock was joined under a new symbol and
  ISIN.

## Read it

```powershell
uv run python -c "import polars as pl; print(pl.scan_parquet('data/processed/panel/*.parquet').filter(pl.col('is_company') & pl.col('traded')).select(pl.len()).collect())"
```
