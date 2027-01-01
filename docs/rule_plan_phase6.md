# Phase 6: the plan for the simple rule

Written on 2027-01-01, with rules version `1.1.0` and the 20 features of Phase 5. When this was committed, **no rule had been
worked out or scored**, and no check of Phase 5B had been run. This page is not changed after the first real run.

**Goal.** A rule that a person can use. Machine learning must beat it later. It measures the risk for a buyer after a sharp rise.
It never says that a stock was manipulated. The gate is correctness, not a good score. A weak rule is a valid result.

## What we had already seen

None of this is a blind choice. For train and tune, Phase 4 showed the endings by price, rise and activity. For train, Phase 5
showed how well each feature alone separates crashes (its "alarm", 0.5 is a coin toss).

| fact | what we had seen |
|---|---|
| share price | crash rate 21% under Rs 10, falling to 5% at Rs 100 and more. Alarm 0.66, the highest |
| swings before the rise | jump stocks swing more. Alarm 0.64 |
| normal trading against the market | alarm 0.61, thin trading is worse |
| size of the rise | 15.2% crashed with an excess return of 75% and more, 9.8% in all jumps. Alarm 0.59 |
| turnover multiple | heavy activity: no clear difference. Alarm 0.53 |
| upper-locked days | trapped cases by locked days were seen. Alarm for crashes 0.52 |

So the scores on train are flattering, and tune is not new either. **Only the years from 2022 on are a real test.** We also saw
that `price_vs_past_high` had an alarm of 0.60. It is not used: one can argue both ways whether a high price against the past is
good or bad, so there is no reason that gives a direction.

## The candidates for a crash

| | rule | the riskier side |
|---|---|---|
| **R0** | everybody has the same risk | none |
| **R1** | share price only, in 5 groups | the cheaper, the riskier |
| **R2** | 9 boxes: 3 groups of `own_return` x 3 groups of `turnover_multiple` | the crash rate of the box in the learning years |
| **R3** | a points card: one point for each yes | more points |

**R3 has four yes-or-no facts,** one for each reason why a price could fall by 40%. Each counts 1 point, because we have no reason
outside the data to weigh one more.

1. **Cheap share:** `raw_price` is low. Cheap shares draw people who hope for a quick gain, and one price step is a big move
2. **Wild before:** `swing_before` is high. A stock that always swings falls 40% more easily
3. **Thinly traded:** `turnover_vs_market` is low. Where little is traded, selling moves the price
4. **Big rise:** `own_return` is high. The further a price ran, the more it can give back

Not used, and why: the two market features (Phase 5 showed, without outcomes, that they differ most between train and tune, and
they name the day), locked days (they speak of being stuck, so they are in the trapped card), and the shape features (no clear
direction). Less than five facts is on purpose.

**How a person gets the facts.** Price and rise: two looks at a price table. Turnover multiple: the middle of 30 daily turnovers
and of 60. The swings need 60 daily moves and a calculator or a spreadsheet, and "thinly traded" needs the middle turnover of
all small stocks. So R3 is harder to use than R1. This counts when we choose.

**Trapped, one rough card** with two facts, 1 point each, judged in the same way. With 100 trapped cases in train it carries a
warning wherever it is shown:

1. **Locked up:** at least 1 upper-locked day in the rise. A one-sided market can turn, and it hints at a narrow limit
2. **Thinly traded:** `turnover_vs_market` is low. Buyers can vanish

The line of 1 day is fixed by reasoning. Phase 4 had shown trapped rates by locked days.

## Cut points

They come from the features of the learning years only, never from outcomes, and are then rounded.

- R1: the 20%, 40%, 60% and 80% points of `raw_price`. R2: the one-third and two-thirds points of both features. R3 and the
  trapped card: the one-third point for "low", the two-thirds point for "high"
- A point at share q lies at place q x (n - 1) of the sorted values, with a straight line between two places
- **Rounding.** Price, turnover multiple and turnover against the market go to the nearest of 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8 and
  ten times or a tenth of these and so on, nearest by ratio. The rise goes to the nearest 5 points of percent, the swing to the
  nearest half point
- Two equal cut points become one. "Under X" is strictly under. "X or more" includes X. Equal within one part in a billion
  counts as equal
- R2 only: a box with fewer than 20 learning jumps gets the crash rate of all learning jumps
- A jump without one of the facts gets no score. In the data of Phase 5 none of these facts is ever missing

## How we judge

**Walking forward.** For each test year 2015, 2016, 2017, 2018 and 2019: learn on all earlier train jumps, score the jumps of the
test year. An outcome window ends at most 65 trading days after the jump (5 to get in, 60 to hold). So a learning jump counts only
if its day plus 65 lies before the first trading day of the test year. Test years are whole years, so no quarter is ever on both
sides. Crash: all jumps in the main rates. Trapped: main group without weekly windows, which starts in July 2014.

**Main score: the share of all crashes found among the riskiest 20% of jumps.** 20% is what luck gives.

- Inside each test year the jumps are put in order of risk, and the riskiest 20% of that year are taken. Then the crashes found in
  the five years are added and divided by all crashes of the five years
- **Ties are split fairly.** If a group of equal risk lies across the line, we take the same share of its crashes as of its jumps.
  20% of the jumps need not be a whole number

Also shown: AUC (pairs inside the same test year only; ties count half), average precision (each level of risk is one step; the
years weighted by their crashes), and the crash rate in the low, medium and high group with counts.

**Low, medium, high.** In the learning years, take whole levels of risk. *High*: from the riskiest level down, at least one, as long
as the next level brings the share of jumps closer to 20%. *Low*: from the safest level up, as long as it brings the share closer
to 40%, but never a level of *high*. *Medium*: the rest. R0 has one group.

**Ranges.** 95%, by drawing whole quarters of the test years, 10,000 times, seed 20270101, and putting the drawn jumps in order
again each time. The difference between two rules uses the same draws.

## Choosing one rule

On train only. Take the candidate with the best main score. If a simpler one is within 2 points of the best (exactly 2 counts),
take the simplest such one. The order from simple to hard is R0, R1, R2, R3.

**We say that no rule works** if R0 is chosen, or if the 95% range of the chosen rule reaches down to 20%. Then Phase 7 has only
luck to beat, and we say so.

The chosen rule then learns its cut points and groups once more on all of train. That is **rule-v1**. It is saved in
`config/rule_v1.json`, committed and tagged `rule-v1`. The trapped card is frozen in the same file.

## The one look at tune

Only after rule-v1 is committed. The command refuses to open tune if the file is not in Git or is not what train gives today. It
writes down commit and time of the look. Nothing may change afterwards, and a later run must give the same numbers.

- The same main score, AUC, average precision and groups, with the year as the unit of order as above, for rule-v1, the trapped card
  and, for information only, the candidates that were not chosen
- The same **without Covid windows:** without jumps for which any of the days t+1 to t+65 lies in 2020-02-01 to 2020-04-30. This
  uses the longest possible window, because the real one is known only later
- Tune has 7 quarters, so its range is rough. We say **"it held up"** if the main score of rule-v1 is above 20% and the high group
  has a higher crash rate than the low group, both with and without Covid windows. Otherwise **"it did not hold up"**. With
  fewer than 30 crashes we add that there are too few to judge

## Proofs

1. **Shuffled outcomes.** Outcomes are shuffled among the jumps of the same quarter, in all of train, 1,000 times, and everything is
   learned and scored again. The average main score of every candidate must lie between 17% and 23%. It need not be exactly 20%,
   because shuffling inside a quarter keeps the differences between quarters. We also show how often a shuffle does as well as the
   real outcomes
2. **Second implementation** from this page, without project code. It gets plain rows from the same door. Every score, cut point,
   group and choice agrees, 0 differences
3. **Two builds** give the same files
4. **Leave out each year** from 2012 to 2019 completely, from learning and testing. Does the choice change?
5. **One new jump** can be scored from its facts alone, and gets the same answer as in the list
6. A fresh reviewer, and at least 30 deliberate mistakes in a copy of the code

**Gate.** The plan came first; shuffles pass; 0 differences; two builds match; rule-v1 was frozen before tune was opened; features,
labels and rules unchanged; nothing after 2021-12-31 was read; ruff, mypy and pytest pass.

## Guesses

| question | guess |
|---|---|
| main score of R1 on train | 30% to 42% |
| main score of R2 on train | 18% to 28% |
| main score of R3 on train | 32% to 45% |
| the chosen rule | R1 or R3 |
| main score of rule-v1 on tune | 25% to 45% |
| crash rate of the high group on train | 15% to 25% |
| main score of the trapped card on train | 25% to 45% |
