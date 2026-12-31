# Phase 3 in simple words

Phase 3 asks one question: **can we trust our list of jumps?** It does not ask what happened after a jump.
That is Phase 4.

## What is a jump?

A small stock jumps when it beats the typical small stock by 50 percentage points or more in 30 trading days.
That is about six weeks.

- **Small** means less traded: outside the list of the 500 most traded securities.
- **The typical small stock** is the market line. It is there so that a rise of the whole market is not called
  a jump.
- **Excess return** is the stock's return minus the market line.

## One real jump, step by step

The stock is RAMKY. The jump day is 2017-10-05, in the train period. The story stops on that day on purpose.
What came later is an outcome, and we have not looked at it.

1. **Was it small 30 trading days earlier?** Yes. On 2017-08-22 it was outside the 500 most traded, closed at
   Rs 80.05 and had more than 60 days of history. We check this 30 days earlier, because the rise itself can
   push a stock into the top list.
2. **What did the stock do?** The adjusted close went from 79.80 to 128.65. That is
   128.65 / 79.80 - 1 = **+61.2%**. Adjusted means that splits, bonuses and dividends do not look like price
   moves.
3. **What did the market line do?** Over the same 30 days: **-3.9%**.
4. **What is the excess?** 61.2% - (-3.9%) = **+65.1%**. This is above 50%.
5. **Was the day before already a jump?** No. On 2017-10-04 the excess was 38.0%. On 2017-10-05 the stock rose
   18.7% in one day and passed the line. So the jump day is 2017-10-05.
6. **Was there a jump shortly before?** No. After a jump we wait 61 trading days, so that one long rise is not
   counted many times.
7. **Is there a known problem inside the 30 days?** No price break, rights issue, unadjusted demerger or merger.
8. **Was trading heavy?** By our rule, no. The rule compares the middle day of the 30 days with the middle day
   of the 60 days before. That gives 1.1 times, and the rule asks for 3. Trading was huge on the last day, but
   one day does not move the middle. This is a good example of what the rule can miss.
9. **Which stocks do we compare it with?** Five other small stocks that did not jump, with a similar price and
   similar trading 30 days earlier.

You can see this jump in `reports/phase3_charts/2017-10-05_RAMKY.png`. The chart ends on the jump day.

## How do we know the list is right?

| check | in simple words |
|---|---|
| Second method | A second program does the same job with other tools. If both agree, a simple coding slip is unlikely |
| Future test | We throw away every day after the jump day and calculate again. If an answer changes, we were cheating without knowing it |
| Build twice | The same input must give the same files, byte for byte |
| Hunt for false jumps | We look for jumps that may be data errors, and mark them. We remove none |
| Hostile reviewer | Somebody who did not write the code tries to prove it wrong |
| Deliberate mistakes | We break a copy of the code on purpose and see if the tests notice |

None of these can prove that the **prices** are right. All of them start from the same data. That is why your
own price check matters.

## Price limits: a guess that we tested

On most Indian stocks, the price may move only a set amount a day, such as 5% or 20%. If a stock is stuck at
the limit, you may be unable to sell. Our data does not contain the limits. We work them out from the moves.

How do we know if the guess is good? We also try **fake limits**, such as 3% and 7%, which do not exist. Every
match with a fake limit is luck. If fake limits match nearly as often as real ones, our guess is worth little.

- For shares above Rs 10 the fake limits match rarely. The guess is good there.
- For very cheap shares almost everything matches. At Rs 1, one price step of 5 paise is already 5%. There,
  a "locked day" says very little.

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
