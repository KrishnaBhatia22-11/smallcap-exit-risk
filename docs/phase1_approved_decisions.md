# Phase 1: approved decisions

Approved on 2026-12-31. Nothing here is built yet. Where this file differs from
`docs/phases/phase_01_brief.md`, this file wins.

## Jumps

- A jump can only happen on a day the stock traded.
- Small-stock eligibility for a jump on day t is checked on day t-30, because a rising stock can
  enter the top-500 list due to its own jump.
- A new jump needs 61 trading days since the last one, and the excess return must have dropped
  below 0.50 at least once in between.
- Not-enterable jumps still start the 61-day wait.
- History counts (60 days, 45 of 60) include the day being checked.
- The market return on day t uses the small-stock list from day t-1.

## Periods and windows

- Drop and count jumps in the last 95 trading days of the train and tune periods, in every run.
- Keep the 61-day rule and flag outcome windows that still overlap.
- No entry yet with fewer than 5 days left in the data means "incomplete".

## Outcomes

- Inside outcome windows, silent days up to the end of the dataset count as no-trade. Flag and
  separately report trapped cases that depend on silent days after the stock's last row.
- Crash, trapped and stopped are separate flags. Stopped stocks stay in the denominator. Also
  report the crash rate if all stopped stocks count as crashes.
- A decision day on the last window day means "no exit". Store days remaining.
- Stopped for under 60 days at the end of the data means "stop unconfirmed".

## Sensitivity

- Crash sensitivities 0.30, 0.40, 0.50 are falls: price multiples 0.70, 0.60, 0.50.
- Sensitivity runs change one value at a time: 7 runs in total.

## Price limits

- Limit tolerance = max(Rs 0.05, 0.1% of prev_close). No tick-size table.
- Flag locked days with a raw close under Rs 10 as low confidence.

## Corporate actions

- Flag jumps whose return or outcome window contains a demerger, rights issue, buyback or merger.
  Exclude them from main rates, count them, and also show results with them included.
  **Demerger part: TO BE CONFIRMED IN PHASE 1. See below.**

## To be confirmed in Phase 1

The decisions above are unchanged. Phase 0 found evidence that some of them need another look. The
evidence is in `reports/phase0_data_profile.md`, for 2024 unless it says otherwise.

### 1. Demergers are mostly adjusted already

The decision above was made believing that demergers are never adjusted. That is not true in this
dataset.

- `demerger_factors` lists 193 NSE demergers from 2010-03-04 to 2026-10-08. 166 are marked
  `adjusted` and 27 are marked `skipped` (19 within normal price noise, 6 with no drop, 2 with no
  trading session near the date).
- In 2024, 10 of 11 demergers were adjusted. The factor really changed in the price file on all 10
  of those ex-dates.
- The exception is UEL on 2024-05-22, skipped as `no_drop`: its price went from 43.80 to 153.30.
- An adjusted demerger uses an estimated value, so it is still less exact than a split.

Options: keep excluding all demergers, or exclude only the `skipped` ones.

Rights issues and buybacks were never adjusted in 2024 (0 of 52 and 0 of 31 ex-dates that had no
other action), so the evidence supports that part of the decision.

### 2. Mergers cannot be flagged by type

No 2024 action has the type `merger`. The merger flag may find nothing. Other years: [X].

### 3. Price limits break on ex-dates

`prev_close` shows the old, unadjusted price on all 134 split and bonus ex-dates. A limit worked
out from it is wrong on those days.

### 4. Funds and rights entitlements must be removed

EQ and BE rows include 251 fund or ETF symbols and 54 rights entitlements. The rules never say to
remove them, but they are not small companies. The ISIN identifies them.

### 5. Some price breaks are not adjusted

Seven company rows in 2024 open 1.5 times above or below the last close even after adjustment. Two
have a rights issue on that day. The other five have no matching action: KAUSHALYA, KEEPLEARN,
SHEKHAWATI, TIL and UEL. KAUSHALYA goes from 9.85 to 965.50. These could become false jumps or
crashes.

### 6. Some stocks trade only once a week

60 symbols had at least 8 one-week gaps between rows in 2024. Four quiet days a week would make
almost any lower-locked day look "trapped".
