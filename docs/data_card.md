# Data card

## Source

| item | value |
|---|---|
| dataset | `tejhq/indian-markets` on Hugging Face |
| pinned commit | `627518cf9afbce750ebb25e9c4ef8e222f369585` |
| made by | TejHQ, from the daily files NSE and BSE publish |
| what we use | NSE only |
| downloaded so far | adjusted prices, delivery and actions for 2012 to 2026; raw prices for 2012 and 2024; the files that cover all years |
| checksums | `reports/data_manifest.json` |
| evidence for this page | `reports/phase0_data_profile.md` (2024) and `reports/phase2_data_quality.md` (2012 to 2026) |

**Rights.** The publisher's MIT licence covers its code, not the data. The authors hold no exchange
licence and cannot grant rights on behalf of the exchanges. They describe the data as free for
personal and research use, and ask people to check NSE and BSE terms before redistribution or
commercial use. For that reason no data file is committed to this repo.

## Dates

| file type | first date | last date |
|---|---|---|
| adjusted prices | 2010-01-04 | 2026-10-30 |
| delivery | 2010-01-04 | 2026-10-30 |
| corporate actions | 2010-01-04 | 2026-10-30 |
| universe, start of list | 2010-05-03 | 2026-10-01 |
| symbol history | 2010-01-04 | 2026-12-30 |
| demerger factors | 2010-03-04 | 2026-10-08 |

The last universe list is valid until 2026-11-01. Symbol history runs two months past the prices,
so it must never be used to learn that a stock was still trading later.

**The data does not fully cover the test period.** A jump can need 65 trading days after it: up to 5
to enter and 60 for the outcome. With prices ending on 2026-10-30:

| outcome window | last jump day that always has a full window | last jump day if entry is on the next day |
|---|---|---|
| 60 trading days | 2026-07-28 | 2026-08-03 |
| 90 trading days | 2026-06-15 | 2026-06-19 |

With the 60-day window, a jump from 2026-07-29 to 2026-08-03 may be "incomplete", and any later
jump always is. The test period ends in September 2026, so its last two months cannot give full
outcomes. These jumps must be counted and kept out of the rates.

## Files and columns

### Adjusted prices (one row per stock per day it traded)

| column | meaning |
|---|---|
| `date`, `symbol`, `series` | the day, the ticker, and the market section (EQ, BE or BZ) |
| `isin`, `name` | the official security code, and the name (sometimes empty) |
| `open`, `high`, `low`, `close`, `last` | raw prices of that day in rupees |
| `prev_close` | the previous close the exchange reported, not adjusted |
| `volume`, `turnover`, `trades` | shares traded, rupees traded, number of trades |
| `adj_factor_cumulative` | the number that makes old prices comparable with new ones |
| `adj_close` | `close` times the factor, checked on every 2024 row |

EQ is the normal section. BE and BZ are trade-to-trade sections, where every trade must be
delivered. BZ is for companies that broke listing rules.

### Other files

| file | what it holds |
|---|---|
| delivery | `delivery_qty` and `delivery_pct`: shares really handed over, EQ rows only |
| actions | dividends, splits, bonuses, rights, buybacks, demergers and meetings, with the original text |
| universe | the 500 most traded securities, one list per month, based on 63 trading days, **including the day the list starts** |
| symbol history | which symbol each ISIN used, and between which dates |
| demerger factors | each demerger, the factor used, and whether it was applied or skipped |

## Which actions are adjusted

| action | adjusted? |
|---|---|
| split, bonus | yes. 2012 to 2026: 570 splits and 506 bonuses; 14 stay unclear, 12 of them bonus debentures or preference shares |
| dividend | yes, on every one we could check. 24 on traded days stay unclear, mostly because a notice gives no amount. So `adj_close` returns include dividends |
| demerger | mostly: 166 of 193 in all years; 143 of 164 since 2012 |
| rights issue | no |
| buyback | no |
| merger | no. Only 2 merger actions exist from 2012 to 2026, so most mergers are not marked |

## Known problems

1. **Some price breaks are not adjusted.** KAUSHALYA goes from 9.85 to 965.50 and SHEKHAWATI from
   8.82 to 86.43 with no matching action and no factor change. These would look like huge jumps.
2. **The table is not only companies.** In 2024 it holds 251 fund or ETF symbols and 54 rights
   entitlements, inside the EQ and BE series.
3. **`prev_close` shows the old price on split and bonus ex-dates.** Price limits worked out from it
   are wrong on those days. It is also unreliable after long gaps for a few stocks.
4. **A missing row has two possible meanings.** See the next section.
5. **Some stocks trade about once a week.** 60 symbols did so for 8 or more weeks in 2024.
6. **The actions file sometimes uses a later name.** 65 actions in 2024 are filed under a symbol the
   stock did not use yet. Match by ISIN and date, not by symbol alone.
7. **A split usually changes the ISIN.** 564 symbols had more than one ISIN, so neither symbol nor
   ISIN alone follows a stock through time.
8. **Delivery data stops when a stock moves to BE or BZ.** Missing delivery is not zero delivery.
9. **There are no universe lists for July to September 2011**, and lists up to June 2011 have no
   ISIN. Both are before the study starts in 2012.
10. **14 ETF splits in 2024 were worked out by the publisher** from a price step, not from a notice.

11. **Silence is not failure.** 494 companies stopped 60 or more trading days before the end, and the
    data does not say why.
12. **55 companies are cut in two** by a gap of more than 30 calendar days. 15 more changed symbol and
    ISIN together within 30 days and are joined.
13. **Many stocks vanish on one day.** On 2015-01-29, 19 ended and 21 paused.
14. **April 2013 to June 2014 has many missing days** for small companies. A price audit found that they are real
    days without a trade. **NSE's own files have no BZ rows before 9 July 2014**, so BZ trading before that is
    hidden, and main trapped results start then.
15. **INFIBEAM and VERTOZ have factors near 10 for a good reason.** Both later joined 10 shares into
    1: INFIBEAM (now CCAVENUE) on 2026-10-19, which the publisher worked out from the price step, and
    VERTOZ on 2025-06-25, from an official notice. Old prices are multiplied by 10
    to compare with today's.
16. **One DVR looks like an ordinary share:** GATECHDVR, `INE224E01036`.

## What a missing row means

A missing row could mean "no trade" or "bad row removed by the publisher". The publisher says it drops
zero-volume rows and rows whose close is outside the low-high range.

This dataset alone cannot tell the two apart. A price audit, `reports/price_audit.md`, looked at NSE's own daily
files for April 2013 to June 2014, where most of the gaps are. Of 49,170 missing stock-days it could check 47,825,
and none had a normal trade. So these are **real days without a trade**.

Three limits stay:

- For gaps longer than 20 days in the section BE nobody can tell.
- NSE's files leave out BZ before 9 July 2014. A share in BZ then looks silent, even if it traded.
- 11 stocks probably traded between 2022 and 2024 on days that no NSE file shows.

This project does not scrape exchange websites. The audit used files that others had collected, and none is kept
here.

## What is not in the data

- **Price limits (circuit bands).** They have to be inferred from prices.
- **Company size.** There is no market value or share count. The top-500 list ranks trading value,
  not size, so "small" really means "less traded".
- **SME stocks.** Series SM and ST have 0 rows in 2024.
- **Why a stock stopped trading.** There is no reason for a suspension, delisting or merger.
