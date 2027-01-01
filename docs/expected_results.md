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

## Phase 3 again, with rules version 1.1.0

Written on 2026-12-31, **after the first run with version 1.0.0 and before the first run with version 1.1.0**.

**What we had seen when we wrote this:** the first jump list, all counts of the first report, and one extra
check that already used a market return like the new one. **What we had not seen:** any outcome. No entry,
crash, trapped case, exit or stop has been calculated.

**What was wrong.** The market line of version 1.0.0 ran too low. It linked the middle return of each day. On
average that gave -6.1% per 30 days, while the middle 30-day return of the same kind of stocks was +0.3%. So
1,618 of 5,025 jumps rose less than 50% themselves. It was found after the first run, when we asked why so many
jumps had a stock return under 50%.

**A correction.** The first report said that 0 of 5 warning signs went off. It left one out: fake limits match at
least a third as often as real ones. That sign did go off, with 46.0%. So the right count is **1 of 6**. A
reviewer found this, not us. A test now compares the report with the lists in this file.

(Added after the second review, to be exact: the 6 are the 5 rows of the old table and the missing one. In all, 8
lines had been written before the first run. The other 3, the second method, the future test and enough jumps,
stood only in the gate of that report and were fine. With the 2 new lines there are now 10.)

| question | guess | how sure | reason |
|---|---|---|---|
| Jumps in train and tune | 3,600 to 3,670 | high | **Not a real guess.** The extra check had counted 3,634 with nearly the same rule |
| Jumps in train | 2,300 to 2,700 | medium | Train had two thirds of the old list |
| Jumps in tune | 900 to 1,300 | medium | Small stocks rose in 2020 and 2021, so the new line should take away more there |
| Jumps in test | 1,700 to 2,400 | medium | The old number times 0.72, the change in train and tune |
| Different stocks in train and tune | 1,150 to 1,330 | medium | Fewer jumps, but most stocks have only a few |
| Busiest year | 2020 | low | It was the busiest in the old list. 2014 is the second guess |
| Jumps whose stock rose less than 50% itself | 4% to 12% | low | Only possible when the middle stock fell. March to May 2020 should give many |
| Jumps with heavy activity, at 3 times | 38% to 48% | low | It was 35.8%. The jumps that leave rose less, so they were probably quieter |
| Jumps with at least one match | 97% to 100% | high | It was 99.4%, and the matching rule is the same |
| Jumps since July 2014 under Rs 10 | 4% to 9% | medium | It was about 6% for all years |
| Jumps in the busiest 3 months | 10% to 18% | low | It was 10.0%. Jumps now need larger rises, and these come in waves |

The luck rate of the price limits does not depend on the market rule. Before this version was run, it was
measured by price, on train and tune only: under Rs 5 **84.2%**, Rs 5 to 10 **11.1%**, Rs 10 to 20 **7.2%**, Rs 20
or more **3.2%**. Rs 10 to 20 is not above 10%, so the owner's limit of Rs 10 stays.

## What would make us distrust the new jump list

All reasons above still hold. Two are new:

- More than 20% of the jumps rose less than 50% themselves.
- The old rule, worked out again, does not give the list of the first run.

## Phase 3 a last time, with rules version 1.1.0-rc2

Written on 2026-12-31, **after the runs with 1.0.0 and 1.1.0-rc1, and before the first run with 1.1.0-rc2**.

**What we had seen when we wrote this:** both older jump lists and all their counts, and the results of a price check
that another program had made. We knew that 418 of the 3,634 jumps of rc1 had risen less than 50% themselves, so
3,216 had risen enough. We knew that 3 jumps had an adjusted demerger inside their 30 days. **What we had not seen:**
the new list, and any outcome. No entry, crash, trapped case, exit or stop has been calculated.

**What the three changes should do.** The own return can only make it harder to be in a jump. So most of the 418
leave. Some of these stocks go on rising and reach 50% a few days later, so they join on another day. The doubtful
days and the demergers change no jump. They only move a few jumps out of the main results.

| question | guess | how sure | reason |
|---|---|---|---|
| Jumps in train and tune | 3,280 to 3,450 | medium | 3,216, plus some that reach 50% some days later |
| Jumps in train | 2,230 to 2,370 | medium | 2,205 of the old ones had risen enough |
| Jumps in tune | 1,020 to 1,100 | medium | 1,011 of the old ones had risen enough |
| Jumps in test | 1,850 to 2,050 | low | The old number less 3% to 12%, as in train and tune |
| Different stocks in train and tune | 1,190 to 1,250 | medium | It was 1,256. Most stocks that lose a jump have another |
| Busiest year | 2020 | medium | It loses about 60 jumps, but should stay ahead of 2014 |
| Jumps with heavy activity, at 3 times | 41% to 47% | medium | It was 42.4%. The jumps that leave rose less, so they were probably quieter |
| Jumps with at least one match | 98% to 100% | high | It was 99.4%, and the matching rule is the same |
| Jumps since July 2014 under Rs 10 | 4% to 7% | medium | It was 5.2% |
| Jumps in the busiest 3 months | 6% to 9% | low | It was 7.7%. April 2020 was one of them and loses many |
| Jumps that are seen late | 3% to 5% | medium | It was 3.7% |
| Jumps with a doubtful day in their 30 days | 1 to 8 jumps | low | 67 of these days lie before 2022, and jumps are rare |
| Jumps with a demerger in their 30 days | 2 to 5 jumps | medium | It was 3 |

## What would make us distrust the last jump list

All reasons above still hold. Three are new:

- Any jump of the last list rose less than 50% itself.
- The list of version 1.1.0-rc1, worked out again, does not give the list of its first run.
- More than 5% of the jumps have a doubtful day or a demerger inside their 30 days.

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
| with corporate actions | jumps with a demerger, a rights issue or a merger are put back |
| with demergers | only jumps with a demerger are put back |
| with price breaks | jumps with a price break or a doubtful day are put back |
| with all excluded | jumps left out for either reason are put back |
| without late jumps | jumps that are seen late are also left out (rule 26) |
| without cheap locked days | jumps that are heavy only through cheap locked days are also left out (rule 26) |
| stopped counts as crash | every stopped stock counts as a crash, with and without mass stops |
| trapped with weekly stocks | weekly-trading windows are put back |
| trapped without silent windows | the literal reading of the weekly rule |
| trapped before July 2014, and under Rs 10 | shown apart, never mixed with the main trapped rate |

## Results

The jump list has been counted. Guesses and results stand side by side in `reports/phase3_jumps.md`.

What happened after the jumps has been measured for 2012 to 2021, in Phase 4. The guesses on this page were not changed.
The guesses for new questions are in `analysis_plan_phase4.md`. Guesses and results stand side by side in part 9 of
`reports/phase4_outcomes.md`.
