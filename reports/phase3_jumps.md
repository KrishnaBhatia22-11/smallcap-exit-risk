# Phase 3: can we trust the list of jumps?

Made by `uv run exitrisk jumps` with rules version 1.1.0. Code commit `c37ab2e1b971646a229046e7fdadb827b03d577b`. The first run with this version used commit `c37ab2e1b971646a229046e7fdadb827b03d577b` and started at 2026-12-31T18:09:29+00:00. The rules were changed after the first jump counts had been seen, and before any outcome was calculated.

## Summary

**Automatic checks: all passed.** The owner still has to look at the charts.

1. The rules, version 1.1.0, find **3,497 jumps from 1,241 different stocks** in train and tune, 2012 to 2021. The test period holds 1,988 more. They are sealed, and only their number is shown.
2. **The jump rule was changed twice after jumps had been counted, and before any outcome was known.** Version 1.0.0 found 5,025 jumps, because its market line ran too low: -6.1% per 30 days on average, against 0.3% now. Version 1.1.0-rc1 found 3,634, but 418 of them rose less than 50% themselves. Now a stock must also rise that much itself. 3,197 jumps of 1.1.0-rc1 stayed on the same day, 437 left and 300 joined.
3. **A second program**, written separately, finds 3,868 jumps, with the dropped ones. Our list has 3,868. Only in ours: 0. Only in the second: 0.
4. **No look into the future.** We cut the data after 360 days and worked out 200 jumps and 200 ordinary stock-days again. 0 answers changed.
5. **Worked-out price limits: weak** for all prices together. For every 100 one-price days that match a real limit, 46 match a fake one. From Rs 10 up the rate is 4.5%. So main trapped results use jumps from Rs 10 up, and we never show one trapped rate for all prices together.
6. **Doubtful jumps.** 9 jumps have a problem inside their 30 days and will stay out of the main rates. 5 of them have a doubtful day or a demerger there. 121 jumps are seen late: the stock was already in a jump on its last traded day before. 3,149 jumps carry no doubt mark. That does not prove that they are right.
7. **Not as much evidence as it looks.** The jumps lie in 107 different months, and the busiest 3 hold 8.1% of them. Jumps of one month can share one cause, so they may not be separate pieces of evidence.
8. **Warning signs written in advance: 1 of 13 went off.** Fake limits match at least a third as often as real ones. Then locked days would be mostly noise.

We found out nothing about what happened after a jump. That is Phase 4.

## Our guesses against the results

**Guesses for this version**, written before the first run of its release candidate 1.1.0-rc2:

| question | our guess | found | guess was |
|---|---|---|---|
| jumps in train | 2,230 to 2,370 | 2,414 | too low |
| jumps in tune | 1,020 to 1,100 | 1,083 | right |
| jumps in test | 1,850 to 2,050 | 1,988 | right |
| different stocks in train and tune | 1,190 to 1,250 | 1,241 | right |
| busiest year of train and tune | 2020 | 2020 | right |
| heavy activity at 3 times | 41.0% to 47.0% | 43.3% | right |
| jumps with at least one match | 98.0% to 100.0% | 99.4% | right |
| jumps in train and tune | 3,280 to 3,450 | 3,497 | too low |
| jumps since 2014-07-01 under Rs 10 | 4.0% to 7.0% | 4.8% | right |
| jumps in the busiest months | 6.0% to 9.0% | 8.1% | right |
| jumps that are seen late | 3.0% to 5.0% | 3.5% | right |
| jumps with a doubtful day in their 30 days | 1 to 8 | 2 | right |
| jumps with a demerger in their 30 days | 2 to 5 | 3 | right |

**Guesses for version 1.1.0-rc1**, against the results of today. The one for train and tune together was not a real guess: an extra check had already counted 3,634.

| question | our guess | found | guess was |
|---|---|---|---|
| jumps in train | 2,300 to 2,700 | 2,414 | right |
| jumps in tune | 900 to 1,300 | 1,083 | right |
| jumps in test | 1,700 to 2,400 | 1,988 | right |
| different stocks in train and tune | 1,150 to 1,330 | 1,241 | right |
| busiest year of train and tune | 2020 | 2020 | right |
| heavy activity at 3 times | 38.0% to 48.0% | 43.3% | right |
| jumps with at least one match | 97.0% to 100.0% | 99.4% | right |
| jumps in train and tune | 3,600 to 3,670 | 3,497 | too high |
| jumps whose stock rose less than 50% itself | 4.0% to 12.0% | 0.0% | too high |
| jumps since 2014-07-01 under Rs 10 | 4.0% to 9.0% | 4.8% | right |
| jumps in the busiest months | 10.0% to 18.0% | 8.1% | too high |

**The first guesses**, written before any jump had been counted. They were made for version 1.0.0:

| question | our guess | found | guess was |
|---|---|---|---|
| jumps in train | 1,200 to 4,000 | 2,414 | right |
| jumps in tune | 500 to 2,000 | 1,083 | right |
| jumps in test | 1,200 to 5,000 | 1,988 | right |
| different stocks in train and tune | 800 to 1,700 | 1,241 | right |
| busiest year of train and tune | 2021 | 2020 | too high |
| heavy activity at 3 times | 40.0% to 75.0% | 43.3% | right |
| jumps with at least one match | 80.0% to 98.0% | 99.4% | too low |
| one-price days that match a limit | 50.0% to 90.0% | 79.3% | right |
| luck rate of the price limits | 5.0% to 25.0% | 46.0% | too low |

## Gate

- yes: at least 300 train and tune jumps: 3,497
- yes: from at least 150 stocks: 1,241
- yes: at least 5 years with 10 or more jumps: 10
- yes: the second method agrees
- yes: the future test passes
- yes: two builds are identical
- yes: no code for outcomes was loaded

## Warning signs

The last three were written before the first run of 1.1.0-rc2, the two before them before the first run of 1.1.0-rc1, and all others before the very first run.

| warning sign, as written in advance | found | result |
|---|---|---|
| The second method finds other jumps, and we cannot explain why. | 0 other jumps | fine |
| Any answer changes when later days are cut off. | 0 answers changed | fine |
| More than 10% of the jumps have a price break, a rights issue, an unadjusted demerger or a merger inside their 30 days. | 0.3% | fine |
| For more than 20% of the jumps, one single day gave 80% or more of the rise. | 0.1% | fine |
| More than 10% of the jumps come after 10 or more days without a trade. | 0.3% | fine |
| The busiest 3 months hold more than 40% of the jumps, or the 10 most frequent stocks more than 10%. | 8.1% in the 3 months | fine |
| The busiest 3 months hold more than 40% of the jumps, or the 10 most frequent stocks more than 10%. | 2.9% from the 10 stocks | fine |
| Fake limits match at least a third as often as real ones. Then locked days would be mostly noise. | 46.0% | **WARNING** |
| There are fewer than 300 train and tune jumps, or they come from fewer than 150 stocks. | 3,497 jumps | fine |
| There are fewer than 300 train and tune jumps, or they come from fewer than 150 stocks. | 1,241 stocks | fine |
| More than 20% of the jumps rose less than 50% themselves. | 0.0% | fine |
| The old rule, worked out again, does not give the list of the first run. | the same list | fine |
| Any jump of the last list rose less than 50% itself. | 0 jumps | fine |
| The list of version 1.1.0-rc1, worked out again, does not give the list of its first run. | the same list | fine |
| More than 5% of the jumps have a doubtful day or a demerger inside their 30 days. | 0.1% | fine |

The line about a price break, a rights issue, an unadjusted demerger or a merger was written when an adjusted demerger did not count as a problem. It counts now, so the share holds adjusted ones too.

## The three versions side by side

- **1.0.0** linked the middle one-day return of each day over 30 days. This market line gave -6.1% per 30 days on average
- **1.1.0-rc1** takes the middle 30-day return itself: 0.3% on the same 2,390 days. The first line was the lower one on 100.0% of them
- **1.1.0** has the same market line, and a stock must also rise 50% itself

Is each old list, worked out again, exactly the list of its first run? 1.0.0: **yes**, 1.1.0-rc1: **yes**.

| count | train | tune | train and tune |
|---|---|---|---|
| 1.0.0 jumps | 3,380 | 1,645 | 5,025 |
| 1.0.0 stocks | 1,156 | 899 | 1,394 |
| 1.0.0: own rise under 50% | 1,216 | 402 | 1,618 |
| 1.1.0-rc1 jumps | 2,518 | 1,116 | 3,634 |
| 1.1.0-rc1 stocks | 1,025 | 721 | 1,256 |
| 1.1.0-rc1: own rise under 50% | 313 | 105 | 418 |
| 1.1.0 jumps | 2,414 | 1,083 | 3,497 |
| 1.1.0 stocks | 1,007 | 709 | 1,241 |
| 1.1.0: own rise under 50% | 0 | 0 | 0 |

What changed on the same stock and the same day:

| from | to | stayed | left | joined |
|---|---|---|---|---|
| 1.0.0 | 1.1.0-rc1 | 1,496 | 3,529 | 2,138 |
| 1.1.0-rc1 | 1.1.0 | 3,197 | 437 | 300 |

418 jumps of 1.1.0-rc1 rose less than 50% themselves. All of them left. A jump can also leave or join because an earlier jump of the same stock did, since that moves the 61-day wait. It can also join because now either return can end a rise, so the next jump can come sooner. A jump that left one day can be a jump on another day. We do not count how often, because looking for a later jump would use prices after a jump day.

Train and tune by year:

| period | year | 1.0.0 jumps | 1.0.0 stocks | 1.1.0-rc1 jumps | 1.1.0-rc1 stocks | 1.1.0 jumps | 1.1.0 stocks |
|---|---|---|---|---|---|---|---|
| train | 2012 | 209 | 193 | 170 | 158 | 164 | 153 |
| train | 2013 | 261 | 235 | 200 | 184 | 182 | 170 |
| train | 2014 | 713 | 548 | 541 | 438 | 533 | 433 |
| train | 2015 | 611 | 465 | 459 | 372 | 446 | 362 |
| train | 2016 | 538 | 419 | 402 | 332 | 383 | 320 |
| train | 2017 | 634 | 504 | 443 | 368 | 439 | 365 |
| train | 2018 | 301 | 271 | 217 | 202 | 194 | 181 |
| train | 2019 | 113 | 104 | 86 | 78 | 73 | 69 |
| tune | 2020 | 864 | 634 | 593 | 476 | 566 | 457 |
| tune | 2021 | 781 | 661 | 523 | 461 | 517 | 455 |

Test period, counts only:

| year | 1.0.0 jumps | 1.0.0 stocks | 1.1.0-rc1 jumps | 1.1.0-rc1 stocks | 1.1.0 jumps | 1.1.0 stocks |
|---|---|---|---|---|---|---|
| 2022 | 698 | 553 | 524 | 442 | 494 | 423 |
| 2023 | 652 | 535 | 460 | 398 | 455 | 394 |
| 2024 | 912 | 701 | 648 | 545 | 623 | 530 |
| 2025 | 423 | 375 | 312 | 279 | 276 | 250 |
| 2026 | 229 | 224 | 165 | 160 | 140 | 139 |

The reports, charts and check files of the older versions are unchanged in `reports/phase3_rules_1.0.0/` and `reports/phase3_rules_1.1.0-rc1/`. **The report of 1.0.0 has a mistake:** it says that 0 of 5 warning signs went off. It left out the fake price limits, which did go off. The right count is 1 of 6.

## Doubtful days and demergers

`config/doubtful_days_v1.csv` lists 134 days from 2012 to 2026 on which a price check found that our adjustment or our list of actions is wrong or may be wrong. Most of the evidence is weak, and that is enough here. Each one counts as a price break now. Every demerger keeps a jump out of the main results too, also one that the publisher adjusted. No price was changed, and no jump left the list.

| kind of day | days in train and tune | jumps with one in their 30 days | only reason to leave them out |
|---|---|---|---|
| doubtful day | 67 | 2 | 1 |
| demerger, adjusted by the publisher | 82 | 3 | 3 |
| demerger, not adjusted or unclear | 17 | 0 | 0 |
| any demerger | 99 | 3 | 3 |

5 different jumps have at least one of these days in their 30 days. This looks at the 30 days up to the jump only. More jumps can leave in Phase 4, if such a day lies in the 60 days after entry. We do not look there now.

Every such jump of train and tune:

| symbol | jump | why | its_date | detail |
|---|---|---|---|---|
| PARRYSUGAR | 2013-04-02 | demerger, adjusted by the publisher | 2013-03-21 | adjusted_demerger |
| SAHPETRO | 2013-07-09 | doubtful day | 2013-07-09 | wrong ratio |
| RPPINFRA | 2014-09-26 | doubtful day | 2014-09-02 | missing dividend |
| MANAKSIA | 2014-12-10 | demerger, adjusted by the publisher | 2014-12-04 | adjusted_demerger |
| MOHITIND | 2016-05-12 | demerger, adjusted by the publisher | 2016-03-30 | adjusted_demerger |

## 1. Jumps by period and year

| period | year | jumps | stocks | days on which a jump could count |
|---|---|---|---|---|
| train | 2012 | 164 | 153 | 162 |
| train | 2013 | 182 | 170 | 250 |
| train | 2014 | 533 | 433 | 244 |
| train | 2015 | 446 | 362 | 248 |
| train | 2016 | 383 | 320 | 247 |
| train | 2017 | 439 | 365 | 248 |
| train | 2018 | 194 | 181 | 246 |
| train | 2019 | 73 | 69 | 150 |
| tune | 2020 | 566 | 457 | 252 |
| tune | 2021 | 517 | 455 | 153 |

Years with fewer days are part-years, so their counts cannot be compared with the others. 2012 starts with a warm-up. In the last year of a period the last 95 trading days are dropped, because the outcome of a jump there could reach into the next period. Dropped: train 105, tune 266. They still start the 61-day wait.

Test period, counts only. Its last year is a part-year too:

| year | jumps | stocks |
|---|---|---|
| 2022 | 494 | 423 |
| 2023 | 455 | 394 |
| 2024 | 623 | 530 |
| 2025 | 276 | 250 |
| 2026 | 140 | 139 |

Heavy activity in train and tune:

| kind | jumps | share | unknown |
|---|---|---|---|
| heavy activity at 2 times | 2,057 | 58.8% | 0 |
| heavy activity at 3 times | 1,514 | 43.3% | 0 |
| heavy activity at 5 times | 911 | 26.1% | 0 |
| 5 or more upper-locked days | 341 | 9.8% | 0 |

Of the 341 jumps with enough upper-locked days, 228 still have enough if days under Rs 10 are left out. **78 jumps count as heavy only because of locked days under Rs 10**, at 3 times. By group for trapped results: main 37, cheap 32, earlier 9.

The rule looks at the price on the jump day only. 330 main jumps were still under Rs 10 when their rise began, so some of their locked days are doubtful too.

## 2. The second method

`checks/second_method.py` uses pyarrow and plain Python. It imports nothing from the project, and a test makes sure of that. It includes the dropped jumps.

| question | answer |
|---|---|
| jumps in our list | 3,868 |
| jumps in the second list | 3,868 |
| only in ours | 0 |
| only in the second | 0 |
| different dates | 0 |
| largest difference in the excess return | 0.0e+00 |
| market days compared | 2,479 |
| days known in only one of them | 0 |
| days with another number of stocks | 0 |
| largest difference in the market return | 0.0e+00 |

Both methods start from the same clean dataset. So this shows that the code does what the rule says. It cannot show that the prices are right, or that the rule is a good one: both programs also agreed on the old rule.

## 3. The future test

With a fixed seed we took 200 jumps and 200 days on which a stock could have jumped but did not. For each of the 360 different days we cut the whole dataset after that day and worked everything out again: small, market return, excess return, locked days, activity, problems, matches and the jump itself.

- answers that changed: **0**
- largest difference in any number: 0.0e+00

**What this cannot test.** The publisher filled in some values later, and they already sit in the rows before the cut:

- the adjustment factors. Only ratios of prices are used, so a later split does not matter, but a factor that was corrected later would
- the top-500 lists, if they were made or corrected later
- prices that were corrected later
- the link between old and new names. It has its own future test in Phase 2

## 4. Price limits

**Verdict: weak.** The words were fixed before the first run. Strong means that luck is at most 10% in every group with 100 or more matches. Weak means more than 33% for all days together.

**Do moves bunch at the limits?** How many closes sit within 0.1 points of a level, against the number that the moves beside it would suggest. 1 means nothing special.

| level | direction | moves at the level | expected without a limit | times as many |
|---|---|---|---|---|
| 2% | up | 58,187 | 62,405 | 0.93 |
| 2% | down | 76,894 | 79,932 | 0.96 |
| 5% | up | 56,979 | 18,485 | 3.08 |
| 5% | down | 40,521 | 18,428 | 2.2 |
| 10% | up | 8,766 | 2,193 | 4 |
| 10% | down | 3,559 | 1,066 | 3.34 |
| 20% | up | 5,923 | 295 | 20.06 |
| 20% | down | 1,706 | 36 | 47.2 |

The same for fake limits. These should be near 1:

| level | direction | moves at the level | expected without a limit | times as many |
|---|---|---|---|---|
| 3% | up | 36,745 | 39,185 | 0.94 |
| 3% | down | 45,423 | 49,082 | 0.93 |
| 7% | up | 4,914 | 5,639 | 0.87 |
| 7% | down | 3,395 | 4,217 | 0.81 |
| 13% | up | 653 | 844 | 0.77 |
| 13% | down | 219 | 398 | 0.55 |
| 17% | up | 267 | 462 | 0.58 |
| 17% | down | 78 | 240 | 0.32 |

**Real against fake.** A one-price day has the same high and low, and closed away from the previous close. The luck rate, `luck`, is the number of days that match a fake limit divided by the number that match a real one. It is **not** the share of wrong matches: `match both` shows that many days match a real and a fake limit, and there nobody can tell the two apart.

**By price:**

| group | one-price days | match a real limit | match a fake limit | match both | real share | fake share | luck |
|---|---|---|---|---|---|---|---|
| Rs 0 to 5 | 47,250 | 46,656 | 39,264 | 38,735 | 98.7% | 83.1% | 84.2% |
| Rs 5 to 10 | 17,552 | 14,217 | 1,580 | 392 | 81.0% | 9.0% | 11.1% |
| Rs 10 to 20 | 15,063 | 10,264 | 744 | 5 | 68.1% | 4.9% | 7.2% |
| Rs 20 or more | 36,077 | 20,766 | 666 | 0 | 57.6% | 1.8% | 3.2% |

**All groups:**

| group | one-price days | match a real limit | match a fake limit | match both | real share | fake share | luck |
|---|---|---|---|---|---|---|---|
| all days | 115,942 | 91,903 | 42,254 | 39,132 | 79.3% | 36.4% | 46.0% |
| Rs 10 or more | 51,140 | 31,030 | 1,410 | 5 | 60.7% | 2.8% | 4.5% |
| under Rs 10 | 64,802 | 60,873 | 40,844 | 39,127 | 93.9% | 63.0% | 67.1% |
| BE | 42,361 | 36,674 | 16,930 | 16,117 | 86.6% | 40.0% | 46.2% |
| BZ | 7,664 | 7,542 | 5,250 | 5,226 | 98.4% | 68.5% | 69.6% |
| EQ | 65,917 | 47,687 | 20,074 | 17,789 | 72.3% | 30.5% | 42.1% |
| 2012 | 9,715 | 4,818 | 2,070 | 1,503 | 49.6% | 21.3% | 43.0% |
| 2013 | 18,596 | 10,694 | 4,418 | 3,464 | 57.5% | 23.8% | 41.3% |
| 2014 | 15,975 | 12,036 | 5,413 | 4,903 | 75.3% | 33.9% | 45.0% |
| 2015 | 9,589 | 7,452 | 4,055 | 3,676 | 77.7% | 42.3% | 54.4% |
| 2016 | 7,853 | 6,281 | 3,165 | 2,928 | 80.0% | 40.3% | 50.4% |
| 2017 | 6,172 | 5,276 | 2,237 | 2,114 | 85.5% | 36.2% | 42.4% |
| 2018 | 8,238 | 7,439 | 3,555 | 3,471 | 90.3% | 43.2% | 47.8% |
| 2019 | 10,599 | 9,608 | 5,488 | 5,361 | 90.7% | 51.8% | 57.1% |
| 2020 | 17,478 | 16,763 | 7,764 | 7,657 | 95.9% | 44.4% | 46.3% |
| 2021 | 11,727 | 11,536 | 4,089 | 4,055 | 98.4% | 34.9% | 35.4% |

**Moves beyond 20%.** 4,754 of 3,787,308 trades with a known limit closed more than 20.5% away from the previous close. A 20% limit cannot have applied there. The first cause that fits is shown:

| cause | days | up | down |
|---|---|---|---|
| not explained | 3,292 | 2,170 | 1,122 |
| price break without an action in the data | 958 | 518 | 440 |
| first trade in the data, often a listing | 235 | 140 | 95 |
| one of the 500 most traded, which can have no fixed limit | 192 | 105 | 87 |
| first trade after more than 10 days of silence | 53 | 18 | 35 |
| a corporate action took effect that day | 24 | 12 | 12 |

Of the moves without an explanation, 3,272 started from Rs 0.50 or less, where one price step of Rs 0.05 is 10% or more.

The largest moves without an explanation:

| symbol | date | prev_close | close | move |
|---|---|---|---|---|
| BIRLACOT | 2013-09-05 | 0.05 | 0.1 | 100.0% |
| DHANUS | 2013-09-16 | 0.05 | 0.1 | 100.0% |
| BIRLACOT | 2014-03-20 | 0.05 | 0.1 | 100.0% |
| BIRLACOT | 2014-03-27 | 0.05 | 0.1 | 100.0% |
| BIRLAPOWER | 2014-08-08 | 0.05 | 0.1 | 100.0% |

## 5. Market return

The value of a day is the middle return of its last 30 trading days.

| year | trading days | unknown days | fewest stocks | usual stocks | most stocks | average 30-day return |
|---|---|---|---|---|---|---|
| 2012 | 251 | 89 | 0 | 852 | 879 | 0.2% |
| 2013 | 250 | 0 | 589 | 716.5 | 885 | -2.7% |
| 2014 | 244 | 0 | 625 | 803 | 868 | 6.3% |
| 2015 | 248 | 0 | 777 | 806.5 | 852 | 0.3% |
| 2016 | 247 | 0 | 813 | 849 | 917 | -0.2% |
| 2017 | 248 | 0 | 901 | 925 | 952 | 2.5% |
| 2018 | 246 | 0 | 938 | 962 | 992 | -5.3% |
| 2019 | 245 | 0 | 867 | 923 | 954 | -4.4% |
| 2020 | 252 | 0 | 839 | 910 | 953 | 2.1% |
| 2021 | 248 | 0 | 940 | 1,027.5 | 1,116 | 4.6% |

The unknown days in 2012 are the warm-up: a stock needs 60 days of history, and then 30 days of return.

The average over all known days is 0.3%. With the old rule it was -6.1%.

Biggest rises. Listed days are at least 30 trading days apart, because days beside each other share most of their return:

| date | market_period_return | market_stocks |
|---|---|---|
| 2014-06-12 | 35.1% | 790 |
| 2020-07-07 | 29.8% | 885 |
| 2020-12-16 | 27.1% | 932 |
| 2021-06-07 | 24.8% | 1,009 |
| 2020-05-13 | 20.3% | 841 |

Biggest falls:

| date | market_period_return | market_stocks |
|---|---|---|
| 2020-03-24 | -45.3% | 896 |
| 2016-02-17 | -25.5% | 849 |
| 2018-10-09 | -19.7% | 963 |
| 2019-08-22 | -17.6% | 903 |
| 2018-06-05 | -17.3% | 974 |

**March 2020.** Over the 30 trading days up to 2020-03-24 the middle small stock returned -45.3%, the lowest value of the month. On 2020-03-31 it was -39.5%. A large fall is what we expect in the month the pandemic closed the country.

## 6. Hunt for false jumps

| group | jumps | share | stocks |
|---|---|---|---|
| a price break, doubtful day, demerger, rights issue or merger in the 30 days | 9 | 0.3% | 9 |
| a buyback in the 30 days | 1 | 0.0% | 1 |
| the source's previous close is not the last close we have | 2 | 0.1% | 2 |
| one day gave 80% or more of the rise | 3 | 0.1% | 3 |
| 10 or more days without a trade in the 30 days | 9 | 0.3% | 9 |
| a day moved more than 20% although its limit counts as known | 0 | 0.0% | 0 |
| raw close under Rs 10 | 166 | 4.7% | 133 |
| within 60 trading days of the first possible day | 111 | 3.2% | 111 |
| seen late: already in a jump on its last traded day before, but not allowed to have one | 121 | 3.5% | 113 |
| in none of these groups | 3,149 | 90.0% | 1,152 |

One jump can be in several groups. No jump was removed.

**A price break, doubtful day, demerger, rights issue or merger in the 30 days.** The rise may be a missing adjustment and not a gain. These jumps stay out of the main rates, because a false rise would make the rates mean less.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 847.5% | 97.5% | 10 | 65 |
| SAHPETRO | 2013-05-28 | 2013-07-09 | 81.2% | 88.8% | 100.4% | 0 | 18.85 |
| PALREDTEC | 2016-03-21 | 2016-05-09 | 82.7% | 75.6% | 107.3% | 9 | 116.35 |
| PARRYSUGAR | 2013-02-15 | 2013-04-02 | 58.3% | 65.7% | 32.9% | 0 | 26.5 |
| VASCONEQ | 2015-06-22 | 2015-08-03 | 70.7% | 55.5% | 33.7% | 0 | 25.95 |

**A buyback in the 30 days.** A buyback is an offer by the company, which can push the price up. The rules keep these jumps in and only mark them.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| INFOBEAN | 2021-04-06 | 2021-05-21 | 75.4% | 61.6% | 30.8% | 0 | 261.3 |

**The source's previous close is not the last close we have.** The source shows another previous close than the last price we have. That points to a change of the shares that no notice explains.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 847.5% | 97.5% | 10 | 65 |
| PALREDTEC | 2016-03-21 | 2016-05-09 | 82.7% | 75.6% | 107.3% | 9 | 116.35 |

**One day gave 80% or more of the rise.** One big day can be news, a relisting or a data error, and not a slow build-up. If it is an error, the jump is false.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 847.5% | 97.5% | 10 | 65 |
| SAHPETRO | 2013-05-28 | 2013-07-09 | 81.2% | 88.8% | 100.4% | 0 | 18.85 |
| PALREDTEC | 2016-03-21 | 2016-05-09 | 82.7% | 75.6% | 107.3% | 9 | 116.35 |

**10 or more days without a trade in the 30 days.** The price is old. The jump may show weeks of news in one trade. If such stocks trade rarely afterwards too, they could raise the share of holders who cannot sell.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 847.5% | 97.5% | 10 | 65 |
| CYBERMEDIA | 2013-01-21 | 2013-03-04 | 60.1% | 77.2% | 10.3% | 14 | 15.45 |
| MUDRA | 2013-05-24 | 2013-07-05 | 63.6% | 70.5% | 36.5% | 22 | 10.8 |
| INDTERRAIN | 2013-03-20 | 2013-05-08 | 64.1% | 63.3% | 36.8% | 19 | 64.5 |
| ASTEC | 2013-08-05 | 2013-09-19 | 70.3% | 62.7% | 34.1% | 14 | 24.5 |

**A day moved more than 20% although its limit counts as known.** A move that a 20% limit does not allow. It can be a real relisting or a missing adjustment.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|

**Raw close under Rs 10.** One price step is a big move, and locked days can be accidents of rounding.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| MARKSANS | 2013-06-03 | 2013-07-15 | 97.0% | 101.5% | 7.2% | 0 | 9.85 |
| PROVOGE | 2017-11-06 | 2017-12-18 | 97.0% | 96.3% | 26.9% | 0 | 9.85 |
| CCCL | 2017-09-19 | 2017-11-02 | 93.1% | 88.6% | 27.0% | 0 | 9.75 |
| SGL | 2016-06-07 | 2016-07-20 | 97.0% | 87.0% | 26.5% | 0 | 9.85 |
| ANSALAPI | 2020-12-03 | 2021-01-15 | 97.0% | 85.9% | 13.1% | 0 | 9.95 |

**Within 60 trading days of the first possible day.** The stock is new here. Rises soon after a listing may differ from others, and in 2012 every stock is new because the data starts there.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| ORCHPHARMA | 2021-01-28 | 2021-03-12 | 331.7% | 323.3% | 3.3% | 0 | 1,340.9 |
| BIRLATYRE | 2020-05-12 | 2020-06-24 | 317.0% | 290.8% | 3.4% | 0 | 37.95 |
| LAMBODHARA | 2015-05-05 | 2015-06-16 | 208.1% | 217.5% | 16.2% | 0 | 738.7 |
| ROML | 2020-12-31 | 2021-02-12 | 186.0% | 184.4% | 4.6% | 0 | 137.85 |
| HOTELRUGBY | 2012-03-27 | 2012-05-10 | 157.0% | 159.4% | 5.2% | 0 | 15.55 |

**Seen late: already in a jump on its last traded day before, but not allowed to have one.** The rise had passed the line earlier, but 30 days before that the stock did not count as small: it was too cheap, too new, traded on too few days or was too much traded. So the jump day is only the day on which our rule woke up, and a buyer on that day comes late. Rule 7 names this weakness, and rule 26 says that every main result is shown with and without these jumps.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| ORCHPHARMA | 2021-01-28 | 2021-03-12 | 331.7% | 323.3% | 3.3% | 0 | 1,340.9 |
| ELECTROSL | 2018-08-06 | 2018-09-21 | 303.0% | 311.4% | 3.5% | 0 | 20.35 |
| BIRLATYRE | 2020-05-12 | 2020-06-24 | 317.0% | 290.8% | 3.4% | 0 | 37.95 |
| MAGNUM | 2017-06-01 | 2017-07-14 | 288.7% | 285.2% | 6.6% | 0 | 20.6 |
| RUCHINFRA | 2020-05-13 | 2020-06-25 | 303.0% | 278.9% | 3.5% | 0 | 20.35 |

Problems inside the 30 days, by kind. A jump can have more than one:

| problem | jumps |
|---|---|
| price break | 4 |
| adjusted demerger | 3 |
| unadjusted demerger | 0 |
| unclear demerger | 0 |
| rights | 2 |
| merger | 0 |

**The 20 largest jumps:**

| symbol | date | stock_return | excess_return | marks |
|---|---|---|---|---|
| SIGIND | 2018-08-29 | 852.0% | 847.5% | a price break, doubtful day, demerger, rights issue or merger in the 30 days; the source's previous close is not the last close we have; one day gave 80% or more of the rise; 10 or more days without a trade in the 30 days |
| ORCHPHARMA | 2021-03-12 | 331.7% | 323.3% | within 60 trading days of the first possible day; seen late: already in a jump on its last traded day before, but not allowed to have one |
| ELECTROSL | 2018-09-21 | 303.0% | 311.4% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| BIRLATYRE | 2020-06-24 | 317.0% | 290.8% | within 60 trading days of the first possible day; seen late: already in a jump on its last traded day before, but not allowed to have one |
| MAGNUM | 2017-07-14 | 288.7% | 285.2% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| RUCHINFRA | 2020-06-25 | 303.0% | 278.9% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| UNIPLY | 2015-06-26 | 236.7% | 239.7% | none found by the checks |
| RASOYPR | 2012-10-26 | 242.3% | 236.8% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| KIRIINDUS | 2013-11-20 | 242.4% | 235.3% | none found by the checks |
| SKMEGGPROD | 2014-11-07 | 232.4% | 232.1% | none found by the checks |
| DIGISPICE | 2021-03-02 | 226.1% | 223.0% | none found by the checks |
| LAMBODHARA | 2015-06-16 | 208.1% | 217.5% | within 60 trading days of the first possible day; seen late: already in a jump on its last traded day before, but not allowed to have one |
| UNIPLY | 2015-03-27 | 200.9% | 212.6% | none found by the checks |
| OPTOCIRCUI | 2020-06-30 | 236.6% | 209.8% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| ROML | 2021-02-12 | 186.0% | 184.4% | within 60 trading days of the first possible day; seen late: already in a jump on its last traded day before, but not allowed to have one |
| GROBTEA | 2018-01-02 | 191.0% | 180.5% | none found by the checks |
| SORILINFRA | 2018-09-17 | 166.6% | 168.2% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| CTE | 2015-01-09 | 166.9% | 168.0% | seen late: already in a jump on its last traded day before, but not allowed to have one |
| BALAXI | 2020-09-03 | 177.6% | 166.6% | none found by the checks |
| GOODLUCK | 2021-08-05 | 169.1% | 160.0% | none found by the checks |

## 7. Are there really enough?

- jumps: 3,497 from 1,241 stocks, in 107 different months
- busiest 3 months: 2021-06 (102), 2021-05 (93), 2020-12 (89). Together 8.1%
- most frequent 10 stocks: YAARII (12), REFEX (11), V2RETAIL (11), SORILINFRA (10), SKMEGGPROD (10), ICIL (10), HEXATRADEX (10), GOLDTECH (10), SASTASUNDR (9), JAIBALAJI (9). Together 2.9%
- left after the problems in the 30 days: 3,488 jumps from 1,240 stocks
- from 2014-07-01 on, when the main trapped results start: 2,890 jumps, 2,883 without a problem

**100 jumps in one hot month are not 100 separate pieces of evidence.** They can share the same news and the same mood of the market. So the real evidence is smaller than the number of jumps, and it cannot be read from this table. The 107 months are a more careful number to think with, but a rise of 30 days can cross into the next month, so even months are not fully separate. Phase 4 must show how much its rates change when whole months are left out.

**Where trapped results will belong.** `main`: from 2014-07-01 on and a raw close of Rs 10 or more on the jump day. `cheap`: the same years, under Rs 10. `earlier`: before that date, at any price. Crash results use all three.

| group | jumps | stocks | jumps without a problem |
|---|---|---|---|
| main | 2,751 | 1,109 | 2,744 |
| earlier | 607 | 466 | 605 |
| cheap | 139 | 115 | 139 |

The 12 busiest months:

| month | jumps |
|---|---|
| 2021-06 | 102 |
| 2021-05 | 93 |
| 2020-12 | 89 |
| 2020-06 | 82 |
| 2021-07 | 81 |
| 2014-06 | 79 |
| 2015-07 | 78 |
| 2014-05 | 73 |
| 2017-12 | 71 |
| 2014-09 | 70 |
| 2020-05 | 69 |
| 2021-01 | 66 |

Counts at other thresholds. These are counts only, and no reason to change the rule:

| jump threshold | train and tune jumps |
|---|---|
| 0.40 | 4,395 |
| 0.50 | 3,497 |
| 0.75 | 1,451 |

## 8. Comparison group

| matches | jumps | share | typical turnover, rupees a day | typical raw close |
|---|---|---|---|---|
| 0 | 20 | 0.6% | 4,952.05 | 115.33 |
| 1 to 4 | 94 | 2.7% | 20,788.3 | 26.05 |
| 5 | 3,383 | 96.7% | 784,996.42 | 35.8 |

On a middle jump day, 779 stocks could be a match before turnover and price are compared.

How alike are they? 1 means equal, and the rule allows 0.5 to 2:

| match divided by jump | 10% | middle | 90% |
|---|---|---|---|
| turnover | 0.81 | 1 | 1.24 |
| raw close | 0.82 | 1.01 | 1.25 |

Jumps without any match:

| reason | jumps | typical turnover, rupees a day | typical raw close |
|---|---|---|---|
| no similar stock that day | 20 | 4,952.05 | 115.33 |

**Matches for the main trapped results.** A match counts there only if its own raw close on the jump day is Rs 10 or more. Of 2,735 main jumps with a match, 2,638 keep at least one, and 12,163 of 13,501 matches count.

Two alike values do not make two alike stocks. The rule does not look at the kind of business, the size of the company or earlier rises.

## 9. Two builds

The 6 result files were built twice. Identical: **yes**.

## 10. Charts for the owner

Ten train jumps, picked at random with a fixed seed. Each chart ends on the jump day. They are **not checked yet**: that is the owner's job, in `phase3_manual_check.csv`.

- [2012-10-01, SANGHIIND](phase3_charts/2012-10-01_SANGHIIND.png)
- [2012-12-03, SYNCOM](phase3_charts/2012-12-03_SYNCOM.png)
- [2013-09-19, ASTEC](phase3_charts/2013-09-19_ASTEC.png)
- [2013-10-10, ESTER](phase3_charts/2013-10-10_ESTER.png)
- [2014-09-04, SHREYAS](phase3_charts/2014-09-04_SHREYAS.png)
- [2015-11-09, RKDL](phase3_charts/2015-11-09_RKDL.png)
- [2016-08-30, SHK](phase3_charts/2016-08-30_SHK.png)
- [2017-06-20, HILTON](phase3_charts/2017-06-20_HILTON.png)
- [2018-08-14, MONNETISPA](phase3_charts/2018-08-14_MONNETISPA.png)
- [2019-02-07, MAHASTEEL](phase3_charts/2019-02-07_MAHASTEEL.png)

## 11. A question added after the first run

This check was not planned before the first run. A wrong adjustment for a split would look like a jump. These jumps have an adjustment above 10% inside their 30 days. The last column is the largest one-day move left after the adjustment. Near 20% or less is normal.

| kind | jumps | already marked as a problem | largest one-day move |
|---|---|---|---|
| split | 8 | 0 | 20.0% |
| bonus | 6 | 1 | 81.6% |
| demerger | 3 | 3 | 5.0% |
| dividend | 2 | 0 | 4.9% |
