# Phase 5 in simple words

Phase 4 asked what happened **after** the jumps. Phase 5 goes back to the evening of the jump day and asks: **what could
somebody know at that moment?** Nothing here says which jumps end badly. That comes later.

All numbers come from `reports/phase5_features.md`. They cover 2012 to 2021. The years from 2022 on are still sealed.

## The idea in one minute

Imagine you stand in front of a stock that has just shot up. It is evening, the market is closed, and you may look at
everything up to today. You fill in a card with 20 facts: how much it rose, how busy the trading was, what one share
costs, and so on. Each fact is a **feature**. We filled in such a card for all 3,497 jumps.

The hard part is not the list. The hard part is **never to peek**. If one fact on the card secretly knows what happens next
week, every model looks clever and is worthless. That mistake is called a **leak**.

## Words you need

| word | meaning |
|---|---|
| **feature** | a fact about a jump that was known at the close of the jump day |
| **label** | the answer, such as "crashed". It is known only later, and is kept in another file |
| **leak** | a feature that secretly knows the future |
| **day t** | the jump day |
| **the rise** | the 30 trading days that end on day t |
| **before the rise** | the 60 trading days before that |
| **near-copies** | two features that say almost the same thing |
| **AUC** | take one crashed and one other jump. How often does the crashed one have the higher value? 0.5 is a coin toss, 1 is always |
| **train, tune** | jumps of 2012 to 2019, and of 2020 and 2021 |

## One real jump, step by step: INDBANK, 23 January 2018

This is the same jump as in `docs/phase4_explained.md`, where it was drawn by lot. Now we stand on its evening.

1. **How much did it rise?** From 20.80 on 2017-12-11 to 33.55. 33.55 / 20.80 - 1 = **+61.3%**. That is `own_return`. The
   middle small stock rose **5.0%** in the same days: `market_return`.
2. **Did it come in one leap?** The best day was the jump day itself, from 29.75 to 33.55, which is +12.8%. Measured with
   logarithms, so that the days add up, this one day made **25%** of the rise: `largest_day_share`.
3. **Is it still going up?** Yes. Today is the highest close of the rise. So `days_since_high` is **0** and
   `fall_from_high` is **0**.
4. **How jumpy is it?** Before the rise the daily moves spread by about **2.7%**. During the rise it was **4.8%**. These are
   `swing_before` and `swing_during`.
5. **Is trading busier?** Before the rise, Rs 1.96 million changed hands on a normal day. During the rise it was Rs 6.18
   million. 6.18 / 1.96 = **3.2 times**: `turnover_multiple`.
6. **Is it easy to trade?** Its normal trading is **0.44** times that of the middle small stock, so less than half:
   `turnover_vs_market`. It traded every day: `no_trade_days` is **0**.
7. **Was it ever stuck at its limit?** No. All three counts of locked days are **0**.
8. **What kind of stock is it?** One share costs **Rs 33.55**. It has been in the data since the start, so `listed_days` has
   its highest value, **250**. Its highest close before the rise, in the last 250 days, was 25.55. Today is **31%** above
   that: `price_vs_past_high`. It did not jump in the 250 days before: `earlier_jumps` is **0**.
9. **Is everybody jumping?** In the last 30 days there were about **10** jumps of other stocks for every 100 small stocks:
   `market_jump_share` is 0.098. That is more than usual. The middle value is 0.070.
10. **Any marks?** The rise was not an old one, and the stock is in the normal series: `old_rise` and `trade_to_trade` are
    **0**.

That is the whole card. It does **not** say that INDBANK fell by more than 40% in the next weeks. On that evening nobody
knew. Every stock has such a card, the ones that crashed and the ones that went on rising.

## How we try to catch a leak

- **Cut.** We throw away everything after the jump day and fill in the card again. Done for all 3,497 jumps
- **Nonsense.** We replace the days after it with wild, random prices. The card must not care
- **Later split.** A company can split its shares years later, and then all its old adjusted prices change. We imitate that
- **Raw files.** We cut the download itself and build everything again from it. This takes long, so we do it for 20 days
- **Second implementation.** Other code, written from the plan, fills in every card again. The same AI wrote both, so it is
  not an independent check
- **Alarm.** If one single fact could separate crashes too well, we would be suspicious. We also show the alarm a column
  that really knows the future, to see that it rings. It does

Not one value changed. But no test can prove that there is no leak. One thing we cannot see: a price that the publisher
of the data corrected years later.

## Three things that are easy to get wrong

- **"Swing" is not "size".** A stock that rises exactly 5% every day has a swing of almost 0, because all days are alike. So a
  small swing does not mean a quiet stock. Our plan called this "the usual size of a daily move". That was not exact
- **The card almost shows the date.** Two facts are about the whole market, so all jumps of one day share them. A model could
  learn "that week was bad" and look clever. Phase 7 must test it on weeks that it has never seen
- **The alarm is not a ranking.** A cheap share has the strongest link with crashes in train (0.66). That is no rule and no
  advice. We looked at it only to search for leaks

## What we may say, and what we may not

| fine | not fine |
|---|---|
| "We describe each jump by 20 facts known on its day" | "We can tell which jumps crash" |
| "Our tests found no leak" | "There is no leak" |
| "Tune was a hotter market than train" | "Our features work in every market" |
| "Heavy activity stays in for a fair test" | "Heavy activity is a warning sign" |

## Your job

Read the list of features in part 2 of the report. Ask for each one: could I really have known this on that evening?
