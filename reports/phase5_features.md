# Phase 5: what was known on the jump day

Made by `uv run exitrisk features` with rules version 1.1.0. Code commit `d0282ec36299db75f76dc45e4b974b7ee3487ba9`. The first real run used commit `e6d2e069b951fbd022123dbbf055485d3a3aa5e5` and started at 2027-01-01T09:43:33+00:00. The plan is `docs/feature_plan_phase5.md`. **Train and tune only. The years from 2022 on are sealed.**

## 1. On one page

- **3,497 jumps** (2,414 train, 1,083 tune), each described by 20 facts that were known at the close of its day
- **No leak found.** Cutting off the future, filling it with nonsense, a made-up later split and a cut of the raw files changed 0 values. That is no proof that none exists: part 3 says what the tests cannot see
- **A second program** gives 0 differences
- **The alarm** did not ring. Its line is 0.75, and the strongest single feature is `raw_price` with 0.66. 0.5 is a coin toss
- **Missing values:** 28 of 3,497 jumps miss at least one feature
- **Train and tune are not alike** in 4 of 20 features

**What this does not show.** No feature was tested as a warning sign here, and there is no model. A feature without a leak can still be useless.

## 2. The features

The sets below are those of the plan after the rule for near-copies. They were chosen by reasoning. **The choice was not blind:** Phase 4 had already shown crash rates by price, size of the rise and heavy activity, and trapped rates by locked days. See the plan.

| feature | simple meaning | days used | crash | trapped |
|---|---|---|---|---|
| `own_return` | how much the stock rose | t-30, t | yes | yes |
| `market_return` | how much the middle small stock rose | t-30, t | yes |  |
| `largest_day_share` | share of the rise that came on its best day | t-30 to t | yes |  |
| `days_since_high` | days since the highest close of the rise | t-29 to t |  |  |
| `fall_from_high` | how far below that close it is now | t-29 to t | yes |  |
| `swing_before` | how uneven its daily moves were before the rise | t-90 to t-30 | yes |  |
| `swing_during` | how uneven its daily moves were during the rise | t-30 to t | yes |  |
| `turnover_multiple` | trading in the rise against normal | t-89 to t | yes |  |
| `turnover_vs_market` | normal trading against the middle small stock | t-89 to t-30, and t | yes | yes |
| `no_trade_days` | days without a trade | t-89 to t |  |  |
| `upper_locked_days` | days on which only buyers were left | t-29 to t | yes | yes |
| `lower_locked_days` | days on which only sellers were left | t-29 to t |  | yes |
| `cheap_locked_days` | doubtful locked days, under Rs 10 | t-29 to t |  |  |
| `raw_price` | price of one share in rupees | t | yes |  |
| `listed_days` | days since its first trade, at most 250 | first trade, t |  |  |
| `price_vs_past_high` | price now against its high before the rise | t-249 to t-30, and t | yes |  |
| `earlier_jumps` | its own jumps in the last 250 days | t-250 to t-1 |  |  |
| `market_jump_share` | how many other small stocks jumped lately | t-29 to t | yes |  |
| `old_rise` | the rise began long before it was seen | all days to t |  |  |
| `trade_to_trade` | the exchange allows no same-day selling | t |  | yes |

**Heavy activity showed no clear difference in Phase 4.** Its two parts, `turnover_multiple` and `upper_locked_days`, stay in for a fair test.

## 3. Gate and leak checks

Gate: **PASSED**.

- yes: the plan (commit `5974332`, 2027-01-01T14:47:18+05:30) came before the first run (2027-01-01T09:43:33+00:00) and was not changed since
- yes: the three leak tests on every jump ran
- yes: cut: 3,497 jumps on 1,418 days, 20 features each, 0 values changed. Largest relative gap 0e+00
- yes: nonsense: 3,497 jumps on 1,418 days, 20 features each, 0 values changed. Largest relative gap 0e+00
- yes: later split: 3,497 jumps on 1,418 days, 20 features each, 0 values changed. Largest relative gap 0e+00
- yes: raw files cut, and the whole dataset built again from them: 50 jumps on 20 days spread over all years, 0 values changed
- yes: the second method agrees on 3,497 jumps, 0 differences. Largest relative gap 0e+00
- yes: the feature file holds the names of the jumps and the features of the plan, and no outcome
- yes: two builds give identical files: features.parquet, labels_for_training.parquet
- yes: the labels give the same counts as the report of Phase 4
- yes: no single feature is above the alarm line of 0.75
- yes: the alarm rings for a column that knows the future
- yes: no price or jump of the sealed years was read: the last price is from 2021-12-31, and the sealed part starts on 2022-01-01

**How the tests work.** *Cut* deletes every row after the jump day and uses the function for one new jump. *Nonsense* fills the next 95 trading days with random prices, trades and price breaks, drops the days after them, and uses the code that builds the whole list. *Later split* multiplies all adjusted prices of each stock by its own random number. These three start from the finished dataset. *Raw files* goes further back: it cuts the download itself, but only for some days.

**What no test here can see:** a value that the publisher corrected or filled in later. The download was made in 2026. Gaps below 1e-12 are rounding and count as 0.

**How independent is the second method?** It has its own steps and no project code. But it starts from the same clean dataset, the same jump list and the same list of price breaks. A mistake in those would be in both.

Files that were read: `open_until_2021/calendar.parquet`, `open_until_2021/events.parquet`, `open_until_2021/doubtful_days.parquet`, `open_until_2021/jumps/jumps.parquet`, `open_until_2021/jumps/dropped_jumps.parquet`, `open_until_2021/panel: panel_2012 to panel_2021`, `processed/outcomes/jump_outcomes.parquet`, `processed/outcomes/results.json`, `raw: prices_adjusted, delivery, actions, universe, demerger_factors, years up to the cut`. The list of most traded stocks and the demerger file cover all years. Their rows after the cut are dropped while reading.

## 4. The alarm

Train only, jumps in the main rates. AUC is the chance that a crashed jump has the higher value. "Either way" is the larger of AUC and 1 - AUC. **This is an alarm for leaks. No feature was chosen, dropped or changed because of it, and it says nothing about how good a model will be.** The last line knows the future and shows that the alarm can ring. Missing values are left out, so a gap that gives something away would not ring.

| column | jumps | crashed | AUC | either way | alarm |
|---|---|---|---|---|---|
| `own_return` | 2,383 | 254 | 0.59 | 0.59 |  |
| `market_return` | 2,383 | 254 | 0.56 | 0.56 |  |
| `largest_day_share` | 2,383 | 254 | 0.47 | 0.53 |  |
| `days_since_high` | 2,383 | 254 | 0.51 | 0.51 |  |
| `fall_from_high` | 2,383 | 254 | 0.49 | 0.51 |  |
| `swing_before` | 2,383 | 254 | 0.64 | 0.64 |  |
| `swing_during` | 2,383 | 254 | 0.58 | 0.58 |  |
| `turnover_multiple` | 2,383 | 254 | 0.47 | 0.53 |  |
| `turnover_vs_market` | 2,383 | 254 | 0.39 | 0.61 |  |
| `no_trade_days` | 2,383 | 254 | 0.52 | 0.52 |  |
| `upper_locked_days` | 2,383 | 254 | 0.52 | 0.52 |  |
| `lower_locked_days` | 2,383 | 254 | 0.51 | 0.51 |  |
| `cheap_locked_days` | 2,383 | 254 | 0.53 | 0.53 |  |
| `raw_price` | 2,383 | 254 | 0.34 | 0.66 |  |
| `listed_days` | 2,383 | 254 | 0.51 | 0.51 |  |
| `price_vs_past_high` | 2,381 | 254 | 0.40 | 0.60 |  |
| `earlier_jumps` | 2,383 | 254 | 0.53 | 0.53 |  |
| `market_jump_share` | 2,362 | 253 | 0.58 | 0.58 |  |
| `old_rise` | 2,383 | 254 | 0.53 | 0.53 |  |
| `trade_to_trade` | 2,383 | 254 | 0.52 | 0.52 |  |
| `future_return_at_end` | 2,383 | 254 | 0.04 | 0.96 | yes |

No feature rang, so no search was needed.

## 5. Ranges, missing and extreme values

Train and tune together. Far out means more than 3 times the width of the middle half away from it. If more than three quarters of the jumps share one value, every other value counts as far out. Nothing was removed or changed.

| feature | missing | lowest | 1% point | middle | 99% point | highest | far out |
|---|---|---|---|---|---|---|---|
| `own_return` | 0 | 0.5 | 0.503 | 0.623 | 1.35 | 8.52 | 45 |
| `market_return` | 0 | -0.369 | -0.119 | 0.0507 | 0.321 | 0.351 | 1 |
| `largest_day_share` | 3 | 0.0334 | 0.0655 | 0.297 | 0.442 | 0.45 | 0 |
| `days_since_high` | 3 | 0 | 0 | 0 | 15 | 26 | 490 |
| `fall_from_high` | 3 | -0.409 | -0.178 | 0 | 0 | 0 | 490 |
| `swing_before` | 0 | 0.000579 | 0.0147 | 0.0337 | 0.0613 | 0.0827 | 1 |
| `swing_during` | 0 | 2.81e-05 | 0.0229 | 0.0484 | 0.0768 | 0.0919 | 0 |
| `turnover_multiple` | 0 | 0 | 0.249 | 2.2 | 20.8 | 1,464 | 107 |
| `turnover_vs_market` | 0 | 5.62e-05 | 0.00262 | 0.512 | 14.4 | 758 | 155 |
| `no_trade_days` | 0 | 0 | 0 | 0 | 16 | 35 | 501 |
| `upper_locked_days` | 0 | 0 | 0 | 0 | 11 | 28 | 785 |
| `lower_locked_days` | 0 | 0 | 0 | 0 | 3 | 9 | 139 |
| `cheap_locked_days` | 0 | 0 | 0 | 0 | 10 | 25 | 239 |
| `raw_price` | 0 | 0.8 | 8.4 | 58.4 | 1,945 | 28,034 | 242 |
| `listed_days` | 0 | 90 | 104 | 250 | 250 | 250 | 123 |
| `price_vs_past_high` | 7 | -0.971 | -0.784 | 0.241 | 1.04 | 3.32 | 8 |
| `earlier_jumps` | 0 | 0 | 0 | 0 | 2 | 4 | 0 |
| `market_jump_share` | 21 | 0.00104 | 0.0068 | 0.0702 | 0.145 | 0.154 | 0 |
| `old_rise` | 0 | 0 | 0 | 0 | 1 | 1 | 229 |
| `trade_to_trade` | 0 | 0 | 0 | 0 | 1 | 1 | 392 |

The largest rise, and a few more, may hold a price break and no real trading. The shape features are missing there, but `own_return` stays. Such jumps are not in the main rates. A very small `swing_during` is not a quiet stock: see limit 5.

**Missing:** `largest_day_share` 3, `days_since_high` 3, `fall_from_high` 3, `price_vs_past_high` 7, `market_jump_share` 21.

**Values that are known but rest on less:**

- 286 jumps have a past high from fewer than 220 days, because the data or the stock starts late, or because of a price break
- price errors that we know of lie in the 250 days before, but not in the rise: 22 rights, 2 unadjusted demerger, 0 unclear demerger, 8 doubtful day. They can move `swing_before` and `price_vs_past_high`
- 197 jumps came so early that `earlier_jumps` can be too low
- 6 jumps are on the very first possible day. Their rise may be old, but `old_rise` cannot know it

## 6. Near-copies

Correlation above 0.9 in either direction, by plain values or by ranks, on train. 190 pairs were tried. **Near-copies:** `days_since_high` and `fall_from_high`. By the rule of the plan: no set holds both, so both sets stay as planned.

The ten most alike pairs:

| first | second | by plain values | by ranks | near-copy |
|---|---|---|---|---|
| `days_since_high` | `fall_from_high` | -0.64 | -1.00 | yes |
| `largest_day_share` | `swing_during` | +0.72 | +0.70 |  |
| `market_return` | `market_jump_share` | +0.68 | +0.58 |  |
| `own_return` | `market_return` | +0.27 | +0.65 |  |
| `turnover_vs_market` | `no_trade_days` | -0.11 | -0.55 |  |
| `largest_day_share` | `upper_locked_days` | -0.51 | -0.46 |  |
| `largest_day_share` | `trade_to_trade` | -0.45 | -0.37 |  |
| `own_return` | `price_vs_past_high` | +0.41 | +0.24 |  |
| `own_return` | `market_jump_share` | +0.20 | +0.41 |  |
| `upper_locked_days` | `trade_to_trade` | +0.38 | +0.40 |  |

## 7. Train against tune

Distance is the largest gap between the two cumulative curves, from 0 (alike) to 1. Above 0.2 we say clearly different. **This changes nothing in the list.** It warns that tune is another kind of market, and that later years may be another one again.

| feature | middle in train | middle in tune | average in train | average in tune | missing, train | missing, tune | distance | clearly different |
|---|---|---|---|---|---|---|---|---|
| `market_jump_share` | 0.0601 | 0.0959 | 0.064 | 0.0927 | 21 | 0 | 0.38 | yes |
| `market_return` | 0.0397 | 0.105 | 0.0486 | 0.103 | 0 | 0 | 0.34 | yes |
| `own_return` | 0.607 | 0.676 | 0.647 | 0.701 | 0 | 0 | 0.26 | yes |
| `largest_day_share` | 0.317 | 0.238 | 0.291 | 0.237 | 3 | 0 | 0.21 | yes |
| `upper_locked_days` | 0 | 0 | 0.635 | 1.31 | 0 | 0 | 0.15 |  |
| `swing_during` | 0.0497 | 0.0447 | 0.0493 | 0.0463 | 0 | 0 | 0.14 |  |
| `no_trade_days` | 0 | 0 | 1.12 | 0.275 | 0 | 0 | 0.13 |  |
| `turnover_multiple` | 2.23 | 2.11 | 4.49 | 3.39 | 0 | 0 | 0.06 |  |
| `trade_to_trade` | 0 | 0 | 0.0932 | 0.154 | 0 | 0 | 0.06 |  |
| `turnover_vs_market` | 0.494 | 0.537 | 1.74 | 2.88 | 0 | 0 | 0.06 |  |
| `price_vs_past_high` | 0.236 | 0.26 | 0.173 | 0.172 | 5 | 2 | 0.06 |  |
| `swing_before` | 0.0336 | 0.034 | 0.0344 | 0.0351 | 0 | 0 | 0.05 |  |
| `raw_price` | 57.3 | 61.5 | 178 | 201 | 0 | 0 | 0.04 |  |
| `fall_from_high` | 0 | 0 | -0.00711 | -0.0129 | 3 | 0 | 0.04 |  |
| `cheap_locked_days` | 0 | 0 | 0.301 | 0.581 | 0 | 0 | 0.03 |  |
| `listed_days` | 250 | 250 | 247 | 245 | 0 | 0 | 0.03 |  |
| `earlier_jumps` | 0 | 0 | 0.394 | 0.434 | 0 | 0 | 0.03 |  |
| `days_since_high` | 0 | 0 | 0.826 | 1.08 | 3 | 0 | 0.03 |  |
| `old_rise` | 0 | 0 | 0.0572 | 0.084 | 0 | 0 | 0.03 |  |
| `lower_locked_days` | 0 | 0 | 0.0601 | 0.141 | 0 | 0 | 0.02 |  |

## 8. Our guesses

| question | guess | found | our guess was |
|---|---|---|---|
| jumps with any missing feature | 0.0% to 5.0% | 0.8% | right |
| near-copies | 0 to 3 | 1 | right |
| highest AUC of one feature | 0.58 to 0.7 | 0.66 | right |
| features that differ clearly between train and tune | 2 to 7 | 4 | right |
| jumps whose past high comes from a shorter history | 8.0% to 25.0% | 8.2% | right |

## 9. Limits, worst first

1. **Jumps of one day share two features.** `market_return` and `market_jump_share` are the same, or almost the same, for every jump of a day, so a model could learn days by heart. Phase 7 must keep whole quarters together when it checks itself
2. **The features were not chosen blind,** and tune was seen in Phase 4. Only the sealed years are new
3. **Corrections that the publisher made later** cannot be seen by any test here
4. **Price limits are worked out, not given.** The locked days depend on them
5. **The two swings measure how uneven the moves are, not how large.** The plan calls them the usual size of a daily move. Not exact: a stock that rises by its limit of 5% every day has a swing near 0. The formula stays as planned
6. **Rupees of 2012 are not rupees of 2021.** `raw_price` is not corrected for that
7. **BZ trading is hidden before July 2014,** so `no_trade_days` can be too high and `trade_to_trade` too low there
8. **A young stock may be an old company** that came from another exchange or came back

## 10. Added later, after the first run

A reviewer asked for the cut of the raw files, the two counts in part 5 and this table. No feature, formula or set changed because of it.

| year | jumps | market_return | market_jump_share | raw_price | turnover_vs_market |
|---|---|---|---|---|---|
| 2012 | 164 | 0.0113 | 0.0356 | 45.1 | 0.455 |
| 2013 | 182 | 0.0313 | 0.0346 | 39.9 | 0.663 |
| 2014 | 533 | 0.0765 | 0.0914 | 58 | 0.671 |
| 2015 | 446 | 0.0355 | 0.067 | 53.2 | 0.444 |
| 2016 | 383 | 0.0496 | 0.0638 | 59.4 | 0.46 |
| 2017 | 439 | 0.0404 | 0.0523 | 78 | 0.571 |
| 2018 | 194 | 0.0171 | 0.0315 | 60.2 | 0.297 |
| 2019 | 73 | -0.0118 | 0.0162 | 49.1 | 0.476 |
| 2020 | 566 | 0.102 | 0.086 | 45.6 | 0.619 |
| 2021 | 517 | 0.115 | 0.113 | 81.4 | 0.507 |

**So the features tell a lot about the time.** `market_return` is almost a name for the day, and an empty `market_jump_share` means early 2012. No model may be judged on days it has already seen.
