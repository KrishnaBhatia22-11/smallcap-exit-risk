# Price audit: can we trust the prices?

**In one line:** a script compared our prices with two other sources and found no wrong raw price, but it found 134
days on which our *adjustment* or our *list of company actions* is probably wrong.

This page is written by hand from the report of a separate, private comparison made on 2026-12-31. It is a summary.
No price file of another source is in this repo: one of the sources states no licence.

## What was compared

**It was automatic. No person checked a row by hand.**

| source | where it comes from | what it can show | what it cannot show |
|---|---|---|---|
| NSE's own daily files, collected by others | the same exchange as our data | if the publisher of our dataset changed or lost a row | if NSE itself published a wrong price |
| Yahoo Finance data, collected by others | a separate supplier, but its prices also start at NSE | if two suppliers agree on each daily move | the same |

**Neither source is fully independent of our data.** No fully independent source was found. The pass marks were
written down before any price was compared.

## Results

| check | 2012 to 2021 | 2022 to 2026-10-30 |
|---|---|---|
| raw prices against NSE's files | 100% of 3,887,854 shared rows are the same, 2,412 stocks | 100% of 2,666,842 shared rows, 3,336 stocks |
| daily moves against Yahoo, within 0.5% or Rs 0.05 | 99.915% of 3,196,441 agree, 1,766 stocks | 99.802% of 2,310,395 agree, 2,666 stocks |
| splits, bonuses and dividends of 2% or more | 24 likely errors in 2,802 events, 0.86% | 8 likely errors in 1,186 events, 0.67% |
| demergers | 3 of 98 look wrong, and up to 6 are possible | 1 of 65 looks wrong, and up to 5 are possible |
| rights issues | 127, never adjusted | 192, never adjusted |

The limit for splits, bonuses and dividends was 1%, so they pass, but only just. The demergers do not pass.

Most differences from Yahoo are on Yahoo's side: the raw NSE file has our price on every one of those rows that it
covers.

## What the study does with it

- **The error list is `config/doubtful_days_v1.csv`.** It has 134 days: 67 before 2022 and 67 from 2022 on. 50 have
  strong evidence and 84 weak evidence. 29 of them belong to one cash fund, which can never have a jump
- **Each of these days is now a price break.** A jump with such a day in its 30 days or in its outcome window leaves
  the main results. It is counted, and results are shown with it put back
- **No price was changed.** No notice proves the right number, so a correction would be a guess
- **Every demerger now leaves the main results,** also one that the publisher adjusted
- **Rights issues already did**

## Missing days, April 2013 to June 2014

In this time many shares have days without a row. It looked as if the publisher had lost them. It did not.

- 49,170 stock-days are missing. NSE's own files cover 47,825 of them, and show no normal trade on any. So these
  are **real days without a trade**, and our rule to treat them so is right
- For gaps longer than 20 days in the section BE, nobody can tell
- **NSE's files hold no share of the section BZ before 9 July 2014.** BZ is for companies that break the listing
  rules. At least three stocks traded in that time and we cannot see it. A silent stock could be such a hidden one.
  **So main trapped results still start with jumps from 2014-07-01**
- Two dates are not proof that companies failed: 2013-12-09, when 8 stocks went silent, and 2015-01-29, when 40 did
  and 12 came back later. Our rules already label such days as a mass stop

## The 20-row check is closed

The owner's older check of 20 random rows, `reports/phase2_manual_check.csv`, was finished by script. The owner
closed it.

| result | rows |
|---|---|
| match | 17 |
| match after an adjustment that the website makes and we do not | 1: SGIL, 2022-06-08 |
| not found in either source | 2: SHILPI, 2013-09-02, and LLOYDELENG, 2016-10-30 |

- Several of the 17 match Yahoo only after Yahoo's own changes for dividends and splits are taken out again
- PARABDRUGS, 2016-06-10, was found in NSE's file only
- For the two missing rows, only the close has some support: NSE's file of the next day shows it as previous close
- The first ten rows are in `phase2_price_check_web.md`

## Limits

- 18% of our rows from 2012 to 2021, and 13.3% after that, have no Yahoo price. 762 and 18 rows have no check at all
- **Companies that stopped trading are the weak spot.** Yahoo has 72 of the 549 companies that stopped before
  November 2023. These are the ones this study cares about most. For the others we have NSE's files alone
- Adjusted prices were tested on action days only
- For a stock that Yahoo does not have, a missing dividend cannot be found. So the list of doubtful days is not
  complete
- 11 stocks probably traded between 2022 and 2024 on days that no NSE file shows. A gap is not always a stop
- Nobody read a new notice for any day on the list

## What we may say

- "Raw prices were compared by a script with NSE's own daily files and are the same on every shared row."
- "A script compared daily price moves with Yahoo Finance data. 99.9% agreed for 2012 to 2021 and 99.8% for 2022 to
  October 2026."
- "The script found 24 likely errors in 2,802 split, bonus and larger dividend days of 2012 to 2021. All days on the
  error list are left out of the main results."

## What we may not say

- That a person checked the prices
- That a source independent of NSE confirmed them
- That every price or every adjustment is right
- That the prices of companies that stopped trading were confirmed by a second supplier
- That we know why trading was thin in 2013 and 2014, or why 40 stocks went silent on one day
