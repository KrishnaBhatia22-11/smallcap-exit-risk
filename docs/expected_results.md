# Expected results

Written on 2026-12-31, **before any rule was run on real data**. No jump, crash or trapped case has
been counted. The numbers below are guesses. They are written down so that we cannot change our story
later.

## What we expect

| question | guess | how sure |
|---|---|---|
| Crash rate, main version | 5% to 20% of jumps | low |
| Trapped rate, main version | 2% to 15% of jumps | low |
| Exit gap for those who decide to sell | mostly small, with a few very bad cases | medium |
| Jumps that cannot be entered | under 10% | low |
| Stocks that stop trading inside the window | under 3% | medium |

We also expect:

1. Trapped cases are more common among jumps that crash than among those that do not.
2. Crash rates differ a lot between periods, because small stocks rise and fall together.
3. A lower jump threshold gives more jumps, and a bigger crash fall gives fewer crashes. The second is
   true by definition, so it proves nothing.

## What would prove us wrong

- **"Crashes after jumps are common"** is wrong if the main crash rate is under 5%.
- **"Holders can get trapped"** is wrong if the main trapped rate is under 2%, with and without weekly
  stocks.
- **"Trapped cases go with crashes"** is wrong if the trapped rate is the same or lower among jumps that
  crash.
- **The study is not reliable** if the main answer changes direction when excluded jumps are put back, or
  if it holds in only one of the three periods.

We cannot claim that jumps *cause* crashes. The comparison group can only show whether crashes are more
common after jumps than for similar stocks.

## What we will always report

- All counts: jumps found, dropped at a period end, not enterable, incomplete, excluded for each reason,
  and in the rates.
- Every rate with its number of jumps. With fewer than 30 jumps we will say it is too few to judge.
- Train and tune first. The test period is opened once, after everything else is fixed.

## Comparison group: what we expect

Written on 2026-12-31, before any match was made on real data.

| question | guess | how sure |
|---|---|---|
| Jumps with at least one match | 80% to 98% | low |
| Crash rate of the matches | 2% to 8%, below the rate of the jumps | medium |
| Trapped rate of the matches | below the rate of the jumps | medium |

- **"Jumps are riskier than similar stocks"** is wrong if the jump rate is the same as or below the rate
  of the matches.
- We will not call a difference real if it changes direction between train and tune, or if fewer than 30
  jumps are compared.
- If many jumps have no match, the answer covers only the others. We will say how many are missing.
- One reason to doubt a difference in advance: stocks that jump move more anyway. Matching on turnover and
  price does not remove that.

## Pump-and-dump-like pattern: what we expect

| question | guess | how sure |
|---|---|---|
| Jumps with heavy activity, at 3 times | 40% to 75% | low |
| Jumps with the pattern | 5% to 20% | low |
| Bad endings after heavy activity against without | higher after heavy activity | low |

- 2 times must give at least as many heavy jumps as 3 times, and 5 times at most as many. That is true by
  definition, so it proves nothing.
- **"Heavy activity goes with bad endings"** is wrong if the rate is the same or lower after heavy
  activity.
- Whatever the numbers show, we will not say that any stock was manipulated.

## Phase 3, the jump list: what we expect

Written on 2026-12-31, **before the jump rule was run on real data**. The limits below are in
`config/data.yaml` under `jumps`, so the report compares them with the results by itself.

| question | guess | how sure | reason |
|---|---|---|---|
| Jumps in train, 2012 to 2019 | 1,200 to 4,000 | low | About 1,000 small stocks a day. If one in four jumps in a normal year, 7 usable years give about 1,800 |
| Jumps in tune, 2020 to 2021 | 500 to 2,000 | low | Only about 15 usable months, but small stocks rose a lot after the fall of March 2020 |
| Jumps in test, 2022 on | 1,200 to 5,000 | low | About 4 and a half years, with a strong 2023 and early 2024. Only the count will be shown |
| Different stocks in train and tune | 800 to 1,700 | low | There are 3,182 companies, but many never count as small for long enough |
| Busiest year | 2021 | low | The whole market of small stocks was rising. 2014 is the second guess |
| Jumps with heavy activity, at 3 times | 40% to 75% | low | The same guess as in Phase 2b |
| Jumps with at least one match | 80% to 98% | low | The same guess as in Phase 2b. Very cheap or very quiet stocks may have none |
| One-price days that match a real limit | 50% to 90% | medium | If all trades are at one price and the price moved, a limit is the most likely reason. Stocks with a single trade a day are the other reason |
| Matches that are only luck | 5% to 25% | low | At low prices Rs 0.05 is a big step, so fake limits will match there too |

**How well worked-out limits will hold up.** We expect "usable with care": good at normal prices, poor under
Rs 10.

The market takes part in the rule: the excess return is measured against the typical small stock. So a
rise of the whole market should not create jumps by itself. But in hot markets, single stocks also move
apart more. So we still expect jumps to come in waves.

## What would make us distrust the jump list

- The second method finds other jumps, and we cannot explain why.
- Any answer changes when later days are cut off.
- More than 10% of the jumps have a price break, a rights issue, an unadjusted demerger or a merger inside
  their 30 days.
- For more than 20% of the jumps, one single day gave 80% or more of the rise.
- More than 10% of the jumps come after 10 or more days without a trade.
- The busiest 3 months hold more than 40% of the jumps, or the 10 most frequent stocks more than 10%.
- Fake limits match at least a third as often as real ones. Then locked days would be mostly noise.
- There are fewer than 300 train and tune jumps, or they come from fewer than 150 stocks.

If one of these is true, we say so. We do not change a rule because of it.

## Sensitivity runs

All seven will be reported, whatever they show.

| run | jump | crash fall | window |
|---|---|---|---|
| base | 0.50 | 0.40 | 60 |
| jump 0.4 | 0.40 | 0.40 | 60 |
| jump 0.75 | 0.75 | 0.40 | 60 |
| crash 0.3 | 0.50 | 0.30 | 60 |
| crash 0.5 | 0.50 | 0.50 | 60 |
| window 30 | 0.50 | 0.40 | 30 |
| window 90 | 0.50 | 0.40 | 90 |

## Versions of the base run

| version | what changes |
|---|---|
| main | corporate-action and price-break exclusions apply |
| with corporate actions | jumps with an unadjusted demerger, a rights issue or a merger are put back |
| with price breaks | jumps with an unexplained price break are put back |
| with all excluded | jumps left out for either reason are put back |
| without any demerger | jumps with an adjusted demerger are also left out |
| stopped counts as crash | every stopped stock counts as a crash, with and without mass stops |
| trapped with weekly stocks | weekly-trading windows are put back |
| trapped without silent windows | the literal reading of the weekly rule |
| trapped before July 2014 | the early jumps, never mixed with the main trapped rate |

## Results

Not measured yet: [X].
