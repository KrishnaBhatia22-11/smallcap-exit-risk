# Phase 7 in simple words

Phase 6 found a rule with one fact: the cheaper the share, the higher the risk. Phase 7 asks: **does a computer that looks at 12 facts do
better than one look at the price?**

**The answer: we could not show it.** In 2015 to 2019 the model looked better. In 2020 and 2021 it looked worse. All numbers come from
`reports/phase7_models.md`.

## What is a model?

Think of a shopkeeper who gives points for trust. A customer who paid late loses points. One who comes often gains some. At the end the
shopkeeper adds them up.

A **logistic regression** does that. Each fact gets a **weight**, which says how many points it adds or takes away. The computer finds the
weights from old cases whose ending is known. The sum is then turned into a number between 0 and 1.

**LightGBM** works differently. It asks many small yes-or-no questions, such as "is the price under Rs 30?", and adds up the answers.

| word | meaning |
|---|---|
| **weight** | how much one fact moves the sum |
| **penalty** | keeps weights small, so that the model does not learn luck by heart |
| **setting** | a number that we choose, such as the size of the penalty. The model cannot learn it by itself |
| **walking forward** | learn on years before 2015, test on 2015. Then learn before 2016, test on 2016, and so on |
| **main score** | the share of all crashes that lie in the riskiest 20% of jumps. Luck gives 20% |
| **range** | where the true value may well lie, because we have only a few hundred crashes |
| **tune** | the jumps of 2020 and 2021. We looked at them one time |

## Was it a fair race?

1. Plan first: two models, at most 12 settings each, and the words for every result
2. Same jumps, same years, same score for the model and for the share price
3. Settings were chosen only from years before each test year
4. To "add value", the whole range of the difference must lie above zero, in two kinds of range

| | 2015 to 2019 | 2020 and 2021 |
|---|---|---|
| luck | 20.0% | 20.0% |
| share price | 36.4% | **36.2%** |
| logistic regression, chosen | **42.9%** | 23.7% |
| LightGBM | 41.0% | 27.2% |

In the first years the model was 6.5 points ahead. But the range goes from -2.4 to +11.1 points. Zero lies inside, so this can be luck. And later
the lead was gone.

**An example for the range.** You throw a coin 10 times and get 6 heads. Is the coin unfair? Nobody can say. 10 throws are too few. 210
crashes in a few waves are also fewer than they look.

## One jump step by step: INDBANK, 23 January 2018

On that evening one share cost Rs 33.55. It had risen 61% in 30 trading days.

The model first changes each fact to a common size: 0 is an average jump, +1 is clearly more, -1 clearly less. Then it multiplies by
the weight.

| fact | value | common size | weight | points |
|---|---|---|---|---|
| small stocks that jumped lately | 9.8% | +1.045 | +0.346 | **+0.361** |
| price of one share | Rs 33.55 | -0.513 | -0.210 | +0.108 |
| share of the rise on its best day | 25% | -0.398 | -0.097 | +0.039 |
| days locked at the upper limit | 0 | -0.413 | -0.055 | +0.023 |
| unevenness during the rise | 4.8% | +0.026 | +0.182 | +0.005 |
| market in the same days | +5% | +0.010 | -0.167 | -0.002 |
| trading in the rise against normal | 3.2 times | +0.364 | -0.021 | -0.008 |
| trading against other small stocks | 0.44 times | +0.038 | -0.211 | -0.008 |
| distance to the high of the rise | 0% | +0.280 | -0.080 | -0.022 |
| own rise | 61% | -0.186 | +0.232 | -0.043 |
| unevenness before the rise | 2.7% | -0.688 | +0.259 | -0.178 |
| place against its old high | 31% above | +0.455 | -0.412 | -0.188 |
| **sum** | | | | **+0.087** |

Every jump starts at -2.385, because most jumps do not crash. -2.385 + 0.087 = -2.298. Turned into a number between 0 and 1 that is
0.091. Under 0.069 would be low, from 0.155 on high. So: **medium**.

**What happened?** It crashed. The share price rule also says medium. Medium does not mean safe.

We do not show "9.1%" to a visitor, because these percentages are wrong in later years. See below.

## A second one: KEMROCK, 27 August 2014

One share cost Rs 47.90. It had risen 54% and was locked at the upper limit on 10 of 30 days.

| what moved it | points |
|---|---|
| many other stocks jumped lately, 9.8% | +0.362 |
| wilder than usual before the rise | +0.216 |
| the rise was spread over many days | +0.171 |
| it stood just below its old high | +0.134 |
| **10 locked days** | **-0.215** |
| own rise of 54%, a small one for a jump | -0.195 |
| all others together | +0.050 |
| **sum** | **+0.523** |

-2.385 + 0.523 = -1.862, which is 0.134. Again **medium** for a crash.

**What happened?** It did not crash by our rule. But its holders were **trapped**: they could not sell for days. The rough model for trapped said
**high** here, because of the locked days. One fact can lower one risk and raise the other. That is why we look at both.

## Why are the percentages wrong?

| years | what really happened, divided by what the model said |
|---|---|
| 2015 to 2019 | 1.97, so twice as many crashed |
| 2020 and 2021 | 0.59, so far fewer crashed |

A weather app that says 10% and it rains on 20 of 100 such days is no help. We had fixed four conditions. The model failed most of them, in both
periods. So it may only say **low, medium or high**.

## What we learned besides

- **The price is not everything.** Inside groups of the same price, the model still sorted jumps better than luck in 2015 to 2019. But it is not
  shown that it did this better than the exact price
- **No single group of facts is needed.** Without the price the model still found 40.5%. Other facts stand in for it
- **More years did not help.** With five years to learn from it was no better than with three
- **The future was hard.** The lead of the first years was gone in the next two. We do not say why: to find out, we would have to look at these
  years again, and we had allowed ourselves one look

## Check yourself

```powershell
uv run exitrisk model --fact raw_price=33.55 --fact own_return=0.61 --fact market_return=0.05 --fact largest_day_share=0.25 --fact fall_from_high=0 --fact swing_before=0.0265 --fact swing_during=0.0481 --fact turnover_multiple=3.16 --fact turnover_vs_market=0.44 --fact upper_locked_days=0 --fact price_vs_past_high=0.313 --fact market_jump_share=0.098
```

It opens no data. Leave one fact out, and it refuses.
