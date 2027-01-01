# Phase 5B: answers to two outside reviews

**Added later.** These questions came after the results of Phase 4. They never replace the main result, and no rule changed. Made by `uv run exitrisk review-checks` with rules version 1.1.0, code commit `c0b4befbd664a969c7c1088d9d5197b90deca67d`. The first real run used commit `d69ea6dab70fea23f180073806a4d02e2b73051d`. The plan is `docs/plan_phase5b.md`. Train and tune only.

## 1. Old result next to new

| question | old difference, points | new | new difference, points | 95% range | in words |
|---|---|---|---|---|---|
| trapped, both in EQ | +5.6 | 6.0% against 1.6% | +4.5 | +3.4 to +5.9 | most of it remains (80%) |
| lost 10% or more while stuck | +5.6 | 7.3% against 1.3% | +6.0 | +4.5 to +7.7 | most of it remains (106%), * |
| lost 20% or more while stuck | +5.6 | 3.0% against 0.6% | +2.5 | +1.7 to +3.3 | part of it remains (44%), * |
| fall of 2 times the usual or more | +5.4 | 24.6% against 11.0% | +13.6 | +11.5 to +15.7 | another measure: higher after jumps |
| fall of 3 times the usual or more | +5.4 | 8.2% against 3.7% | +4.5 | +3.3 to +5.7 | another measure: higher after jumps |
| crash, without Covid windows | +5.4 | 8.7% against 3.4% | +5.3 | +3.8 to +7.1 | most of it remains (99%) |
| trapped, without Covid windows | +5.6 | 7.2% against 1.8% | +5.4 | +3.9 to +7.0 | most of it remains (95%) |

"Another measure" means that the two numbers count different things, so one cannot be divided by the other. The same is true for the two lines with a *. There the plan had promised this number, so it stands here, but it compares two different things.

## 2. Gate

Gate: **PASSED**. It is about correctness, not about which answer came out.

- yes: the plan (commit `4ddda40`) came before the first run and was not changed since
- yes: the main results of Phase 4 come out again unchanged
- yes: the swings of the jumps are those of the feature file
- yes: the second implementation agrees: 124,101 answers, 0 differences
- yes: working it out twice gives the same numbers
- yes: 20 charts drawn again, and no label changed
- yes: the last price is from 2021-12-31. The sealed part starts on 2022-01-01

## 3. A. Is "trapped" only the 5% price limit?

The true limits are not in our data. They are worked out from the price.

### The limit of the first locked day

| side | 2% | 5% | 10% | 20% |
|---|---|---|---|---|
| trapped jumps | 7 | 215 | 7 | 0 |
| trapped matches | 19 | 165 | 12 | 1 |

Trapped only at a narrow limit (2% or 5%) and only at a wide one (10% or 20%):

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| narrow | 2,593 | 190 | 7.3% | 5.4% to 9.4% | 1.9% | +5.5 | +3.9 to +7.2 |
| wide | 2,593 | 7 | too few to judge |  |  |  |  |

**97% of the trapped jumps were first locked at a limit of 2% or 5%.** So this result is about narrow limits. We cannot tell whether these stocks fall more, or only have narrower limits, because the true limits are not in our data.

### Jump and match both in series EQ

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| as in Phase 4 | 2,593 | 197 | 7.6% | 5.8% to 9.6% | 2.0% | +5.6 | +4.1 to +7.4 |
| both in EQ | 2,369 | 143 | 6.0% | 4.4% to 7.9% | 1.6% | +4.5 | +3.4 to +5.9 |
| both in EQ, train | 1,537 | 64 | 4.2% | 3.4% to 5.1% | 0.9% | +3.3 | +2.6 to +4.2 |
| both in EQ, tune | 832 | 79 | 9.5% | 6.4% to 13.6% | 2.8% | +6.7 | +4.6 to +9.7 |
| both in BE or BZ | 88 | 16 | too few to judge |  |  |  |  |

Verdict for EQ: **higher after jumps**, most of it remains (80%).

|  | series on the jump day | windows | trapped | rate |
|---|---|---|---|---|
| jumps | EQ | 2,464 | 162 | 6.6% |
| jumps | BE | 231 | 64 | 27.7% |
| jumps | BZ | 6 | 3 | too few to judge |
| jumps | other or unknown | 0 | 0 | too few to judge |
| matches | EQ | 11,321 | 137 | 1.2% |
| matches | BE | 801 | 55 | 6.9% |
| matches | BZ | 28 | 5 | too few to judge |
| matches | other or unknown | 0 | 0 | too few to judge |

**EQ does not mean a wide limit.** These are the limits of the first locked day for windows that began in EQ:

| side | 2% | 5% | 10% | 20% |
|---|---|---|---|---|
| trapped jumps | 5 | 150 | 7 | 0 |
| trapped matches | 15 | 112 | 9 | 1 |

### A loss while stuck, for runs of any length

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| lost 10% or more, until the run ends | 2,593 | 189 | 7.3% | 5.5% to 9.3% | 1.3% | +6.0 | +4.5 to +7.7 |
| lost 20% or more, until the run ends | 2,593 | 79 | 3.0% | 2.1% to 4.0% | 0.6% | +2.5 | +1.7 to +3.3 |
| lost 9% or more, until the run ends | 2,593 | 326 | 12.6% | 10.1% to 15.2% | 2.8% | +9.8 | +7.8 to +12.0 |
| lost 18% or more, until the run ends | 2,593 | 115 | 4.4% | 3.2% to 5.7% | 0.8% | +3.7 | +2.7 to +4.8 |
| lost 10% or more, until a sale was possible | 2,593 | 257 | 9.9% | 7.9% to 12.2% | 2.4% | +7.5 | +5.8 to +9.5 |
| lost 20% or more, until a sale was possible | 2,593 | 83 | 3.2% | 2.3% to 4.2% | 0.5% | +2.7 | +1.9 to +3.6 |
| lost 9% or more, until a sale was possible | 2,593 | 378 | 14.6% | 12.0% to 17.6% | 4.1% | +10.4 | +8.4 to +12.9 |
| lost 18% or more, until a sale was possible | 2,593 | 127 | 4.9% | 3.7% to 6.3% | 0.8% | +4.1 | +3.1 to +5.3 |

10% until the run ends: higher after jumps, train +4.4, tune +8.7; 20% until the run ends: higher after jumps, train +1.7, tune +3.8; 9% until the run ends: higher after jumps, train +7.8, tune +13.1; 18% until the run ends: higher after jumps, train +2.7, tune +5.3; 10% until a sale was possible: higher after jumps, train +5.9, tune +10.2; 20% until a sale was possible: higher after jumps, train +2.2, tune +3.6; 9% until a sale was possible: higher after jumps, train +8.4, tune +13.8; 18% until a sale was possible: higher after jumps, train +3.1, tune +5.8. The lines 9% and 18% are there because two days at a 5% limit give -9.75% and two at 10% give -19%.

**How much of this is new?** *These tables were added after a reviewer asked.* At a limit of 5% a loss of 10% needs three locked days, and that is how trapped is defined:

| lost while stuck | jumps | of these also trapped | matches | of these also trapped  | difference without the trapped ones, points | 95% range |
|---|---|---|---|---|---|---|
| 10% or more | 215 | 213 | 136 | 131 | +0.0 | -0.1 to +0.2 |
| 20% or more | 90 | 89 | 57 | 57 | +0.0 | +0.0 to +0.1 |
| 9% or more | 365 | 221 | 290 | 155 | +4.0 | +3.0 to +4.9 |
| 18% or more | 128 | 126 | 80 | 78 | +0.1 | -0.0 to +0.2 |

So the lines of 10% and 20% are **no independent support** for the trapped result: they count almost the same cases.

## 4. B. A fall that is large for this stock

The largest fall, divided by what is usual for the stock in that many days. Usual means its swings *before* the rise. "On any day" takes the largest score of all days and not the one on the day of the lowest close.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| 2 or more | 3,426 | 844 | 24.6% | 20.8% to 29.3% | 11.0% | +13.6 | +11.5 to +15.7 |
| 3 or more | 3,426 | 281 | 8.2% | 6.1% to 11.3% | 3.7% | +4.5 | +3.3 to +5.7 |
| 2 or more, on any day | 3,426 | 1,274 | 37.2% | 33.5% to 41.7% | 15.3% | +21.9 | +20.0 to +23.8 |
| 3 or more, on any day | 3,426 | 509 | 14.9% | 12.2% to 18.5% | 5.3% | +9.6 | +8.1 to +11.2 |

2: higher after jumps, train +13.8, tune +13.4; 3: higher after jumps, train +4.3, tune +4.8; 2 on any day: higher after jumps, train +21.8, tune +22.2; 3 on any day: higher after jumps, train +9.9, tune +8.9. Left out without a known swing: 0 jumps and 0 matches.

**A large fall for the stock is not always a crash.** *Added after a reviewer asked.*

| score | jumps | of these fell by 40% | difference without these crashes, points | 95% range |
|---|---|---|---|---|
| 2 or more | 853 | 281 | +9.2 | +7.1 to +11.2 |
| 3 or more | 287 | 125 | +2.9 | +2.0 to +3.8 |

So the extra crashes are not only the wildness that these stocks had *before* the rise. It does not say why they fall.

## 5. C. Ranges that draw quarters and stocks

|  | difference, points | drawing quarters | drawing quarters and stocks |
|---|---|---|---|
| crash | +5.4 | +3.9 to +7.1 | +3.4 to +7.6 |
| trapped | +5.6 | +4.1 to +7.4 | +3.6 to +8.0 |

Such ranges are known to be a little too wide rather than too narrow. The same stock as a match of many jumps is still not covered.

## 6. D. Without Covid windows

84 jumps of the main rates have a window that touches February to April 2020.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| crash, train | 2,369 | 250 | 10.6% | 7.6% to 14.0% | 4.4% | +6.1 | +4.1 to +8.2 |
| crash, tune | 974 | 42 | 4.3% | 3.0% to 5.4% | 0.9% | +3.5 | +2.3 to +4.5 |
| crash, together | 3,343 | 292 | 8.7% | 6.5% to 11.5% | 3.4% | +5.3 | +3.8 to +7.1 |
| trapped, train | 1,637 | 87 | 5.3% | 4.1% to 6.8% | 1.4% | +3.9 | +2.8 to +5.3 |
| trapped, tune | 888 | 95 | 10.7% | 8.5% to 14.1% | 2.7% | +8.0 | +6.3 to +11.2 |
| trapped, together | 2,525 | 182 | 7.2% | 5.5% to 9.2% | 1.8% | +5.4 | +3.9 to +7.0 |

Verdict: crash **higher after jumps**, trapped **higher after jumps**. Of 85 crashes in tune, **42 remain**.

## 7. E and F

- Rule changes of the market: `docs/market_rule_changes.md`
- 20 charts in `reports/phase4_cases` were drawn again. Entry, crash and sell marks are open now, and locked days lie on top. No label changed

## 8. Our guesses

| question | guess | found | our guess was |
|---|---|---|---|
| trapped matches at the 5% limit | 75.0% to 95.0% | 83.8% | right |
| trapped difference, both in EQ | 2.0% to 5.0% | 4.5% | right |
| difference in lost 10% while stuck | 2.0% to 5.0% | 6.0% | wrong |
| difference in lost 20% while stuck | 0.5% to 2.5% | 2.5% | right |
| difference at a score of 2 | 0.0% to 6.0% | 13.6% | wrong |
| crash difference without Covid windows | 4.0% to 6.5% | 5.3% | right |
| crashes left in tune | 25 to 50 | 42 | right |
| crash range, drawing quarters and stocks | +3.5 to +7.5 | +3.4 to +7.6 | no line was set for right or wrong |
