# Phase 3 in simple words

Phase 3 asks one question: **can we trust our list of jumps?** It does not ask what happened after a jump.
That is Phase 4.

## What is a jump?

A small stock jumps when two things are true over 30 trading days, which is about six weeks:

1. its own price rose by 50% or more
2. it beat the typical small stock by 50 percentage points or more

- **Small** means less traded: outside the list of the 500 most traded securities.
- **The typical small stock** is our market line. Take all small stocks, look at what each did over the same 30
  days, and pick the one in the middle. It is there so that a rise of the whole market is not called a jump.
- **Excess return** is the stock's return minus the market line.

## The mistake we found in the market line

Our first rule did it in another order: it took the middle stock of **each day** and then linked 30 of those days.
That sounds the same. It is not. Here is why, with three stocks and three days:

| | day 1 | day 2 | day 3 | all three days |
|---|---|---|---|---|
| stock A | **+10%** | -1% | -1% | +7.8% |
| stock B | -1% | **+10%** | -1% | +7.8% |
| stock C | -1% | -1% | **+10%** | +7.8% |
| middle of the day | -1% | -1% | -1% | linked: **-3.0%** |

Every stock gained 7.8%. But on each day the middle stock lost 1%, so the old line says that the market **fell**
3%. The big rises are never in the middle, so the old line never sees them.

This is what happened in the real data, 2012 to 2021:

- the old line said that small stocks lost 6.1% in 30 days, on average
- the middle stock really gained 0.3%

A jump is "stock minus market". With a market line that is 6 points too low, a stock needs 6 points less to be
called a jump. So the old list had 5,025 jumps, and 1,618 of them had risen less than 50% themselves. The new rule
takes the middle of the 30-day returns, the last column of the table. It gave 3,634 jumps.

**How did we find it?** Not with a test. Both programs agreed, because both followed the same wrong idea. We saw
it when we asked a simple question about the result: if a jump means +50%, why did a third of the jumps rise less?
A test can tell you that the code does what the rule says. Only looking at the result can tell you that the rule
is wrong.

**Is it cheating to change the rule after seeing the jumps?** It can be. So we did four things: the first run is
kept as it is, the reason is written down, the change was in Git before the new run, and no crash or other ending
had been calculated. We did not know if the change would make our final answer look better or worse.

## The second change: the stock must rise itself

Even with the right market line, 418 of the 3,634 jumps had risen less than 50% themselves. How? Look at March 2020.
The middle small stock lost 45% in 30 days. A stock that gained only 10% beat it by 55 points, so the rule called it a
jump. It was a strong stock, but nobody would call it a sharp price rise.

So a jump now needs both: +50% itself, and 50 points more than the market. That gives **3,497 jumps from 1,241
stocks**. With this change the rules are locked as version `1.1.0`. After we see the first outcome, no rule changes,
except as a new version with the old results kept beside it.

## Days we do not trust

A script compared our prices with two other sources (`reports/price_audit.md`). The raw prices are fine. But on 134
days our adjustment for a dividend, a split or another event is wrong or may be wrong. We do not correct them,
because we cannot prove the right number. We keep them on a list, and a jump near such a day stays out of the main
results. The same goes for every demerger, which is when a company splits off a part of itself. Only 5 jumps have such
a day in their 30 days.

## One real jump, step by step

The stock is MOTOGENFIN. The jump day is 2017-12-08, in the train period. The story stops on that day on purpose.
What came later is an outcome, and we have not looked at it.

1. **Was it small 30 trading days earlier?** Yes. On 2017-10-27 it was outside the 500 most traded, closed at
   Rs 31.50, had traded on 58 of the last 60 days and had more than 60 days of history. We check this 30 days
   earlier, because the rise itself can push a stock into the top list.
2. **What did the stock do?** The close went from Rs 31.50 to Rs 54.10. That is 54.10 / 31.50 - 1 = **+71.7%**.
   There was no split, bonus or dividend in between, so no adjustment was needed.
3. **What did the market line do?** Of the stocks that were small on 2017-10-27, 942 traded on 2017-12-08. The
   middle one of them gained **4.0%** over the same 30 days.
4. **What is the excess?** 71.7% - 4.0% = **67.8%** with all decimals. Both numbers, 71.7% and
   67.8%, are above 50%.
5. **Was the day before already a jump?** No. On 2017-12-07 the excess was 32.7%. On 2017-12-08 the stock rose
   20.0% in one day and passed the line. So the jump day is 2017-12-08.
6. **Was there a jump shortly before?** No. After a jump we wait 61 trading days, so that one long rise is not
   counted many times.
7. **Is there a known problem inside the 30 days?** No price break, doubtful day, demerger, rights issue or merger.
8. **Was trading heavy?** By our rule, yes. The middle day of these 30 days had 4.5 times the turnover of the
   middle day of the 60 days before. The rule asks for 3.
9. **Which stocks do we compare it with?** Five other small stocks that did not jump, with a similar price and
   similar trading 30 days earlier.
10. **Which results will it count for?** The date is after July 2014 and the price is Rs 10 or more, so it counts
    for all main results.

You can see this jump in `reports/phase3_rules_1.1.0-rc1/phase3_charts/2017-12-08_MOTOGENFIN.png`. The chart was made
with the version before, which has the same jump. It ends on the jump day.

## How do we know the list is right?

| check | in simple words |
|---|---|
| Second method | A second implementation does the same job with other tools. The same AI wrote both, so it is not an independent check. If both agree, a simple coding slip is unlikely |
| Future test | We throw away every day after the jump day and calculate again. If an answer changes, we were cheating without knowing it |
| Build twice | The same input must give the same files, byte for byte |
| Hunt for false jumps | We look for jumps that may be data errors, and mark them. We remove none |
| Hostile reviewer | Somebody who did not write the code tries to prove it wrong |
| Deliberate mistakes | We break a copy of the code on purpose and see if the tests notice |

None of these can prove that the **prices** are right, or that the **rule** is a good one. All of them start from
the same data and the same rule. That is why the price audit and your look at the charts matter.

## Price limits: a guess that we tested

On most Indian stocks, the price may move only a set amount a day, such as 5% or 20%. If a stock is stuck at
the limit, you may be unable to sell. Our data does not contain the limits. We work them out from the moves.

How do we know if the guess is good? We also try **fake limits**, such as 3% and 7%, which do not exist. The
**luck rate** says how often a fake limit matches for every 100 matches with a real one:

| price of the share | luck rate |
|---|---|
| under Rs 5 | 84.2% |
| Rs 5 to 10 | 11.1% |
| Rs 10 to 20 | 7.2% |
| Rs 20 or more | 3.2% |

At Rs 1, one price step of 5 paise is already 5%. So almost any small move of such a share looks like some limit,
real or fake, and nobody can tell which. That does not mean that 84% of the matches are wrong. It means that a
"locked day" says very little there. So the main trapped results will use only jumps at Rs 10 or more. The cheaper
ones are shown apart. Crashes do not need the limits, so they use every price.

## Jumps that are seen late

121 of the 3,497 jumps were already in a jump on their last trading day before. Why did the rule
not see them then? Because
the stock did not count as small 30 days before that: it cost under Rs 5, was too new, traded on too few
days, or was one of the most traded. When that changed, the rule woke up, and the rise was old. Such a jump is
real, but a buyer on that day
comes late. We mark these jumps, and every main result will be shown with and
without them.

## Why many jumps are not much evidence

Think of 100 houses that lose their roofs. If one storm did it, you learned about one storm, not about 100.
Jumps are the same. They come in waves, when all small stocks are hot. So we count months as well as jumps.

## The sealed test period

Jumps from 2022 on are locked away in a separate file. We may know how many there are, and nothing else. If we
looked at them now, we could tune our work to fit them without noticing, and the final exam would be worthless.
Code refuses to open the file unless somebody asks for it clearly and gives a reason, and every opening is
written to a log.

## Your check of the 10 charts, in 5 steps

1. Open `reports/phase3_manual_check.csv` and the folder `reports/phase3_charts` side by side.
2. Look at one chart. The blue line must start at 100 and end on the jump day. Is the rise a steady climb, or one
   strange step? Read `reason_to_doubt` in the same row.
3. Open the stock on a normal price website, such as a finance portal. Look up the close on `start_date` and
   on `jump_date`. Old names can differ, so search for the company if the symbol is gone.
4. Work out the rise: later close / earlier close - 1. Compare it with `stock_return`. A split, bonus or dividend
   between the two dates explains a difference, unless the website shows adjusted prices.
5. Write `ok`, `wrong` or `not sure` in `my_result`, and what you saw in `my_notes`. Write the website too.
   Please do not read on after the jump day: what happened later belongs to Phase 4.
