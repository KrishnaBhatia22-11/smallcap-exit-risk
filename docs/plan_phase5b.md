# Phase 5B: the plan for answering two outside reviews

Written on 2027-01-01, with rules version `1.1.0` (tag `definitions-v1.1.0`). When this was committed, none of the numbers
asked for here had been worked out, apart from those named under "Already seen".

**These questions came after the results of Phase 4.** So everything here goes under "Added later". It never replaces the main
result, no rule changes, and we report every check whatever it shows. Train and tune only, from the copy of the data that ends
on 2021-12-31. This page is not changed after the first real run.

## Already seen

- Of 229 trapped jumps in the main group, the first locked day was at the 5% limit in 215, at 2% in 7 and at 10% in 7
- Trapped, main group: 7.6% after jumps against 2.0%, +5.6 points, range +4.1 to +7.4
- Crash: 9.8% against 4.4%, +5.4 points, range +3.9 to +7.1. With matches that swung as much during the rise: +3.8
- Crashes in tune come mostly from one quarter

So for check A we already know where it points. For B, C and D we do not know the numbers.

## Words

- **Jump, match, entry, window, blocked day, main group** are those of `docs/definitions.md`
- **Jumps against matches** is the calculation of Phase 4: the matches of a jump are averaged first, each jump counts once, and
  the range comes from drawing whole quarters 10,000 times with seed 20270101
- **Verdict** has the words of Phase 4: "higher after jumps" needs a range above zero and a difference above zero in train and
  in tune. Fewer than 30 jumps or 30 bad endings is "too few to judge"
- **How much remains** is the new difference divided by the old one. Two thirds or more: "most of it remains". One third to two
  thirds: "part of it remains". Less: "little remains". If the range touches zero we say "not shown any more", whatever the share

## A. Is "trapped" only the 5% price limit?

Three locked days at a 5% limit are easier to reach than three at 20%. The same fall then counts as trapped for one stock and not
for another. The true limits are not in our data. We work them out from the price, as rule 10 does.

**A1. The limit of the first locked day.** For every trapped jump and every trapped match of the main group: take the first run
that makes it trapped, and the limit of its first lower-locked day. Shown as counts. Then the trapped comparison twice more, once
counting only traps whose first locked day was at 2% or 5%, and once only those at 10% or 20%.

**A2. Same kind of trading.** The trapped comparison only for jumps in series EQ on the jump day, and only with their matches in
EQ on that day. Apart from it, jumps in BE or BZ with their matches in BE or BZ, with counts. **Limit of this check:** a stock in
EQ can have a 5% limit too, and can move to BE inside the window. So we also show the limits of A1 for the EQ part alone.

**A3. A loss while stuck, without counting days.** For each run of blocked days inside the window, of any length from 1: the last
close of the run divided by the last close before the run, minus 1. A holder **lost 10% while stuck** if one run has -10% or
worse. The same for 20%. Who is counted: the main group without weekly windows, as for trapped.

- A run of days without a trade keeps its old price, so it shows no loss during the run. So a second version goes up to the first
  close at which a sale was possible. If there is none in the window, the last close of the window counts
- **The lines 10% and 20% are not quite fair to all limits.** Two days at the 5% limit give -9.75%, one day at 10% often gives
  -9.9%, because limits are rounded, and two days at 10% give -19%. So we also show the lines 9% and 18%. The 10% and 20% lines
  come first, because they were asked for
- This does not depend on the *number* of days. It still depends on limits: with a wide limit a stock can fall 10% on a day on
  which everybody could sell, and that is no loss while stuck

**What we will say.** The part that remains in A2 and in A3, each with its range.

## B. A fair crash measure for wild stocks

A fall of 40% is normal for a wild stock and rare for a calm one. Divide by what is normal for the stock.

- **Fall:** the lowest close of the window against the entry price, ln(entry / lowest close). Only traded days count. 0 if the
  price never closed below entry. **Day of the fall:** the first day with that lowest close, counted from entry, so entry has 0
- **Score:** fall / (`swing_before` x square root of the days since entry). `swing_before` is the formula of Phase 5, used for
  jumps and matches alike: the standard deviation of the daily moves of days t-89 to t-30, without days of a price break
- We compare the share of jumps and of matches with a score of **2 or more** and of **3 or more**
- A window without a known swing above 0 is left out on its side and counted
- **Second version:** the largest score on any traded day of the window, and not the score on the day of the lowest close
- Who is counted: all jumps in the main rates, as for crashes

If the jumps are no longer clearly higher at 2, we must say that the extra crashes fit the wildness these stocks had before.

## C. Ranges that draw quarters and stocks

The main range draws quarters only. But the same stock can jump in several quarters. Here each try draws as many quarters as there
are, and as many jump stocks as there are, both with replacement. A jump counts (times its quarter was drawn) x (times its stock
was drawn). 10,000 tries, seed 20270101, for the main crash result and for trapped. Such ranges are known to be a little too wide
rather than too narrow. The same stock as a *match* of many jumps is not covered.

If the range touches zero, the main result is weaker than we said, and the README must say so.

## D. Covid

The main crash and trapped results without jumps whose window touches 2020-02-01 to 2020-04-30. The window goes from the entry day
to its last day. We show train, tune and together, and how many crashes remain in tune.

## E. Rule changes

`docs/market_rule_changes.md` from official NSE and SEBI pages only: ESM, ASM, GSM, trade-to-trade and price limits, with date,
document number and link. Single documents are read; nothing is scraped and no price or list of stocks is taken. Each line says
if we read the document itself. What we cannot confirm is marked. No sealed price is looked at.

## F. Charts

The 20 cases are drawn again. Entry, crash and sell marks become open rings, squares and diamonds, and the marks of locked days lie
on top of them. Code compares every label with `reports/phase4_manual_check.csv`. **No label may change.** The owner's file is
not touched.

## Proofs

- Tests first, on small made-up stocks
- A **second implementation** of A2, A3, B and D, written from this page without project code. 0 differences
- Two runs give the same numbers
- The old main results come out again unchanged: 3,426 jumps, 335 crashes, 197 trapped
- A fresh reviewer, together with Phase 6

## Guesses

| question | guess |
|---|---|
| A1: trapped matches at the 5% limit | 75% to 95% |
| A2: trapped difference, both in EQ | +2 to +5 points |
| A3: difference in lost 10% while stuck | +2 to +5 points |
| A3: difference in lost 20% while stuck | +0.5 to +2.5 points |
| B: difference at a score of 2 | 0 to +6 points |
| C: crash range, quarters and stocks | +3.5 to +7.5 points |
| D: crash difference without Covid windows | +4 to +6.5 points |
| D: crashes left in tune | 25 to 50 of 85 |
