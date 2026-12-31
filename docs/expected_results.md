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
