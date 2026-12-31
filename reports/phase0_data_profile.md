# Phase 0 data profile

Source: `tejhq/indian-markets` at commit `627518cf9afbce750ebb25e9c4ef8e222f369585`. Years profiled: 2024. Made by `uv run exitrisk profile`; do not edit by hand. It checks data quality only and holds no study results.

## Dates of the whole dataset

Read from the date columns of the first and last yearly files at the pinned version.

| file type | first | last |
|---|---|---|
| prices_adjusted | 2010-01-04 | 2026-10-30 |
| delivery | 2010-01-04 | 2026-10-30 |
| actions | 2010-01-04 | 2026-10-30 |
| universe (list dates) | 2010-05-03 | 2026-10-01 |
| universe (last list valid to) | 2010-05-03 | 2026-11-01 |
| symbol_history | 2010-01-04 | 2026-12-30 |
| demerger_factors | 2010-03-04 | 2026-10-08 |

Latest jump day that still has a full outcome window:

| outcome window | entry_on_last_allowed_day | entry_on_next_day |
|---|---|---|
| 60 trading days | 2026-07-28 | 2026-08-03 |
| 90 trading days | 2026-06-15 | 2026-06-19 |

## Files

### Adjusted prices

| fact | value |
|---|---|
| rows | 547,291 |
| columns | 16 |
| first date | 2024-01-01 |
| last date | 2024-12-31 |
| different dates | 249 |
| different symbols | 2,437 |
| different ISINs | 2,475 |
| duplicate (date, symbol, series) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| date | Date | 0 | 0 |
| symbol | String | 0 | 0 |
| series | String | 0 | 0 |
| isin | String | 0 | 0 |
| name | String | 0 | 4,284 |
| open | Float64 | 0 | 0 |
| high | Float64 | 0 | 0 |
| low | Float64 | 0 | 0 |
| close | Float64 | 0 | 0 |
| last | Float64 | 0 | 0 |
| prev_close | Float64 | 0 | 0 |
| volume | Int64 | 0 | 0 |
| turnover | Float64 | 0 | 0 |
| trades | Int64 | 0 | 0 |
| adj_factor_cumulative | Float64 | 0 | 0 |
| adj_close | Float64 | 0 | 0 |

### Raw prices

| fact | value |
|---|---|
| rows | 547,291 |
| columns | 16 |
| first date | 2024-01-01 |
| last date | 2024-12-31 |
| different dates | 249 |
| different symbols | 2,437 |
| different ISINs | 2,475 |
| duplicate (date, symbol, series) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| date | Date | 0 | 0 |
| symbol | String | 0 | 0 |
| series | String | 0 | 0 |
| isin | String | 0 | 0 |
| name | String | 0 | 4,284 |
| open | Float64 | 0 | 0 |
| high | Float64 | 0 | 0 |
| low | Float64 | 0 | 0 |
| close | Float64 | 0 | 0 |
| last | Float64 | 0 | 0 |
| prev_close | Float64 | 0 | 0 |
| volume | Int64 | 0 | 0 |
| turnover | Float64 | 0 | 0 |
| trades | Int64 | 0 | 0 |
| year | Int32 | 0 | 0 |
| month | Int8 | 0 | 0 |

### Delivery

| fact | value |
|---|---|
| rows | 467,396 |
| columns | 8 |
| first date | 2024-01-01 |
| last date | 2024-12-31 |
| different dates | 249 |
| different symbols | 2,304 |
| different ISINs | none |
| duplicate (date, symbol, series) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| date | Date | 0 | 0 |
| symbol | String | 0 | 0 |
| series | String | 0 | 0 |
| volume | Int64 | 0 | 0 |
| delivery_qty | Int64 | 0 | 0 |
| delivery_pct | Float64 | 0 | 0 |
| year | Int32 | 0 | 0 |
| month | Int8 | 0 | 0 |

### Corporate actions

| fact | value |
|---|---|
| rows | 2,641 |
| columns | 13 |
| first date | 2024-01-02 |
| last date | 2024-12-30 |
| different dates | 219 |
| different symbols | 1,767 |
| different ISINs | 1,767 |
| duplicate (exchange, symbol, isin, company, ex_date, record_date, type, ratio_num, ratio_den, cash_amount, face_value_from, face_value_to, raw_subject) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| exchange | String | 0 | 0 |
| symbol | String | 0 | 0 |
| isin | String | 0 | 0 |
| company | String | 0 | 0 |
| ex_date | Date | 0 | 0 |
| record_date | Date | 1,362 | 0 |
| type | String | 0 | 0 |
| ratio_num | Int64 | 2,521 | 0 |
| ratio_den | Int64 | 2,521 | 0 |
| cash_amount | Float64 | 1,090 | 0 |
| face_value_from | Float64 | 2,562 | 0 |
| face_value_to | Float64 | 2,562 | 0 |
| raw_subject | String | 0 | 0 |

### Liquidity universe

| fact | value |
|---|---|
| rows | 97,500 |
| columns | 8 |
| first date | 2010-05-03 |
| last date | 2026-10-01 |
| different dates | 195 |
| different symbols | 1,912 |
| different ISINs | 1,902 |
| duplicate (rebalance_date, symbol) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| exchange | String | 0 | 0 |
| rebalance_date | Date | 0 | 0 |
| valid_to | Date | 0 | 0 |
| rank | Int64 | 0 | 0 |
| symbol | String | 0 | 0 |
| isin | String | 0 | 7,000 |
| name | String | 0 | 80,500 |
| avg_turnover_63d | Float64 | 0 | 0 |

### Symbol history

| fact | value |
|---|---|
| rows | 5,041 |
| columns | 6 |
| first date | 2010-01-04 |
| last date | 2026-12-30 |
| different dates | 2,012 |
| different symbols | 4,432 |
| different ISINs | 4,510 |
| duplicate (isin, symbol, valid_from) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| exchange | String | 0 | 0 |
| isin | String | 0 | 0 |
| symbol | String | 0 | 0 |
| valid_from | Date | 0 | 0 |
| valid_to | Date | 0 | 0 |
| trading_days | Int64 | 0 | 0 |

### Demerger factors

| fact | value |
|---|---|
| rows | 193 |
| columns | 17 |
| first date | 2010-03-04 |
| last date | 2026-10-08 |
| different dates | 185 |
| different symbols | 161 |
| different ISINs | 164 |
| duplicate (symbol, ex_date) rows | 0 |

| column | type | missing | empty text |
|---|---|---|---|
| exchange | String | 0 | 0 |
| isin | String | 0 | 0 |
| symbol | String | 0 | 0 |
| ex_date | Date | 0 | 0 |
| prev_date | Date | 0 | 0 |
| prev_close | Float64 | 0 | 0 |
| session_date | Date | 2 | 0 |
| session_open | Float64 | 2 | 0 |
| session_close | Float64 | 2 | 0 |
| gap_sigma | Float64 | 1 | 0 |
| other_factor | Float64 | 187 | 0 |
| value | Float64 | 27 | 0 |
| factor | Float64 | 0 | 0 |
| method | String | 0 | 0 |
| status | String | 0 | 0 |
| reason | String | 0 | 142 |
| chain_isin | String | 0 | 0 |

### Price checks

| impossible price | rows |
|---|---|
| high below low | 0 |
| close outside low-high | 0 |
| open outside low-high | 0 |
| zero, negative or missing price | 0 |

Zero-volume rows: 0.

Trading days: 249. Weekend sessions among them: 2024-01-20, 2024-03-02, 2024-05-18.

Rows per series code:

| series | rows |
|---|---|
| EQ | 467,396 |
| BE | 74,144 |
| BZ | 5,751 |

SME series: SM has 0 rows and ST has 0 rows.

Kinds of instrument, read from the ISIN:

| kind | rows | symbols | example |
|---|---|---|---|
| company share | 494,868 | 2,129 | 20MICRONS |
| fund or ETF | 51,434 | 251 | ABGSEC |
| DVR or partly paid share | 661 | 3 | FELDVR |
| rights entitlement | 328 | 54 | ADRO-RE |

Symbols with a row on every trading day: 1,965. Symbols with missing days between their first and last row: 138 (6,714 missing days). Symbols whose last row is before 2024-12-31: 161. Counted by symbol, so a renamed stock appears twice.

Most missing days:

| symbol | first | last | rows | possible | missing |
|---|---|---|---|---|---|
| RAJVIR | 2024-01-15 | 2024-12-02 | 22 | 219 | 197 |
| QUINTEGRA | 2024-01-01 | 2024-12-30 | 52 | 248 | 196 |
| BGLOBAL | 2024-01-01 | 2024-12-30 | 53 | 248 | 195 |
| CMICABLES | 2024-01-01 | 2024-12-30 | 53 | 248 | 195 |
| GANGOTRI | 2024-01-01 | 2024-12-30 | 53 | 248 | 195 |
| GFSTEELS | 2024-01-01 | 2024-12-30 | 53 | 248 | 195 |
| SKIL | 2024-01-01 | 2024-12-30 | 53 | 248 | 195 |
| UNIVAFOODS | 2024-01-01 | 2024-12-30 | 63 | 248 | 185 |

Symbols that traded about once a week for 8 or more weeks: 60. This looks like a weekly trading restriction, but the data does not give a reason:

| symbol | rows | weekly gaps | series |
|---|---|---|---|
| BGLOBAL | 53 | 52 | BZ |
| CMICABLES | 53 | 52 | BZ |
| GANGOTRI | 53 | 52 | BZ |
| SKIL | 53 | 52 | BE, BZ |
| GFSTEELS | 53 | 50 | BE |
| QUINTEGRA | 52 | 50 | BE |
| UNIVAFOODS | 63 | 47 | BE |
| ORTEL | 91 | 41 | BZ |

## Questions

### 6a. Is the top-500 list monthly, with 500 stocks each month?

There are 195 monthly lists, from 2010-05-03 to 2026-10-01. 195 of them hold exactly 500 different symbols. Gaps between lists: 1. Lists with missing ISINs: 14 (2010-05-03 to 2011-06-01).

First and last lists:

| rebalance_date | valid_to | stocks | different symbols | without ISIN | next_list | uncovered_days |
|---|---|---|---|---|---|---|
| 2010-05-03 | 2010-05-31 | 500 | 500 | 500 | 2010-06-01 | 0 |
| 2010-06-01 | 2010-06-30 | 500 | 500 | 500 | 2010-07-01 | 0 |
| 2026-09-01 | 2026-09-30 | 500 | 500 | 0 | 2026-10-01 | 0 |
| 2026-10-01 | 2026-11-01 | 500 | 500 | 0 |  |  |

Gaps, where some days have no valid list:

| rebalance_date | valid_to | stocks | different symbols | without ISIN | next_list | uncovered_days |
|---|---|---|---|---|---|---|
| 2011-06-01 | 2011-06-30 | 500 | 500 | 500 | 2011-10-03 | 94 |

### 6b. Are prices raw, and is only adj_close adjusted?

Every row of the raw file was compared with the adjusted file. Total differences: 0. Columns only in the raw file: year, month.

| column | rows that differ |
|---|---|
| rows in only one file | 0 |
| isin | 0 |
| name | 0 |
| open | 0 |
| high | 0 |
| low | 0 |
| close | 0 |
| last | 0 |
| prev_close | 0 |
| volume | 0 |
| turnover | 0 |
| trades | 0 |

Rows on split and bonus ex-dates. `close` drops to the new price while `adj_close` uses the factor, so `close` is raw:

| symbol | date | actions | last_close | open | high | low | close | last_factor | adj_factor_cumulative | adj_close |
|---|---|---|---|---|---|---|---|---|---|---|
| AARTECH | 2024-08-09 | bonus + split | 212.64 | 71 | 74.42 | 71 | 74.37 | 0.330633 | 0.991898 | 73.767473 |
| ADVANIHOTR | 2024-03-20 | bonus | 162.05 | 87 | 87 | 74.6 | 75.9 | 0.463862 | 0.927723 | 70.414178 |
| AKSHAR | 2024-02-15 | bonus | 4.3 | 3.75 | 3.75 | 3.7 | 3.75 | 0.833333 | 1 | 3.75 |
| ALLCARGO | 2024-01-02 | bonus | 329.05 | 86 | 98 | 85.65 | 90.1 | 0.075629 | 0.302518 | 27.256834 |
| ALMONDZ | 2024-07-23 | split | 172.65 | 28.91 | 28.91 | 27.34 | 27.89 | 0.166667 | 1 | 27.89 |
| ALPL30IETF | 2024-05-10 | split | 267.09 | 32 | 32.45 | 26.74 | 27.09 | 0.1 | 1 | 27.09 |
| ANDHRAPAP | 2024-09-11 | split | 586.45 | 118.4 | 118.4 | 109.6 | 110.4 | 0.19581 | 0.979052 | 108.087332 |
| ANUP | 2024-04-23 | bonus | 3,596.4 | 1,870 | 2,008.45 | 1,815 | 1,827.25 | 0.488096 | 0.976191 | 1,783.745122 |

### 6c. What does prev_close show on ex-dates?

| actions | shows old price | shows another price |
|---|---|---|
| bonus | 54 | 0 |
| bonus + dividend | 2 | 0 |
| bonus + split | 7 | 0 |
| demerger | 9 | 0 |
| demerger + dividend | 0 | 1 |
| dividend | 1,482 | 1 |
| rights | 52 | 0 |
| split | 71 | 0 |

Examples on split and bonus ex-dates:

| symbol | date | actions | last_close | prev_close | open | close |
|---|---|---|---|---|---|---|
| AARTECH | 2024-08-09 | bonus + split | 212.64 | 212.64 | 71 | 74.37 |
| ADVANIHOTR | 2024-03-20 | bonus | 162.05 | 162.05 | 87 | 75.9 |
| AKSHAR | 2024-02-15 | bonus | 4.3 | 4.3 | 3.75 | 3.75 |
| ALLCARGO | 2024-01-02 | bonus | 329.05 | 329.05 | 86 | 90.1 |
| ALMONDZ | 2024-07-23 | split | 172.65 | 172.65 | 28.91 | 27.89 |
| ALPL30IETF | 2024-05-10 | split | 267.09 | 267.09 | 32 | 27.09 |
| ANDHRAPAP | 2024-09-11 | split | 586.45 | 586.45 | 118.4 | 110.4 |
| ANUP | 2024-04-23 | bonus | 3,596.4 | 3,596.4 | 1,870 | 1,827.25 |

Ex-dates where `prev_close` is not the last close:

| symbol | date | actions | last_close | prev_close | open | close |
|---|---|---|---|---|---|---|
| AJMERA | 2024-08-02 | demerger + dividend | 741.35 | 737.35 | 684 | 718.2 |
| SHAKTIPUMP | 2024-09-23 | dividend | 4,073.1 | 4,069.1 | 4,100.05 | 3,977.25 |

On all days, not only ex-dates, `prev_close` differs from the stock's last close in 15 rows:

| symbol | series | last_date | date | days_since_last | last_close | prev_close | open | close |
|---|---|---|---|---|---|---|---|---|
| AJMERA | BE | 2024-08-01 | 2024-08-02 | 1 | 741.35 | 737.35 | 684 | 718.2 |
| BKMINDST | BZ | 2024-05-27 | 2024-06-03 | 5 | 1.85 | 2.2 | 1.85 | 1.8 |
| KAUSHALYA | BE | 2024-01-11 | 2024-02-06 | 17 | 9.85 | 985 | 965.5 | 988.3 |
| MELSTAR | BZ | 2024-05-27 | 2024-06-03 | 5 | 5 | 5.25 | 5 | 5 |
| SECURCRED | BZ | 2024-12-12 | 2024-12-30 | 11 | 3.57 | 3.89 | 3.39 | 3.39 |
| SHAKTIPUMP | EQ | 2024-09-20 | 2024-09-23 | 1 | 4,073.1 | 4,069.1 | 4,100.05 | 3,977.25 |
| SHEKHAWATI | BE | 2024-08-27 | 2024-09-10 | 10 | 8.82 | 2.1 | 86.43 | 86.43 |
| SITINET | BE | 2024-01-12 | 2024-01-23 | 7 | 1.15 | 0.9 | 1.1 | 1.1 |
| UEL | BE | 2024-07-29 | 2024-08-01 | 3 | 318.36 | 318.4 | 334.3 | 334.3 |
| UEL | BE | 2024-09-16 | 2024-09-23 | 5 | 571.45 | 457.15 | 480 | 480 |
| VISESHINFO | BZ | 2024-04-10 | 2024-04-15 | 2 | 0.45 | 0.5 | 0.45 | 0.4 |
| VISESHINFO | BZ | 2024-04-15 | 2024-04-22 | 4 | 0.4 | 0.5 | 0.4 | 0.4 |
| VISESHINFO | BZ | 2024-04-22 | 2024-04-29 | 5 | 0.4 | 0.5 | 0.35 | 0.35 |
| VISESHINFO | BZ | 2024-04-29 | 2024-05-06 | 4 | 0.35 | 0.5 | 0.35 | 0.35 |
| VISESHINFO | BZ | 2024-05-06 | 2024-06-03 | 20 | 0.35 | 0.5 | 0.35 | 0.4 |

### 6d. Is adj_close always close times the factor?

Rows where `adj_close` is not `close * adj_factor_cumulative`: 0 of 547,291. Largest error: 0.000000000. Rows with a factor above 1: 371.

Did the factor change on each ex-date that has a price row? `(none)` means the factor changed with no action found for that day:

| actions | adjusted | not adjusted |
|---|---|---|
| (none) | 4 | 0 |
| agm | 0 | 663 |
| agm + buyback + dividend | 1 | 0 |
| agm + dividend | 128 | 0 |
| bonus | 54 | 0 |
| bonus + dividend | 2 | 0 |
| bonus + split | 7 | 0 |
| buyback | 0 | 31 |
| buyback + dividend | 7 | 0 |
| demerger | 9 | 0 |
| demerger + dividend | 1 | 0 |
| dividend | 1,346 | 1 |
| rights | 0 | 52 |
| split | 71 | 0 |

All 193 demergers in `demerger_factors` (2010-03-04 to 2026-10-08):

| status | reason | method | demergers |
|---|---|---|---|
| adjusted |  | ex_open | 135 |
| adjusted | deep | ex_open | 21 |
| skipped | within_noise | ex_open | 19 |
| adjusted |  | ex_close | 7 |
| skipped | no_drop | ex_open | 6 |
| adjusted | deep | ex_close | 3 |
| skipped | no_ex_session | ex_open | 2 |

Demergers in the profiled years:

| symbol | ex_date | prev_close | session_open | factor | status | reason |
|---|---|---|---|---|---|---|
| MHLXMIRU | 2024-04-19 | 318.5 | 220 | 0.690738 | adjusted |  |
| SEMAC | 2024-05-03 | 3,423.35 | 2,330 | 0.68062 | adjusted |  |
| UEL | 2024-05-22 | 43.8 | 153.3 | 1 | skipped | no_drop |
| SANOFI | 2024-06-13 | 10,072.65 | 6,300 | 0.625456 | adjusted |  |
| OCCL | 2024-07-01 | 809.8 | 199 | 0.24574 | adjusted | deep |
| RAYMOND | 2024-07-11 | 3,156.1 | 1,906 | 0.60391 | adjusted |  |
| AJMERA | 2024-08-02 | 741.35 | 684 | 0.927646 | adjusted |  |
| CCAVENUE | 2024-09-11 | 30.43 | 29 | 0.953007 | adjusted |  |
| ROSSELLIND | 2024-09-20 | 621.65 | 179.8 | 0.28923 | adjusted | deep |
| HERCULES | 2024-10-11 | 678.9 | 190 | 0.279864 | adjusted | deep |
| STAR | 2024-12-06 | 1,485.05 | 650.05 | 0.437729 | adjusted |  |

Possible missing adjustments: company shares whose open is 1.5x above or below the last close even after adjustment (7 rows):

| symbol | last_date | date | actions | last_close | prev_close | open | last_factor | adj_factor_cumulative |
|---|---|---|---|---|---|---|---|---|
| BALKRISHNA | 2024-03-14 | 2024-03-15 | rights | 39.1 | 39.1 | 25.7 | 1 | 1 |
| KAUSHALYA | 2024-01-11 | 2024-02-06 |  | 9.85 | 985 | 965.5 | 1 | 1 |
| KEEPLEARN | 2024-05-13 | 2024-05-15 |  | 6.05 | 6.05 | 4 | 1 | 1 |
| NAGREEKEXP | 2024-01-29 | 2024-01-30 | rights | 80.05 | 80.05 | 43.15 | 1 | 1 |
| SHEKHAWATI | 2024-08-27 | 2024-09-10 |  | 8.82 | 2.1 | 86.43 | 1 | 1 |
| TIL | 2024-03-21 | 2024-03-26 |  | 557.6 | 557.6 | 157.15 | 1 | 1 |
| UEL | 2024-05-21 | 2024-05-27 |  | 43.8 | 43.8 | 153.3 | 0.15873 | 0.15873 |

### 6e. Do rows continue when a stock moves from EQ to BE?

There were 824 moves from EQ to BE, in 593 symbols. Trading days between the last EQ row and the first BE row (1 means no gap):

| days_since_last | moves |
|---|---|
| 1 | 821 |
| 2 | 2 |
| 3 | 1 |

First BE rows that have delivery data: 0. All series moves:

| last_series | series | moves |
|---|---|---|
| BE | EQ | 853 |
| EQ | BE | 824 |
| BE | BZ | 15 |
| EQ | BZ | 3 |
| BZ | EQ | 1 |

Examples:

| symbol | last_date | last_series | last_close | date | series | close |
|---|---|---|---|---|---|---|
| 20MICRONS | 2024-10-08 | EQ | 270.8 | 2024-10-09 | BE | 274.1 |
| 3PLAND | 2024-01-30 | EQ | 37.75 | 2024-01-31 | BE | 37.95 |
| 3PLAND | 2024-08-12 | EQ | 46.05 | 2024-08-13 | BE | 43.74 |
| 3PLAND | 2024-12-18 | EQ | 74.4 | 2024-12-19 | BE | 70.68 |
| A2ZINFRA | 2024-12-30 | EQ | 23.01 | 2024-12-31 | BE | 24.16 |
| AAATECH | 2024-01-10 | EQ | 103.3 | 2024-01-11 | BE | 101.85 |
| AAATECH | 2024-05-02 | EQ | 129.2 | 2024-05-03 | BE | 128.05 |
| AAKASH | 2024-07-04 | EQ | 15.68 | 2024-07-05 | BE | 15.59 |

### 6f. Does symbol history link a renamed stock?

458 ISINs traded under more than one symbol. 43 renames happened in the profiled years. Company examples:

| isin | old_symbol | old_until | new_symbol | new_from |
|---|---|---|---|---|
| INE498L01015 | L&TFH | 2024-04-22 | LTF | 2024-04-23 |
| INE208C01025 | AEGISCHEM | 2024-06-06 | AEGISLOG | 2024-06-07 |
| INE854D01024 | MCDOWELL-N | 2024-06-06 | UNITDSPR | 2024-06-07 |
| INE069I01010 | IBREALEST | 2024-07-05 | EMBDL | 2024-07-08 |
| INE148I01020 | IBULHSGFIN | 2024-07-25 | SAMMAANCAP | 2024-07-26 |
| INE268L01020 | SPYL | 2024-08-08 | SHEKHAWATI | 2024-08-09 |
| INE763I01026 | TRIL | 2024-08-23 | TARIL | 2024-08-26 |
| INE749B01020 | ORTINLAB | 2024-09-02 | ORTINGLOBE | 2024-09-03 |

The link is not complete: 564 symbols had more than one ISIN over time (a split usually creates a new ISIN), so symbol and ISIN are both needed.

The actions file does not always use the symbol of that day: 65 actions are filed under a different name. Examples:

| traded_as | isin | ex_date | type | symbol_in_actions |
|---|---|---|---|---|
| IBULHSGFIN | INE148I01020 | 2024-02-01 | rights | SAMMAANCAP |
| TIPSINDLTD | INE716B01029 | 2024-02-01 | dividend | TIPSMUSIC |
| SUNDARMHLD | INE202Z01029 | 2024-02-13 | dividend | TSFINV |
| HIL | INE557A01011 | 2024-02-14 | dividend | BIRLANU |
| AKZOINDIA | INE133A01011 | 2024-02-16 | dividend | JSWDULUX |
| TIDEWATER | INE484C01030 | 2024-02-22 | dividend | VEEDOL |
| AEGISCHEM | INE208C01025 | 2024-02-23 | dividend | AEGISLOG |
| CAREERP | INE521J01018 | 2024-02-23 | dividend | CPCAP |

### 6g. How many corporate actions of each type?

| type | count |
|---|---|
| dividend | 1,552 |
| agm | 838 |
| split | 79 |
| bonus | 64 |
| rights | 56 |
| buyback | 39 |
| demerger | 11 |
| other | 2 |
| merger | 0 |

Rows of type `other`:

| symbol | ex_date | type | raw_subject |
|---|---|---|---|
| EASTSILK | 2024-11-22 | other | Capital Reduction |
| MELSTAR | 2024-08-16 | other | Capital Reduction |

Rows not marked as a demerger whose text mentions a scheme, amalgamation, merger, consolidation or reduction: 2.

| symbol | ex_date | type | raw_subject |
|---|---|---|---|
| EASTSILK | 2024-11-22 | other | Capital Reduction |
| MELSTAR | 2024-08-16 | other | Capital Reduction |

Actions the publisher worked out from a price step, not from an exchange notice: 14. Of these, 14 are funds or ETFs.
