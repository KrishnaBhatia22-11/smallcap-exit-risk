# Phase 7: does machine learning beat the share price?

It is about the risk for a **buyer after a sharp rise**. It does not find scams, and it never shows that anybody manipulated a stock. Made by `uv run exitrisk model` with rules version 1.1.0, code commit `d87c67c4ab7d574806296c5d9ad6ef60d6cd69d3`. The first real run used commit `a11758f6ae259fd9fb94435268ed5e54614e64a8`. The plan is `docs/model_plan_phase7.md`.

## 1. The answer

1. **Not shown to be better than the share price.** That is the verdict for the chosen model, M1 logistic regression, in the words fixed before the first run
2. 2015 to 2019: the riskiest 20% by the model held 42.9% of the crashes, by the share price 36.4%. Luck gives 20%. Difference +6.5 points, range -2.4 to +11.1 from whole quarters, -5.6 to +16.2 from quarters and stocks. We had seen these years before, so they flatter
3. 2020 and 2021, one look: 23.7% against 36.2%. Without Covid windows 42.9% against 43.4%
4. Its percentages were not right in later years, so it may only say low, medium or high
5. Only the sealed years from 2022 on are a real test. Nothing here is a cause or a forecast

## 2. Gate

Gate: **PASSED**. It is about correctness, not about a good score.

- yes: the plan (commit `a940f19`) came before the first run and was not changed since
- yes: M1 logistic regression: shuffled endings give 21.1% on average inside quarters and 20.1% inside years. Luck is 20%
- yes: M2 LightGBM: shuffled endings give 22.6% on average inside quarters and 19.9% inside years. Luck is 20%
- yes: rough logistic regression: shuffled endings give 19.9% on average inside quarters and 19.7% inside years. Luck is 20%
- yes: a planted future column was refused: added to the file, asked for by name, hidden in an honest column
- yes: the second implementation agrees: 42,656 answers, 0 differences. It covers M1 and the rough model from the facts on, all scores and ranges, and questions A, B, C and D for M1. For M2 it adds up the finished trees by hand, but it does not train them
- yes: everything on train comes out the same twice, LightGBM bit by bit
- yes: each opened jump, scored alone from the frozen file, gets the same group as in the list. Only the 24 jumps with a missing fact are refused
- yes: R0, R1 and R3 get the scores and ranges of Phase 6
- yes: the files of features and labels are those checked in Phase 5, with the jumps and endings of Phase 4
- yes: the locked rules equal the tag `definitions-v1.1.0`
- yes: rule-v1 equals its tag
- yes: the last jump that was opened is from 2021-08-13. The calendar ends on 2021-12-31, and the sealed part starts on 2022-01-01
- yes: model-v1 was in Git (commit `d87c67c`) before tune was opened, and it was not changed since
- yes: tune gives the same numbers as in the one look

## 3. Train: 2015 to 2019, walking forward

All of them on exactly the same jumps. Luck finds 20%. **These scores are flattering:** we had seen in Phases 4 to 6 how price, rise and swings go with crashes in these same years. For 2015 the models learned from only 41 crashes among 758 jumps.

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 1,515 | 210 | 20.0% | 20.0% to 20.0% | 0.500 | 0.165 | 0.1239 |
| R1 share price | 1,515 | 210 | 36.4% | 30.1% to 41.9% | 0.661 | 0.241 | 0.1207 |
| R3 points card | 1,515 | 210 | 37.5% | 31.3% to 42.7% | 0.667 | 0.262 | 0.1195 |
| M1 logistic regression **(chosen)** | 1,515 | 210 | 42.9% | 33.4% to 48.1% | 0.721 | 0.330 | 0.1176 |
| M2 LightGBM | 1,515 | 210 | 41.0% | 30.4% to 47.2% | 0.683 | 0.315 | 0.1190 |

| minus R1 share price | difference, points | 95% range, quarters | 95% range, quarters and stocks | both above zero |
|---|---|---|---|---|
| R3 points card | +1.2 | -2.9 to +4.8 | -7.1 to +9.0 | no |
| M1 logistic regression | +6.5 | -2.4 to +11.1 | -5.6 to +16.2 | no |
| M2 LightGBM | +4.6 | -3.9 to +9.3 | -8.5 to +13.2 | no |

Chosen: **M1 logistic regression**. Within 2 points of each other the logistic regression is taken. Verdict on train: **not shown to be better than the share price**. Its own range is 33.4% to 48.1% from whole quarters, 30.5% to 51.8% from quarters and stocks. Both stay above 20%, so it is better than luck in these years.

**Part of the difference comes from R1 itself,** which knows only five price groups. Against the plain price without groups the difference is +4.6 points (-4.8 to +10.3 from whole quarters, -8.4 to +16.0 from quarters and stocks). This line was added after the first run and decides nothing.

31 of 2,414 main jumps of train have no crash answer, 20 of them in the test years. Nobody is judged on them. Why, for example because the stock could not be bought, is counted in `reports/phase4_outcomes.md`.

![Crashes found](phase7_charts/1_found.png)

![Better than the share price?](phase7_charts/2_against_price.png)

### Groups of risk

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| R1 share price | low | 625 | 50 | 8.0% |
| R1 share price | medium | 599 | 83 | 13.9% |
| R1 share price | high | 291 | 77 | 26.5% |
| M1 logistic regression | low | 641 | 29 | 4.5% |
| M1 logistic regression | medium | 569 | 88 | 15.5% |
| M1 logistic regression | high | 305 | 93 | 30.5% |

### Year by year

| year | jumps | crashes | R1 share price | M1 logistic regression | M2 LightGBM |
|---|---|---|---|---|---|
| 2015 | 438 | 66 | 38.1% | 39.4% | 32.9% |
| 2016 | 379 | 44 | 35.6% | 43.2% | 36.4% |
| 2017 | 436 | 33 | 50.7% | 60.6% | 66.7% |
| 2018 | 190 | 50 | 24.7% | 34.0% | 40.0% |
| 2019 | 72 | 17 | 38.1% | 47.1% | 37.6% |

### The settings that were chosen

| test year | M1 logistic regression | M2 LightGBM | rough logistic regression |
|---|---|---|---|
| 2015 | alpha 30 | 2 leaves, 60 trees, at least 50 jumps in a leaf | alpha 100 (too few, fixed) |
| 2016 | alpha 30 | 2 leaves, 60 trees, at least 50 jumps in a leaf | alpha 100 (too few, fixed) |
| 2017 | alpha 30 | 2 leaves, 60 trees, at least 50 jumps in a leaf | alpha 1 |
| 2018 | alpha 30 | 2 leaves, 60 trees, at least 50 jumps in a leaf | alpha 3 |
| 2019 | alpha 30 | 2 leaves, 60 trees, at least 50 jumps in a leaf | alpha 3 |
| the frozen model | alpha 30 | 2 leaves, 150 trees, at least 50 jumps in a leaf | alpha 1 |

Chosen again for every test year, only from jumps whose window had closed before it.

## 4. The one look at tune

Opened on 2027-01-01T18:36:08+00:00 with commit `d87c67c`, after model-v1 was committed and tagged. Nothing was changed afterwards. Tune has 7 quarters, so the ranges are rough. It is not new: we had seen R1 and R3 on it. Only the chosen model counts, the other is shown for information.

### All of tune

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 1,061 | 86 | 20.0% | 20.0% to 20.0% | 0.500 | 0.093 | 0.0751 |
| R1 share price | 1,061 | 86 | 36.2% | 25.9% to 53.6% | 0.640 | 0.137 | 0.0734 |
| R3 points card | 1,061 | 86 | 27.0% | 16.8% to 51.0% | 0.587 | 0.112 | 0.0760 |
| M1 logistic regression **(chosen)** | 1,061 | 86 | 23.7% | 7.5% to 65.0% | 0.542 | 0.111 | 0.0857 |
| M2 LightGBM | 1,061 | 86 | 27.2% | 5.7% to 50.0% | 0.531 | 0.098 | 0.0860 |

| minus R1 share price | difference, points | 95% range, quarters | 95% range, quarters and stocks | both above zero |
|---|---|---|---|---|
| R3 points card | -9.3 | -16.3 to +5.4 | -22.6 to +13.5 | no |
| M1 logistic regression | -12.5 | -25.4 to +20.5 | -30.4 to +26.7 | no |
| M2 LightGBM | -9.0 | -27.3 to +7.8 | -32.7 to +15.1 | no |

### Without Covid windows

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 976 | 42 | 20.0% | 20.0% to 20.0% | 0.500 | 0.044 | 0.0452 |
| R1 share price | 976 | 42 | 43.4% | 30.1% to 58.8% | 0.734 | 0.084 | 0.0443 |
| R3 points card | 976 | 42 | 41.0% | 24.0% to 56.5% | 0.702 | 0.078 | 0.0465 |
| M1 logistic regression **(chosen)** | 976 | 42 | 42.9% | 17.4% to 69.2% | 0.736 | 0.106 | 0.0562 |
| M2 LightGBM | 976 | 42 | 35.7% | 9.7% to 55.0% | 0.694 | 0.077 | 0.0570 |

| minus R1 share price | difference, points | 95% range, quarters | 95% range, quarters and stocks | both above zero |
|---|---|---|---|---|
| R3 points card | -2.4 | -12.7 to +11.4 | -24.8 to +19.9 | no |
| M1 logistic regression | -0.5 | -25.3 to +24.3 | -36.2 to +38.5 | no |
| M2 LightGBM | -7.7 | -33.7 to +12.1 | -41.7 to +24.3 | no |

### Groups of risk on tune

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| R1 share price: All of tune | low | 465 | 20 | 4.3% |
| R1 share price: All of tune | medium | 364 | 30 | 8.2% |
| R1 share price: All of tune | high | 232 | 36 | 15.5% |
| M1 logistic regression: All of tune | low | 266 | 18 | 6.8% |
| M1 logistic regression: All of tune | medium | 464 | 24 | 5.2% |
| M1 logistic regression: All of tune | high | 331 | 44 | 13.3% |
| R1 share price: Without Covid windows | low | 435 | 4 | 0.9% |
| R1 share price: Without Covid windows | medium | 339 | 19 | 5.6% |
| R1 share price: Without Covid windows | high | 202 | 19 | 9.4% |
| M1 logistic regression: Without Covid windows | low | 235 | 1 | 0.4% |
| M1 logistic regression: Without Covid windows | medium | 443 | 13 | 2.9% |
| M1 logistic regression: Without Covid windows | high | 298 | 28 | 9.4% |

**The verdict in the end: not shown to be better than the share price.**

## 5. Questions

### A. Does it help inside each price group, or only copy the price?

Only pairs of the same test year and the same price group are compared. 0.5 is luck.

|  | price groups | jumps | crashes | AUC inside | 95% range, quarters | 95% range, quarters and stocks |
|---|---|---|---|---|---|---|
| M1 logistic regression | all five together | 1,515 | 210 | 0.652 | 0.605 to 0.693 | 0.565 to 0.733 |
| M1 logistic regression | low risk by price | 625 | 50 | 0.621 | 0.558 to 0.703 | 0.452 to 0.806 |
| M1 logistic regression | medium risk by price | 599 | 83 | 0.677 | 0.597 to 0.758 | 0.546 to 0.806 |
| M1 logistic regression | high risk by price | 291 | 77 | 0.643 | 0.567 to 0.689 | 0.496 to 0.763 |
| M2 LightGBM | all five together | 1,515 | 210 | 0.608 | 0.538 to 0.679 | 0.506 to 0.712 |
| M2 LightGBM | low risk by price | 625 | 50 | 0.587 | 0.483 to 0.726 | 0.412 to 0.775 |
| M2 LightGBM | medium risk by price | 599 | 83 | 0.651 | 0.572 to 0.765 | 0.512 to 0.806 |
| M2 LightGBM | high risk by price | 291 | 77 | 0.567 | 0.475 to 0.613 | 0.406 to 0.694 |
| plain price, no groups | all five together | 1,515 | 210 | 0.532 | 0.472 to 0.603 | 0.425 to 0.635 |
| plain price, no groups | low risk by price | 625 | 50 | 0.538 | 0.433 to 0.620 | 0.330 to 0.708 |
| plain price, no groups | medium risk by price | 599 | 83 | 0.480 | 0.421 to 0.563 | 0.346 to 0.635 |
| plain price, no groups | high risk by price | 291 | 77 | 0.594 | 0.444 to 0.702 | 0.384 to 0.749 |

The chosen model passes the test of the plan: both ranges lie above 0.5, so **it orders jumps better than luck inside the price groups**. How closely the order follows the price (1 is a copy): M1 logistic regression 0.71, M2 LightGBM 0.70.

**But that test is weak.** The price groups are wide, so the plain price alone still orders a little inside them (0.532). Is the model better than that? The difference in AUC is +0.120, +0.047 to +0.203 from whole quarters and -0.004 to +0.249 from quarters and stocks: **this is not shown**. The reviewer asked for this after the first run. It decides nothing.

A check of R1: the plain price without groups finds 38.3%, +1.9 points against R1 (-1.6 to +6.2).

### B. Without the price, and without each group of facts

Everything learned again. These models are only a check and can never be chosen.

| without | M1 found | M1 change, points | M1 95% range | M2 found | M2 change, points | M2 95% range |
|---|---|---|---|---|---|---|
| locked days | 41.9% | -1.0 | -2.8 to +2.8 | 40.5% | -0.5 | -4.0 to +2.5 |
| market | 39.3% | -3.5 | -5.9 to +4.5 | 36.9% | -4.2 | -8.1 to +3.7 |
| past high | 43.4% | +0.6 | -3.4 to +5.4 | 42.4% | +1.4 | -3.4 to +4.9 |
| price | 40.5% | -2.4 | -6.4 to +3.9 | 36.9% | -4.2 | -8.3 to +2.8 |
| rise | 43.4% | +0.6 | -1.4 to +6.0 | 40.1% | -0.9 | -3.8 to +2.1 |
| shape | 41.4% | -1.4 | -5.1 to +2.8 | 39.5% | -1.5 | -4.1 to +2.1 |
| trading | 43.3% | +0.5 | -3.1 to +5.3 | 38.4% | -2.6 | -5.5 to +2.2 |
| wildness | 42.6% | -0.3 | -6.3 to +5.8 | 41.8% | +0.8 | -3.5 to +5.7 |

Needed, which means that the whole range lies under zero: **none**. Not needed does not mean useless: several facts say similar things and can stand in for each other. And among 16 comparisons one can stand out by luck alone.

### C. Other seeds, and without each year

M2 with 20 seeds: lowest 36.8%, middle 39.0%, highest 41.6%. The seed of the plan, 41.0%, is number 2 from the top. 20 of 20 are above the share price (36.4%). M1 has no chance in it: with its rows in other orders no estimate changes by more than 3e-16. All seeds are judged on the same crashes, so this is no proof against luck.

| without | R1 share price | M1 logistic regression | M2 LightGBM | chosen |
|---|---|---|---|---|
| 2012 | 36.4% | 41.7% | 38.3% | M1 |
| 2013 | 36.4% | 41.3% | 35.7% | M1 |
| 2014 | 35.7% | 43.8% | 39.4% | M1 |
| 2015 | 35.6% | 43.1% | 38.7% | M1 |
| 2016 | 36.6% | 43.4% | 39.6% | M1 |
| 2017 | 33.7% | 39.5% | 34.5% | M1 |
| 2018 | 40.0% | 45.2% | 42.6% | M1 |
| 2019 | 36.2% | 42.5% | 41.3% | M1 |

### D. More training years

Test years 2017, 2018 and 2019 only, 100 crashes, so this is rough: one crash is 1.0 points. Nobody may pick a number of years from this table.

| learned from | crashes to learn from | R1 share price | M1 logistic regression | M2 LightGBM |
|---|---|---|---|---|
| the latest 1 | 38, 8, 42 | 34.2% | 47.4% | 39.0% |
| the latest 2 | 104, 52, 75 | 35.3% | 53.0% | 44.0% |
| the latest 3 | 132, 118, 119 | 35.6% | 48.0% | 49.0% |
| the latest 4 | 142, 146, 185 | 35.6% | 44.0% | 44.7% |
| the latest 5 | 148, 156, 213 | 35.6% | 45.0% | 48.0% |
| all years before | 148, 162, 229 | 35.6% | 45.0% | 48.4% |

In the words of the plan, 5 years against 3: R1 share price: **levelled off**; M1 logistic regression: **got worse**; M2 LightGBM: **levelled off**.

![More years](phase7_charts/4_more_years.png)

### E. Which facts go with a higher estimate?

Goes with, **never causes**. Weights are for facts of the same size (one standard deviation). Facts that say similar things share their weight, so one weight alone can mislead. Direction: +1 means that a higher value always raises the estimate of M2.

| fact | M1: higher values go with | M1 weight | same sign in all years | M2: average share | M2 direction |
|---|---|---|---|---|---|
| `price_vs_past_high` | a lower estimate | -0.412 | yes | 0.167 | -0.93 |
| `market_jump_share` | a higher estimate | +0.346 | yes | 0.307 | +0.54 |
| `swing_before` | a higher estimate | +0.259 | yes | 0.246 | +0.99 |
| `own_return` | a higher estimate | +0.232 | yes | 0.052 | +0.86 |
| `turnover_vs_market` | a lower estimate | -0.211 | yes | 0.096 | -0.96 |
| `raw_price` | a lower estimate | -0.210 | yes | 0.213 | -0.97 |
| `swing_during` | a higher estimate | +0.182 | yes | 0.176 | +0.87 |
| `market_return` | a lower estimate | -0.167 | **no** | 0.025 | -0.55 |
| `largest_day_share` | a lower estimate | -0.097 | yes | 0.039 | -0.51 |
| `fall_from_high` | a lower estimate | -0.080 | yes | 0.000 | [X] |
| `upper_locked_days` | a lower estimate | -0.055 | yes | 0.000 | [X] |
| `turnover_multiple` | a lower estimate | -0.021 | **no** | 0.009 | +0.00 |

### F. Whom does it miss?

M1 logistic regression, test years of train. Place in its year: 0% is the safest jump of that year, 100% the riskiest. This says nothing about the companies, only about prices.

**The 10 worst misses:** they crashed, and the model had put them near the bottom.

| stock | day | place in its year | model | share price | facts |
|---|---|---|---|---|---|
| GLOBOFFS | 2015-01-29 | 1% | low | low | one share costs Rs 837.20; it rose 59% in 30 trading days; its normal trading is 13 times that of the middle small stock |
| SASKEN | 2015-11-24 | 3% | low | low | one share costs Rs 410.45; it rose 56% in 30 trading days; its normal trading is 3.2 times that of the middle small stock |
| SASTASUNDR | 2017-05-08 | 5% | low | low | one share costs Rs 149.90; it rose 60% in 30 trading days; its normal trading is 0.59 times that of the middle small stock |
| SUNDRMBRAK | 2015-01-29 | 6% | low | low | one share costs Rs 494.00; it rose 65% in 30 trading days; its normal trading is 0.54 times that of the middle small stock |
| CMICABLES | 2018-04-27 | 7% | low | low | one share costs Rs 366.45; it rose 55% in 30 trading days; its normal trading is 3.3 times that of the middle small stock |
| RUSHIL | 2019-05-24 | 8% | low | low | one share costs Rs 687.25; it rose 51% in 30 trading days; its normal trading is 3.8 times that of the middle small stock |
| SHREYAS | 2015-06-18 | 9% | low | low | one share costs Rs 699.05; it rose 64% in 30 trading days; its normal trading is 4.9 times that of the middle small stock |
| ALBERTDAVD | 2018-08-31 | 9% | low | low | one share costs Rs 617.15; it rose 60% in 30 trading days; its normal trading is 0.53 times that of the middle small stock |
| SHIRPUR-G | 2016-09-06 | 10% | low | low | one share costs Rs 165.30; it rose 52% in 30 trading days; its normal trading is 8.9 times that of the middle small stock |
| SUMMITSEC | 2017-12-26 | 10% | low | low | one share costs Rs 1,172.25; it rose 60% in 30 trading days; its normal trading is 0.78 times that of the middle small stock |

**The 10 worst false alarms:** they did not crash, and the model had put them at the top.

| stock | day | place in its year | model | share price | facts |
|---|---|---|---|---|---|
| MIC | 2015-07-16 | 100% | high | medium | one share costs Rs 22.35; it rose 106% in 30 trading days; its normal trading is 4.1 times that of the middle small stock |
| SGL | 2016-07-20 | 100% | high | high | one share costs Rs 9.85; it rose 97% in 30 trading days; its normal trading is 0.0082 times that of the middle small stock |
| PRAKASHCON | 2018-01-16 | 100% | high | high | one share costs Rs 9.30; it rose 86% in 30 trading days; its normal trading is 0.46 times that of the middle small stock |
| CTE | 2015-01-09 | 100% | high | high | one share costs Rs 16.15; it rose 167% in 30 trading days; its normal trading is 0.0024 times that of the middle small stock |
| INFODRIVE | 2015-01-14 | 99% | high | high | one share costs Rs 0.80; it rose 51% in 30 trading days; its normal trading is 0.038 times that of the middle small stock |
| TIJARIA | 2017-02-16 | 99% | high | high | one share costs Rs 7.75; it rose 55% in 30 trading days; its normal trading is 0.019 times that of the middle small stock |
| EASUNREYRL | 2019-01-21 | 99% | high | high | one share costs Rs 9.75; it rose 56% in 30 trading days; its normal trading is 0.0077 times that of the middle small stock |
| VARUNSHIP | 2015-06-09 | 99% | high | high | one share costs Rs 8.05; it rose 50% in 30 trading days; its normal trading is 0.099 times that of the middle small stock |
| SALORAINTL | 2015-05-08 | 99% | high | medium | one share costs Rs 55.10; it rose 53% in 30 trading days; its normal trading is 0.03 times that of the middle small stock |
| HIGHGROUND | 2017-12-01 | 99% | high | high | one share costs Rs 14.65; it rose 58% in 30 trading days; its normal trading is 1.5 times that of the middle small stock |

## 6. Are the percentages right?

All four must hold: found divided by expected 0.8 to 1.25, in each year 0.67 to 1.5, slope 0.8 to 1.25, and at most 5 points in each of five groups. Above 1 means that more crashed than the model had said.

|  | found / expected | single years | slope | largest gap of 5 groups, points |
|---|---|---|---|---|
| M1 logistic regression, train | 1.97, **fails** | 1.15 to 3.50, **fails** | 1.02 | 12.5, **fails** |
| M1 logistic regression, tune | 0.59, **fails** | 0.45 to 0.68, **fails** | 0.17, **fails** | 19.8, **fails** |
| M2 LightGBM, train | 1.94, **fails** | 1.04 to 3.23, **fails** | 1.22 | 16.0, **fails** |
| M2 LightGBM, tune | 0.58, **fails** | 0.41 to 0.69, **fails** | 0.10, **fails** | 18.4, **fails** |

**It may only say low, medium or high.** At least one condition of the plan fails.

M1 logistic regression, year by year:

| year | found / expected |
|---|---|
| 2015 | 2.48 |
| 2016 | 1.43 |
| 2017 | 1.15 |
| 2018 | 3.50 |
| 2019 | 2.68 |
| 2020 | 0.68 |
| 2021 | 0.45 |

![Are the percentages right?](phase7_charts/3_percentages.png)

## 7. The rough model for being trapped

**Warning: rough.** It rests on 100 trapped among 1,700 learning jumps, and for 2015 on 5 among 150. 97% of the trapped jumps were first locked at a price limit of 2% or 5% (Phase 5B). So it may only find stocks with narrow limits. It may never show a percentage.

### train, 2015 to 2019

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| rough card of Phase 6 | 1,445 | 93 | 49.8% | 42.6% to 58.3% | 0.715 | 0.198 | 0.0570 |
| rough logistic regression | 1,445 | 93 | 54.8% | 44.9% to 64.9% | 0.718 | 0.313 | 0.0553 |

Difference to the card: +5.1 points, quarters -4.0 to +13.7, quarters and stocks -8.4 to +17.8: **not shown to be better than the rough card**.

### tune: All of tune

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| rough card of Phase 6 | 1,001 | 129 | 42.5% | 36.2% to 49.7% | 0.738 | 0.246 | 0.1076 |
| rough logistic regression | 1,001 | 129 | 43.4% | 36.4% to 53.7% | 0.770 | 0.353 | 0.1028 |

Difference to the card: +0.9 points, quarters -5.7 to +6.4, quarters and stocks -10.3 to +13.2: **not shown to be better than the rough card**.

### tune: Without Covid windows

|  | jumps | bad endings | found in the riskiest 20% | 95% range | AUC | average precision | Brier score |
|---|---|---|---|---|---|---|---|
| rough card of Phase 6 | 924 | 108 | 42.1% | 35.0% to 49.7% | 0.738 | 0.220 | 0.0990 |
| rough logistic regression | 924 | 108 | 45.2% | 36.0% to 56.8% | 0.765 | 0.341 | 0.0936 |

Difference to the card: +3.1 points, quarters -0.5 to +8.6, quarters and stocks -7.5 to +15.9: **not shown to be better than the rough card**.

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| rough model, train, 2015 to 2019 | low | 583 | 16 | 2.7% |
| rough model, train, 2015 to 2019 | medium | 623 | 28 | 4.5% |
| rough model, train, 2015 to 2019 | high | 239 | 49 | 20.5% |
| rough model, tune: All of tune | low | 351 | 10 | 2.8% |
| rough model, tune: All of tune | medium | 318 | 30 | 9.4% |
| rough model, tune: All of tune | high | 332 | 89 | 26.8% |
| rough model, tune: Without Covid windows | low | 325 | 8 | 2.5% |
| rough model, tune: Without Covid windows | medium | 299 | 29 | 9.7% |
| rough model, tune: Without Covid windows | high | 300 | 71 | 23.7% |

## 8. Shuffled endings

|  | mixed inside | average | as good as the real endings | real |
|---|---|---|---|---|
| M1 logistic regression | quarter | 21.1% | 0 of 1000 | 42.9% |
| M1 logistic regression | year | 20.1% | 0 of 1000 | 42.9% |
| M2 LightGBM | quarter | 22.6% | 0 of 200 | 41.0% |
| M2 LightGBM | year | 19.9% | 0 of 200 | 41.0% |
| rough logistic regression | quarter | 19.9% | 0 of 1000 | 54.8% |
| rough logistic regression | year | 19.7% | 0 of 1000 | 54.8% |

## 9. Our guesses

| question | guess | found | our guess was |
|---|---|---|---|
| main score of M1 on train | 33.0% to 44.0% | 42.9% | right |
| main score of M2 on train | 30.0% to 43.0% | 41.0% | right |
| chosen model minus R1 on train, points | -3.0 to +7.0 | +6.5 | right |
| main score of the chosen model on tune | 25.0% to 45.0% | 23.7% | wrong |
| AUC inside the price groups | 0.520 to 0.620 | 0.652 | wrong |
| main score of the rough trapped model | 42.0% to 56.0% | 54.8% | right |
| the chosen model | M1 | M1 | right |
| verdict | not shown to be better than the share price | not shown to be better than the share price | right |
| may it show percentages? | no | no | right |

## 10. What goes into the final test

- `rule-v1` as it is, and `model-v1` as it is, both learned on 2012 to 2019. **model-v1 is not trained again** for the main comparison
- For information only: the same model with the same settings, trained again on 2012 to 2021, made and tagged before the seal is opened
- "Better than the share price" needs both ranges of the difference above zero, on all jumps from 2022 on with a complete outcome
- Shown as a whole, and apart before 5 June 2023 and from that day on. The whole decides. One look
