# Phase 4 in simple words

Phase 3 found the jumps. Phase 4 asks: **what happened after them?** All numbers come from
`reports/phase4_outcomes.md`. They cover 2012 to 2021. The years from 2022 on are still sealed.

## The idea in one minute

Imagine 100 stocks that shot up, and for each of them up to five similar stocks that did not. "Similar" means: the
same day, nearly the same price and nearly the same amount traded. We wait 60 trading days, which is about three
months, and count how many fell by 40% or more in each group.

- After a jump: about 10 of 100
- Similar stocks without a jump: about 4 of 100

So a big fall was about twice as common after a jump. But 90 of 100 jumps did **not** end in such a fall.

## Words you need

| word | meaning |
|---|---|
| **entry** | the first day after the jump on which somebody could really buy. We count from its closing price |
| **crash** | a close 40% or more below entry, within 60 trading days |
| **price limit** | the exchange stops a stock from moving more than, say, 5% on one day |
| **locked** | the price sits at the limit all day. At the lower limit everybody wants to sell and nobody buys |
| **blocked day** | a day on which a holder could not sell: locked at the lower limit, or no trade at all |
| **trapped** | 3 or more blocked days in a row, and at least one of them was locked at the lower limit |
| **exit gap** | you decide to sell after a fall of 10%. The gap is how much more the price fell before you could sell |
| **match** | a similar stock that did not jump |
| **95% range** | if history had played out a little differently, the answer would mostly land in this range |
| **point** | the difference between two percentages. From 4% to 10% is 6 points |

## A real crash, step by step: INDBANK, 2018

This is one of the 20 cases that were drawn by lot. The chart is `reports/phase4_cases/2018-01-23_INDBANK.png`.

1. **The jump.** The close went from 20.80 on 2017-12-11 to 33.55 on 2018-01-23. That is +61.3%. The middle small
   stock gained 5.0% in the same days, so INDBANK beat it by 56.3 points. Both numbers are over 50: a jump.
2. **Entry.** On the next day, 2018-01-24, the stock traded normally. Entry is its close, **34.30**.
3. **The lines.** The crash line is 40% lower: 34.30 x 0.60 = **20.58**. The sell line is 10% lower: 34.30 x 0.90 =
   **30.87**.
4. **The holder decides to sell.** On 2018-01-31 the close was 30.70. That is under 30.87.
5. **The holder sells** one day later at 30.10. The exit gap is 30.10 / 30.70 - 1 = **-2.0%**. The whole loss is 12.2%.
6. **The crash.** On 2018-03-08, trading day 28 after entry, the close was 19.95. That is under 20.58: **a crash**.
7. **Trapped?** No. There was never a run of 3 blocked days.

So this stock crashed, but a holder who acted at -10% could get out easily. The crash only hit those who stayed.

## A real trapped case, step by step: KEMROCK, 2014

Also drawn by lot. The chart is `reports/phase4_cases/2014-08-27_KEMROCK.png`.

1. **The jump.** From 31.05 on 2014-07-14 to 47.90 on 2014-08-27: +54.3%, and 52.0 points better than the market.
2. **Entry** on 2014-08-28 at **50.25**. The sell line is 45.23 and the crash line 30.15.
3. **It went on rising,** to 67.25 on 2014-09-08. That is 34% over entry.
4. **The first trap.** On 2014-09-10 the stock fell 5% and had only one price all day: locked. The same happened on the
   11th, 12th and 15th. After the third such day we call the holder **trapped**. Look at the price, though: 54.90 on the
   12th. That is still **above** entry. Trapped means "could not sell". It does not always mean a loss.
5. **The second trap.** From 2014-09-17 to 2014-09-25 the stock was locked again, 7 trading days in a row.
6. **The holder decides to sell** on 2014-09-18, when the close was 44.80, under 45.23. Nobody was buying.
7. **The holder can sell** on 2014-09-26 at 36.50. The exit gap is 36.50 / 44.80 - 1 = **-18.5%**. The plan was to lose
   10%. The real loss was 27.4%.
8. **Crash?** No. The close never reached 30.15 within the 60 days.

So this stock never "crashed" by our rule, and still hurt more than the plan allowed. That is why we measure both.

Neither story says that anybody did something wrong. Prices alone cannot show that.

## Why compare with similar stocks?

"10% crashed" sounds bad, but small stocks crash anyway. Without the matches nobody could say if 10% is a lot.

## Why is the range so wide?

There are 3,426 jumps, but they come in waves. When the whole market falls, many jumps crash in the same weeks. That is
one event, not hundreds. So we draw whole **quarters** of the calendar again and again, and see how much the answer
moves.

## The weak point that we found

Our planned check said: "compare only with stocks that were just as jumpy **before** the rise". The difference stayed.
Then a reviewer pointed out that jump stocks are also much jumpier **during** the rise. With matches that were as
jumpy in those days too, the difference gets smaller: about 4 points, not 5. So part of it goes with how wild these
stocks already were. This came after we had seen the results, so it stands in a separate part called "Added later".

## The winners

About 4 of 10 jumps stood more than 5% **higher** after 60 days. The largest rise took a price to almost ten times its
entry. The middle jump lost about 3%. So a jump is not a sure loss. Big losses are just more common.

## What we may say, and what we may not

| fine | not fine |
|---|---|
| "Crashes were about twice as common after jumps as in similar stocks" | "Jumps cause crashes" |
| "Runs of blocked days were more common after jumps" | "You will be trapped" |
| "This describes 2012 to 2021" | "This stock will crash" |
| "The prices look pump-and-dump-like" | "This stock was manipulated" |

## Your job: look at some of the 20 charts

Open `reports/phase4_manual_check.csv` and a chart from `reports/phase4_cases/`.

1. Is the black dot, entry, on the first day after the jump that is not a green triangle or a cross?
2. Does the blue line touch the lower dashed line, the crash line, within 60 trading days after entry? Then it is a
   crash.
3. Are there 3 or more blocked days in a row, with at least one red triangle? Then the holder is trapped.
4. Is the white square on the first close under the sell line, and the white diamond on the next day that is not
   blocked?
5. Write what you think in the `my_` columns.

Claude compared all 20 with the rules. You have not looked at them yet, and no file says that you did.
