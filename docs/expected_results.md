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

We cannot claim that jumps *cause* crashes, or that jumps are riskier than other small stocks, because
there is no comparison group yet. See decision 3 in `docs/open_decisions.md`.

## What we will always report

- All counts: jumps found, dropped at a period end, not enterable, incomplete, excluded for each reason,
  and in the rates.
- Every rate with its number of jumps. With fewer than 30 jumps we will say it is too few to judge.
- Train and tune first. The test period is opened once, after everything else is fixed.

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
| stopped counts as crash | every stopped stock counts as a crash |
| trapped with weekly stocks | weekly-trading windows are put back |
| trapped without silent windows | the literal reading of the weekly rule |

## Results

Not measured yet: [X].
