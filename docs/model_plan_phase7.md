# Phase 7: the plan for machine learning

Written on 2027-01-01, with rules version `1.1.0`, the features of Phase 5 and the frozen `rule-v1`. When this was committed, **no model
had been trained on our data**. This page is not changed after the first real run.

**The question.** Does a model find crashes better than looking at the share price? **"No" is a valid and useful answer.** The gate is
correctness, never a good score. Everything here is about the risk of a buyer after a sharp rise. Nothing here says that a stock was
manipulated, and nothing is a cause.

## What we had already seen

- Phases 4 and 5: crash rates by price, rise and activity, and how well each feature alone separates crashes on train
- Phase 6: on train, the share price (R1) finds 36.4% of the crashes and the points card (R3) 37.5%. On tune 36.2% and 27.0%. So we know
  the number to beat, on train **and** on tune
- The same 1,515 jumps judge all of them. So scores on train are flattering, and **only the years from 2022 on are a real test**

## The models, and no more than these

| | model | inputs |
|---|---|---|
| **M1** | logistic regression (scikit-learn 1.10.0) | the 12 crash features |
| **M2** | a small LightGBM (4.7.0) | the same 12, prepared in the same way |
| **trapped, rough** | logistic regression | its 5 features |

12 crash features: `own_return`, `market_return`, `largest_day_share`, `fall_from_high`, `swing_before`, `swing_during`, `turnover_multiple`,
`turnover_vs_market`, `upper_locked_days`, `raw_price`, `price_vs_past_high`, `market_jump_share`. 5 trapped features: `own_return`,
`turnover_vs_market`, `upper_locked_days`, `lower_locked_days`, `trade_to_trade`. No other fact, no date and no name.

The trapped model rests on 100 trapped jumps in train, nearly all at narrow price limits. It is called **rough** wherever it is named.

## Preparing the facts

The same steps for every model. **Every number comes from the learning jumps only.**

1. **Change the scale** of facts that stretch far: logarithm of `swing_before`, `swing_during`, `raw_price`, of `turnover_multiple` (at least
   0.01) and of `turnover_vs_market` (at least 0.001). Logarithm of 1 + the value for `own_return`, `price_vs_past_high` (at least -0.99),
   `upper_locked_days` and `lower_locked_days`. The other facts stay as they are; `trade_to_trade` is 0 or 1. The two swings are at
   least 0.0001
2. **Fill a missing fact** with the middle value (median) of the learning jumps. 28 of 3,497 jumps miss one
3. **Cut off extremes** at the 1% and 99% point of the learning jumps. Not for the two counts of locked days and `trade_to_trade`. A point is
   found as in Phase 6: place q x (n - 1), with a straight line between two places. Filled values count too
4. **Same size:** minus the average, divided by the standard deviation (divide by n). A fact that never changes becomes 0

## The settings

**M1, 8 settings.** The penalty `alpha` (this is 1/C): 3000, 1000, 300, 100, 30, 10, 3, 1. Penalty on the squares of the weights, never on the
constant. No class weights. The trapped model has the same 8.

**M2, 12 settings.** Leaves per tree 2, 4, 8 x trees 60, 150 x fewest jumps in a leaf 50, 20. Always the same: learning rate 0.05, half of the
facts for each tree, 80% of the jumps for each tree, L2 penalty 1, one thread, `deterministic`, `force_row_wise`, seed 20270101. Rows are
ordered by day and stock, because the draw of jumps depends on the order.

The lists go from simple to free: a strong penalty first; few leaves, then few trees, then large leaves first.

**How one setting is chosen,** again for every test year, and only from its learning years:

- Walk forward inside the learning years: learn on all jumps before a year, estimate that year, with the same gap of 65 trading days
- A year counts only if at least 10 learning jumps before it ended badly, and at least 10 in the year itself
- The setting with the lowest **log loss** over all jumps of these years together wins. A tie within one part in a billion goes to the simpler
  one. We take log loss and not the main score because it uses every jump, and the main score of so few crashes jumps around
- If no year counts, we take the fourth setting of the list (`alpha` 100). This will happen to the trapped model in its first years
- For the frozen model the same is done once more with all of train

## How we judge

**The same test years and the same jumps as rule-v1:** learn on all earlier years, estimate 2015, 2016, 2017, 2018 and 2019, with the gap of Phase
6. For 2015 a model learns from only about 40 crashes. That is few for 12 facts.

- **Main score:** the share of all crashes among the riskiest 20% of jumps of each year. Luck gives 20%. Ties are split fairly
- Also AUC and average precision as in Phase 6, the Brier score, and calibration
- **For the Brier score the rules need a percentage too:** R0 says the crash rate of its learning jumps, R1 and R3 that of the jumps on the
  same level. A level without a learning jump gets the rate of all
- **Low, medium, high:** from the 80% point of the estimates of its own learning jumps up is high, under the 40% point is low

**Ranges,** 95%, 10,000 draws, seed 20270101, two kinds: **whole quarters,** with the same draws as in Phase 6, and **quarters and stocks**
together, as in Phase 5B. The drawn jumps are put in order again. A difference uses the same draws for both sides. Learned numbers stay
as they are, so the ranges are a little too narrow.

**The comparison with R1** is made on exactly the same jumps. R3 and R0 are shown for information.

## The verdict, in fixed words

**On train.** If **both** ranges of "model minus R1" lie above zero: **"adds value on train"**. Otherwise: **"not shown to be better than the share
price"**.

**In the end.** "Adds value" needs more: value on train, and on tune a difference above zero with and without Covid windows. Value on train
only: **"added value on train, and it did not hold up on tune"**. No value on train: **"not shown to be better than the share price"**,
whatever tune says. With fewer than 30 crashes we add "too few to judge".

## Choosing one model

On train only. The higher main score wins. **Within 2 points** (exactly 2 counts) we take M1, because a person can read it. The chosen
model is frozen as **model-v1**, also if it does not beat the share price. Then it is the challenger in the final test, and the share price
stays the rule that we recommend.

## Are the percentages right?

Phase 6 showed rates that moved a lot, so we doubt it. A model may show a **percentage** only if **all** of this holds, on the test years of
train and on tune:

1. crashes found divided by crashes expected (the sum of the estimates) lies between 0.80 and 1.25, for all years together
2. the same lies between 0.67 and 1.50 in each single year, 2015 to 2021
3. the calibration slope lies between 0.80 and 1.25. It is the weight of a logistic regression without penalty of the ending on
   ln(p / (1 - p)). 1 is right, below 1 means too extreme
4. in each of 5 equally large groups, from the safest to the riskiest, the crash rate is at most 5 points away from the average estimate

Otherwise the model **may only say low, medium or high.** If train fails, tune cannot repair it. This is for the chosen model; the others are
shown. The rough trapped model may never show a percentage.

## Questions, and what counts as an answer

**A. Does it help inside each price group, or only copy the price?** AUC inside the 5 price groups of R1: only pairs of the same test year and
the same group are compared, all added up. 0.5 is luck. "Knows more than the price" needs both ranges above 0.5. Also shown: each group of
risk (low, medium, high) alone, how closely the order of the estimates follows the price (rank correlation), and the plain price
without groups as an order of its own. That last line is a check of R1 and no candidate.

**B. Without the price, and without each group of facts.** Everything again, settings too, without: price (`raw_price`); past high
(`price_vs_past_high`); rise (`own_return`); shape (`largest_day_share`, `fall_from_high`); wildness (the two swings); trading (the two
turnover facts); locked days; market (`market_return`, `market_jump_share`). "Needed" means that the range of the loss (quarters) lies under
zero. None of these models can be chosen.

**C. Seeds and years.** M2 with 20 seeds, settings chosen again each time: lowest, middle and highest main score. M1 has no chance in it; we put its
rows in 20 other orders and nothing may change. Both models and R1 without each year 2012 to 2019 in turn.

**D. More training years.** Test years 2017 to 2019 only. Learn from the latest 1, 2, 3, 4 and 5 years before each, with the setting that this test
year had in the main study. If 5 years score more than 2 points above 3 years: "still improving". Within 2 points: "levelled off".
Lower: "got worse". About 100 crashes, so this is rough.

**E. Which facts go with a higher estimate?** M1: the weights, and whether their sign is the same in all five test years and in the frozen model. M2:
the average size of each fact's share in the estimates (SHAP values from LightGBM), and its direction (rank correlation between fact and
share). We say "goes with", never "causes".

**F. Who does it miss?** For the chosen model on the test years of train: the 10 crashed jumps with the lowest place in their year, and the 10
jumps that did not crash with the highest place.

## Before tune is opened

The model is frozen in `config/model_v1.json`: settings, features, every number of the preparation, weights or trees, learning years, package
versions, the edges of low and high, and a checksum. Then a fresh reviewer, at least 30 deliberate mistakes, fixes, commit, and the tag
`model-v1`. Tune opens only with `--open-tune`, only if the file is in Git with its tag and is what train gives today, and the look is written
down first. **One look, with and without Covid windows,** defined as in Phase 6. Nothing may change afterwards. M1, M2, R0, R1 and R3 are all
shown, learned on all of train. Only the chosen model counts.

## Proofs

1. **Shuffled endings,** everything learned again, settings too.
   - *Inside each quarter:* 1,000 times for M1 and the rough trapped model, 200 times for M2. The average should be 17% to 23%
   - *Inside each year:* the same numbers. The average must be 17% to 23%. This is the cleaner test of a leak. A shuffle inside a quarter keeps
     how bad each quarter was, and two of our facts almost name the quarter. So a model may learn "a hot market ends badly" from
     shuffled data too. That would be no leak
   - So: if the first average is above 23% while the second is inside, the gate line passes only with this explanation printed next to
     it, and we also say how far the real score lies above **that** average. If the second is outside, the gate fails
2. **A planted future column** is refused by the guard in three ways: asked for by name, added to the feature file, or hidden in the values of
   an honest column after the check
3. **Second implementation** without project code and without scikit-learn: preparing, settings and weights of both logistic regressions (by
   Newton steps), all scores, and all ranges from the same draws. For M2 it adds up the trees by hand. Agreement within 0.000001 for
   estimates and weights, and within one part in a billion for scores worked out from the same estimates
4. **M2 twice,** with the same bits. **Two builds** with the same files
5. **One jump alone,** from the frozen file and its facts, gets the same answer as in the list
6. A fresh reviewer, and at least 30 deliberate mistakes in a copy of the code

**Gate.** This plan came first; shuffles pass; the guard refuses; 0 differences; M2 repeats; single jumps agree; the same jumps as in Phase 6, with R0,
R1 and R3 as they were; model-v1 frozen and tagged before tune was opened; features, labels, rules and rule-v1 unchanged; nothing after
2021-12-31 read; ruff, mypy and pytest pass.

## One new jump

`uv run exitrisk model --fact name=value ...` scores one jump with the frozen file and opens no data. It needs all facts of the model. It
refuses a missing fact, a value that cannot be, and a jump that is none (a rise under 50%, or not 50 points above the market). It gives low,
medium or high, a percentage only if the rule above allows it, and the strongest reasons for a higher and a lower estimate, in words. It
says if a fact lies outside what the model had seen.

## Fixed now for the final test, Phase 8

1. **Three things go in:** `rule-v1` as it is, `model-v1` as it is, and the two rough ones for trapped as they are
2. **The main comparison uses model-v1 without training it again.** It learned from 2012 to 2019, like rule-v1, so the comparison is fair, and it is
   the object that tune had tried out
3. **For information only:** the same kind of model with the same settings, trained again on 2012 to 2021 with this code (`model-v1-again`). It is
   made, frozen and tagged before the seal is opened. It cannot change the verdict
4. Jumps of 2022 and later with a complete outcome. Main score, AUC, average precision, Brier score and calibration as here, by calendar year
5. **Model minus rule-v1,** same jumps, both kinds of range. "Better than the share price" needs both above zero
6. Shown as a whole, and apart for jumps before 5 June 2023 and from that day on, because ESM began then. The whole decides
7. One look. Nothing is tuned, chosen or repaired afterwards

## Guesses

| question | guess |
|---|---|
| main score of M1 on train | 33% to 44% |
| main score of M2 on train | 30% to 43% |
| chosen model minus R1 on train, points | -3 to +7 |
| the chosen model | M1 |
| verdict | not shown to be better than the share price |
| main score of the chosen model on tune | 25% to 45% |
| may it show percentages? | no |
| AUC inside the price groups | 0.52 to 0.62 |
| main score of the rough trapped model on train | 42% to 56% |
