# Phase 5: the feature plan

Written on 2027-01-01, with rules version `1.1.0` (tag `definitions-v1.1.0`). When this was committed, **no feature of this
list had been worked out on real data as a feature, and none had been compared with an outcome for this phase.**

A **feature** is a fact about a jump that was known at the close of the jump day. This page is not changed after the first
real run. Anything thought of later goes into a part called "Added later" in the report.

## What we had already seen

This list is not blind, and we say so. Phase 4 showed, for train and tune, how often jumps crashed by year, price on the
jump day, size of the rise and heavy activity, how often they were trapped by turnover and by locked days, and that jump
stocks swing more. So for price, size of the rise, swings and locked days we had a hint before we wrote this page. The
owner's brief named the topics. We choose by the reason given for each one, and no feature is chosen, dropped or changed
because of how well it fits. Tune was seen in Phase 4 too. Only the sealed years from 2022 on are really new.

## Lines we do not cross

1. No model, no simple rule, and no choosing by fit
2. Train and tune jumps only, from the copy of the data that ends on 2021-12-31
3. Nothing after day t. No `future_` column, no saved stop label, no later name, no level of an adjusted price, and no
   value that a later split can change. Adjusted prices are used only as one divided by another
4. Never the calendar year, a date, the company name or the sector as an input. The file holds `stock_id`, `date`, `day`
   and `period` only to say which jump a row is. The guard refuses them as inputs

## Words

- **Day t** is the jump day. **The rise** is the 30 trading days t-29 to t. Its starting price is the close of day t-30
- **Before the rise** means the 60 trading days t-89 to t-30, as in rule 24
- **Close** means the adjusted close, carried forward on a day without a trade. **Raw close** is the price really paid
- **Move** of a day is its close divided by the close of the day before, minus 1. A day without a trade has a move of 0
- **Small stocks of the day** are the stocks behind the market return (rule 6): small on day t-30 and traded on day t
- **Price break** here is an event `price_break` in `events.parquet`. A doubtful day that is a break only because it is on
  our list (`already_a_break` is false) does **not** count here. That list was made in 2026, so nobody had it on day t
- **Locked** days follow rule 10. **Cheap** locked days have a raw close under Rs 10 and are doubtful

## The list: 20 features

"Crash" is the core set for the crash model, 12 features. "Trapped" is the set for the rough trapped model, 5 features.

| | name | simple meaning | days used | crash | trapped |
|---|---|---|---|---|---|
| 1 | `own_return` | how much the stock rose | t-30, t | yes | yes |
| 2 | `market_return` | how much the middle small stock rose | t-30, t | yes | |
| 3 | `largest_day_share` | share of the rise that came on its best day | t-30 to t | yes | |
| 4 | `days_since_high` | days since the highest close of the rise | t-29 to t | | |
| 5 | `fall_from_high` | how far below that close it is now | t-29 to t | yes | |
| 6 | `swing_before` | usual size of a daily move before the rise | t-90 to t-30 | yes | |
| 7 | `swing_during` | usual size of a daily move during the rise | t-30 to t | yes | |
| 8 | `turnover_multiple` | trading in the rise against normal | t-89 to t | yes | |
| 9 | `turnover_vs_market` | normal trading against the middle small stock | t-89 to t-30, and t | yes | yes |
| 10 | `no_trade_days` | days without a trade | t-89 to t | | |
| 11 | `upper_locked_days` | days on which only buyers were left | t-29 to t | yes | yes |
| 12 | `lower_locked_days` | days on which only sellers were left | t-29 to t | | yes |
| 13 | `cheap_locked_days` | doubtful locked days, under Rs 10 | t-29 to t | | |
| 14 | `raw_price` | price of one share in rupees | t | yes | |
| 15 | `listed_days` | days since its first trade, at most 250 | first trade, t | | |
| 16 | `price_vs_past_high` | price now against its high before the rise | t-249 to t-30, and t | yes | |
| 17 | `earlier_jumps` | its own jumps in the last 250 days | t-250 to t-1 | | |
| 18 | `market_jump_share` | how many other small stocks jumped lately | t-29 to t | yes | |
| 19 | `old_rise` | the rise began long before it was seen | all days to t | | |
| 20 | `trade_to_trade` | the exchange allows no same-day selling | t | | yes |

With 254 crashes in train, 12 features leave about 21 crashes for each. With 100 trapped cases, 5 features leave 20 for each.

**Left out, and why.** The excess return is exactly feature 1 minus feature 2, so it would add nothing. The marks *late* and
*waited* each cover about 3% of the jumps, too few to learn from alone. Both mean that the rise began long before, so they
are one feature, 19. The size of a stock's price limit is not given in the data.

## Each feature in detail

Every number is stored as it is. Nothing is cut off, filled in or rescaled here. That is a choice for Phase 7, made on train.

### Size

**1. `own_return`.** close(t) / close(t-30) - 1. This is the own return of rule 7. *Why:* the further a price ran, the more
it can give back. *Missing:* never.

**2. `market_return`.** The middle 30-day return of rule 6 on day t. *Why:* a rise together with the whole market differs from
one alone, and a hot market can turn. *Missing:* never, because a jump needs it.

### Shape

**3. `largest_day_share`.** The largest ln(close(d) / close(d-1)) over d = t-29 to t, divided by ln(close(t) / close(t-30)).
Logarithms make the days add up. It can be above 1 if the other days fell together. *Why:* one leap on news differs from a
steady climb. *Missing:* a price break lies in t-29 to t, so a leap may not be real.

**4. `days_since_high`.** Look at the traded days t-29 to t. Take the highest close, and the **last** traded day whose close is
at least that high (two closes count as equal within one part in a billion). The feature is t minus that day, 0 to 29. *Why:*
a rise that has already stalled differs from one still going. *Missing:* as for 3.

**5. `fall_from_high`.** close(t) divided by the highest close of 4, minus 1. It is 0 or below. *Why:* as for 4, in size.
*Missing:* as for 3.

### Wildness

**6. `swing_before`.** The standard deviation (divide by n-1) of the moves of days t-89 to t-30. The move of a day with a price
break is left out. *Why:* a stock that always swings falls 40% more easily, jump or not. Phase 4 showed that part of our gap
goes with this. *Missing:* fewer than 30 moves.

**7. `swing_during`.** The same over days t-29 to t. *Why:* the rise itself can be calm or wild. It partly repeats feature 1,
because a large rise needs large moves. *Missing:* fewer than 20 moves.

### Trading

**8. `turnover_multiple`.** The median daily turnover in rupees of t-29 to t, divided by that of t-89 to t-30. A day without
a trade is 0. This is the number in rule 24. *Why:* a rush of new buyers may leave as fast as it came. **Honest note:** in
Phase 4 heavy activity showed no clear difference for crashes. We keep it for a fair test. *Missing:* never expected,
because a small stock traded on most days. Missing if the lower number is 0.

**9. `turnover_vs_market`.** The stock's median daily turnover of t-89 to t-30, divided by the median of the same number over
all small stocks of the day. *Why:* where little is traded, selling moves the price, and buyers can vanish. Rupees alone would
grow with the years, so we compare with other stocks of the same days. *Missing:* never expected.

**10. `no_trade_days`.** Days t-89 to t without a trade. *Why:* who cannot trade today may not be able to sell tomorrow.
*Missing:* never. **Careful:** before July 2014 our data hides trading in the series BZ, so some days only look empty.

### Limits

**11. `upper_locked_days`.** Upper-locked days in t-29 to t with a raw close of Rs 10 or more. *Why:* a price held at its
limit day after day is a one-sided market, which can turn the other way. It also hints at a narrow limit. *Missing:* never.

**12. `lower_locked_days`.** The same for lower-locked days. *Why:* sellers were already stuck once. *Missing:* never.

**13. `cheap_locked_days`.** Upper- and lower-locked days in t-29 to t with a raw close under Rs 10. *Why:* kept apart,
because one price step is close to a limit down there and the day may not be locked at all. *Missing:* never.

### The stock

**14. `raw_price`.** The raw close of day t, in rupees. *Why:* one price step is a big move for a cheap share, and cheap shares
draw people who hope for a quick gain. It is a real price of that day, so a later split does not change it. *Missing:* never.
**Careful:** Rs 20 in 2012 and in 2021 are not quite the same.

**15. `listed_days`.** Trading days from the stock's first trade in our data to t, counting both, but at most 250. A stock whose
first trade is in the first 60 trading days of the data counts as old and gets 250, because we cannot see its start. *Why:*
a young stock has no settled price. *Missing:* never. Without the limit of 250 this number would grow with the calendar
year. **Careful:** a company that came from another exchange, or came back after a long gap, looks young.

**16. `price_vs_past_high`.** close(t) divided by the highest close of days t-249 to t-30, minus 1. Only days from the last
price break on are used. *Why:* a price far above everything before differs from one that climbs back after a fall.
*Missing:* a price break lies in t-29 to t, or fewer than 60 days can be used. **Careful:** for stocks with a shorter
history the high comes from fewer days. This is so for every jump before the 250th trading day of 2012. We count them.

**17. `earlier_jumps`.** Jumps of the same stock on days t-250 to t-1. Every jump counts, also one that was dropped at the end
of a period. *Why:* some stocks jump again and again. *Missing:* never. **Careful:** jumps before 2012-05-09 are not known,
so the count can be too low up to the middle of 2013. We count these jumps.

### The market

**18. `market_jump_share`.** Jumps of all **other** stocks on days t-29 to t, divided by the number of small stocks of day t.
Jumps of day t itself count, because they are known at the close. Jumps that were dropped or left out count too. *Why:* when
many small stocks shoot up together, they may fall together. *Missing:* t is before trading day 118 (2012-05-09 plus 29
days), when our jump list did not yet cover 30 days.

### Marks

**19. `old_rise`.** 1 if the jump is *late* (rule 26) or *waited* (open decision 44), otherwise 0. *Why:* a buyer on day t comes
long after the rise began. *Missing:* never.

**20. `trade_to_trade`.** 1 if the series on day t is BE or BZ, otherwise 0. *Why:* every purchase there must be taken and
paid for, and the price limit is usually 5% or less. Fewer buyers, narrower limit. *Missing:* never. **Careful:** BZ is visible
only from July 2014 on.

## Fixed before we look

**Near-copies.** On train jumps, without outcomes: two features say nearly the same if their correlation is above 0.9 or below
-0.9, by plain values (Pearson) **or** by ranks (Spearman). Both stay in the file. But only one may stay in a set: **the one that
comes first in the list above.** The other leaves the set and is not replaced. We look at every pair, and the rule applies to
both sets.

**Possible values.** Each feature has a range outside which a value cannot be right, for example 0 to 30 for locked days. These
ranges are in `config/data.yaml`. One value outside stops the run.

**Extreme values.** Far out means more than 3 times the distance between the 25% and 75% points below the one or above the other.
They are counted and shown. They are never removed or changed here.

**Train against tune.** For each feature, the largest distance between the two cumulative curves (Kolmogorov-Smirnov). Above 0.2
we say "clearly different". This changes nothing in the list. It warns us that tune is another kind of market.

**The alarm.** Train only, jumps in the main rates: the AUC of each feature alone, crashed against not crashed. AUC is the chance
that a crashed jump has the higher value; 0.5 is a coin toss. We take the larger of AUC and 1 - AUC. **Above 0.75 we search for
a leak** and write down what we found. The alarm never chooses, drops or changes a feature. We do not run it for trapped. To
show that the alarm can ring, we also feed it one column that does know the future, the return at the end of the window.

## Proofs

1. **Cut.** For every train and tune jump, delete all rows after its day, work out everything again, jump list included, and
   compare all features. No value may change by more than one part in a billion
2. **Nonsense.** For every jump day, put nonsense into every row of the days after it: prices, trades, turnover, series, lists.
   Nothing may change
3. **Later split.** Multiply all adjusted prices of each stock by its own random number, as a later split would. Nothing may
   change
4. **Second method.** Another program, written from this page, without project code and without polars. All values agree
5. **Alarm,** as above
6. **Two builds** give the same files
7. **The file** has no outcome in it, and a guard refuses to load a `future_` column, a date or any unknown column as an input

## Gate

This plan came first; no leak in any check; the second method agrees; no outcome in the feature file; two builds match; nothing
after 2021-12-31 was read; ruff, mypy and pytest pass. The alarm does not decide the gate. A ring without a written
explanation does.

## Guesses

| question | guess |
|---|---|
| jumps with any missing feature | 0% to 5% |
| near-copies | 0 to 3 pairs, most likely `days_since_high` with `fall_from_high` |
| highest AUC of a single feature | 0.58 to 0.70 |
| features that differ clearly between train and tune | 2 to 7, most likely the two market features |
| jumps whose past high comes from a shorter history | 8% to 25% |
