# Phase 3: can we trust the list of jumps?

Made by `uv run exitrisk jumps` with rules version 1.0.0. Code commit `c543c7eb2da517a029d84ba6f728338a03dcfd0f`. The first run on real data used commit `c543c7eb2da517a029d84ba6f728338a03dcfd0f`, so the method was in Git before any jump was seen.

## Summary

**Automatic checks: all passed.** The owner still has to look at the charts and to do the price check.

1. The locked rule finds **5,025 jumps from 1,394 different stocks** in train and tune, 2012 to 2021. The test period holds 2,914 more. They are sealed, and only their number is shown.
2. **A second program**, written separately, finds 5,522 jumps. Only in the first list: 0. Only in the second: 0.
3. **No look into the future.** We cut the data after 378 days and worked out 200 jumps and 200 ordinary stock-days again. 0 answers changed.
4. **Worked-out price limits: weak.** Fake limits match 46.0% as often as real ones. In the worst group, BZ, it is 69.6%.
5. **Doubtful jumps.** 6 jumps have a problem inside their 30 days and will stay out of the main rates. 4,537 jumps carry no doubt mark at all.
6. **Not as much evidence as it looks.** The busiest 3 months hold 10.0% of the jumps. 100 jumps in one hot month are not 100 separate pieces of evidence: one wave of the market moved them together.
7. **Warning signs set in advance: 0 of 5 went off.**

We found out nothing about what happened after a jump. That is Phase 4.

## Our guesses against the results

| question | our guess | found | guess was |
|---|---|---|---|
| jumps in train | 1,200 to 4,000 | 3,380 | right |
| jumps in tune | 500 to 2,000 | 1,645 | right |
| jumps in test | 1,200 to 5,000 | 2,914 | right |
| different stocks in train and tune | 800 to 1,700 | 1,394 | right |
| busiest year of train and tune | 2021 | 2020 | too high |
| heavy activity at 3 times | 40.0% to 75.0% | 35.8% | too high |
| jumps with at least one match | 80.0% to 98.0% | 99.4% | too low |
| one-price days that match a limit | 50.0% to 90.0% | 79.3% | right |
| limit matches that are only luck | 5.0% to 25.0% | 46.0% | too low |

## Gate

- yes: at least 300 train and tune jumps: 5,025
- yes: from at least 150 stocks: 1,394
- yes: at least 5 years with 10 or more jumps: 10
- yes: the second method agrees
- yes: the future test passes
- yes: two builds are identical
- yes: no code for outcomes was loaded

## Warning signs

The limits were written down before the first run.

| warning sign | share of jumps | largest share allowed | result |
|---|---|---|---|
| a problem inside the 30 days | 0.1% | 10.0% | fine |
| one day gave most of the rise | 0.2% | 20.0% | fine |
| many days without a trade | 0.3% | 10.0% | fine |
| in the busiest 3 months | 10.0% | 40.0% | fine |
| from the 10 most frequent stocks | 2.5% | 10.0% | fine |

## 1. Jumps by period and year

| period | year | jumps | stocks |
|---|---|---|---|
| train | 2012 | 209 | 193 |
| train | 2013 | 261 | 235 |
| train | 2014 | 713 | 548 |
| train | 2015 | 611 | 465 |
| train | 2016 | 538 | 419 |
| train | 2017 | 634 | 504 |
| train | 2018 | 301 | 271 |
| train | 2019 | 113 | 104 |
| tune | 2020 | 864 | 634 |
| tune | 2021 | 781 | 661 |

Test period, counts only:

| year | jumps | stocks |
|---|---|---|
| 2022 | 698 | 553 |
| 2023 | 652 | 535 |
| 2024 | 912 | 701 |
| 2025 | 423 | 375 |
| 2026 | 229 | 224 |

Jumps in the last 95 trading days of a period are dropped, because their outcome could reach into the next period. Dropped: train 148, tune 349, test 290. They still start the 61-day wait.

Heavy activity in train and tune:

| kind | jumps | share | unknown |
|---|---|---|---|
| heavy activity at 2 times | 2,639 | 52.5% | 0 |
| heavy activity at 3 times | 1,798 | 35.8% | 0 |
| heavy activity at 5 times | 986 | 19.6% | 0 |
| 5 or more upper-locked days | 371 | 7.4% | 0 |

## 2. The second method

`checks/second_method.py` uses pyarrow and plain Python. It imports nothing from the project, and a test makes sure of that. It includes the dropped jumps.

| question | answer |
|---|---|
| jumps in our list | 5,522 |
| jumps in the second list | 5,522 |
| only in ours | 0 |
| only in the second | 0 |
| different dates | 0 |
| largest difference in the excess return | 1.1e-15 |
| market days compared | 2,479 |
| days known in only one of them | 0 |
| days with another number of stocks | 0 |
| largest difference in the market return | 0.0e+00 |

Both methods start from the same clean dataset. So this proves the rule, not the prices.

## 3. The future test

With a fixed seed we took 200 jumps and 200 days on which a stock could have jumped but did not. For each of the 378 different days we cut the whole dataset after that day and worked everything out again: small, market return, excess return, locked days, activity, problems, matches and the jump itself.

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

**Real against fake.** A one-price day has the same high and low, and closed away from the previous close. `luck` is the number of fake matches divided by the number of real ones.

| group | one-price days | match a real limit | match a fake limit | real share | fake share | luck |
|---|---|---|---|---|---|---|
| all days | 115,942 | 91,903 | 42,254 | 79.3% | 36.4% | 46.0% |
| Rs 10 or more | 51,140 | 31,030 | 1,410 | 60.7% | 2.8% | 4.5% |
| under Rs 10 | 64,802 | 60,873 | 40,844 | 93.9% | 63.0% | 67.1% |
| BE | 42,361 | 36,674 | 16,930 | 86.6% | 40.0% | 46.2% |
| BZ | 7,664 | 7,542 | 5,250 | 98.4% | 68.5% | 69.6% |
| EQ | 65,917 | 47,687 | 20,074 | 72.3% | 30.5% | 42.1% |
| 2012 | 9,715 | 4,818 | 2,070 | 49.6% | 21.3% | 43.0% |
| 2013 | 18,596 | 10,694 | 4,418 | 57.5% | 23.8% | 41.3% |
| 2014 | 15,975 | 12,036 | 5,413 | 75.3% | 33.9% | 45.0% |
| 2015 | 9,589 | 7,452 | 4,055 | 77.7% | 42.3% | 54.4% |
| 2016 | 7,853 | 6,281 | 3,165 | 80.0% | 40.3% | 50.4% |
| 2017 | 6,172 | 5,276 | 2,237 | 85.5% | 36.2% | 42.4% |
| 2018 | 8,238 | 7,439 | 3,555 | 90.3% | 43.2% | 47.8% |
| 2019 | 10,599 | 9,608 | 5,488 | 90.7% | 51.8% | 57.1% |
| 2020 | 17,478 | 16,763 | 7,764 | 95.9% | 44.4% | 46.3% |
| 2021 | 11,727 | 11,536 | 4,089 | 98.4% | 34.9% | 35.4% |

**Moves beyond 20%.** 4,754 of 3,787,308 trades with a known limit closed more than 20.5% away from the previous close. A 20% limit cannot have applied there. The first cause that fits is shown:

| cause | days | up | down |
|---|---|---|---|
| not explained | 3,292 | 2,170 | 1,122 |
| price break without an action in the data | 958 | 518 | 440 |
| first trade in the data, often a listing | 235 | 140 | 95 |
| one of the 500 most traded, which can have no fixed limit | 192 | 105 | 87 |
| first trade after more than 10 days of silence | 53 | 18 | 35 |
| a corporate action took effect that day | 24 | 12 | 12 |

The largest moves without an explanation:

| symbol | date | prev_close | close | move |
|---|---|---|---|---|
| BIRLACOT | 2013-09-05 | 0.05 | 0.1 | 100.0% |
| DHANUS | 2013-09-16 | 0.05 | 0.1 | 100.0% |
| BIRLACOT | 2014-03-20 | 0.05 | 0.1 | 100.0% |
| BIRLACOT | 2014-03-27 | 0.05 | 0.1 | 100.0% |
| BIRLAPOWER | 2014-08-08 | 0.05 | 0.1 | 100.0% |

## 5. Market return

| year | trading days | unknown days | fewest stocks | usual stocks | most stocks | return of the year |
|---|---|---|---|---|---|---|
| 2012 | 251 | 60 | 0 | 846 | 882 | -22.0% |
| 2013 | 250 | 0 | 596 | 673 | 889 | -42.8% |
| 2014 | 244 | 0 | 639 | 834 | 868 | -14.3% |
| 2015 | 248 | 0 | 773 | 805 | 848 | -41.8% |
| 2016 | 247 | 0 | 819 | 865 | 922 | -47.2% |
| 2017 | 248 | 0 | 909 | 928 | 982 | -31.8% |
| 2018 | 246 | 0 | 938 | 963 | 998 | -61.6% |
| 2019 | 245 | 0 | 862 | 910 | 949 | -51.2% |
| 2020 | 252 | 0 | 826 | 927 | 995 | -42.8% |
| 2021 | 248 | 0 | 991 | 1,058 | 1,152 | -39.5% |

The unknown days at the start of 2012 are the warm-up: no stock has 60 days of history yet.

Five biggest rises:

| date | market_return | market_stocks |
|---|---|---|
| 2014-05-19 | 5.0% | 794 |
| 2020-06-05 | 4.5% | 910 |
| 2020-04-09 | 4.3% | 846 |
| 2014-05-20 | 4.2% | 802 |
| 2020-04-07 | 4.1% | 842 |

Five biggest falls:

| date | market_return | market_stocks |
|---|---|---|
| 2020-03-23 | -9.8% | 834 |
| 2015-08-24 | -9.3% | 813 |
| 2020-03-12 | -8.4% | 867 |
| 2016-11-15 | -5.7% | 913 |
| 2016-09-29 | -5.4% | 897 |

**March 2020.** The typical small stock lost 33.7% in the month. The worst day was 2020-03-23 with -9.8%. Falls of the whole market are what we expect in the month the pandemic closed the country.

## 6. Hunt for false jumps

| group | jumps | share | stocks |
|---|---|---|---|
| a price break, rights issue, unadjusted demerger or merger in the 30 days | 6 | 0.1% | 6 |
| one day gave 80% or more of the rise | 10 | 0.2% | 10 |
| 10 or more days without a trade in the 30 days | 14 | 0.3% | 14 |
| a day moved more than 20% although its limit counts as known | 0 | 0.0% | 0 |
| raw close under Rs 10 | 310 | 6.2% | 212 |
| within 60 trading days of the first possible day | 164 | 3.3% | 164 |
| in none of these groups | 4,537 | 90.3% | 1,303 |

One jump can be in several groups. No jump was removed.

**A price break, rights issue, unadjusted demerger or merger in the 30 days.** The rise may be a missing adjustment and not a gain. These jumps stay out of the main rates. If we kept them, false rises could be followed by anything, and the rates would mean less.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 853.0% | 97.5% | 10 | 65 |
| PALREDTEC | 2016-03-21 | 2016-05-09 | 82.7% | 83.2% | 107.3% | 9 | 116.35 |
| SUBEXLTD | 2020-09-24 | 2020-11-06 | 71.1% | 73.0% | 17.8% | 10 | 19.55 |
| VASCONEQ | 2015-06-19 | 2015-07-31 | 60.2% | 57.6% | 38.2% | 0 | 25.55 |
| NEULANDLAB | 2014-08-05 | 2014-09-18 | 54.9% | 54.0% | 34.5% | 0 | 480.5 |

**One day gave 80% or more of the rise.** One big day is often news, a relisting or a data error, and not a slow build-up. Nobody could buy during such a rise.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 853.0% | 97.5% | 10 | 65 |
| PALREDTEC | 2016-03-21 | 2016-05-09 | 82.7% | 83.2% | 107.3% | 9 | 116.35 |
| ORTINLABSS | 2020-02-24 | 2020-04-09 | 23.9% | 55.4% | 83.1% | 0 | 10.1 |
| SAKHTISUG | 2020-02-18 | 2020-04-03 | 15.7% | 54.3% | 115.6% | 0 | 10.3 |
| MOREPENLAB | 2020-02-24 | 2020-04-09 | 22.8% | 54.2% | 88.2% | 0 | 17.25 |

**10 or more days without a trade in the 30 days.** The price is old. The jump may show weeks of news in one trade, and selling is hard anyway. These jumps can raise the share of holders who cannot sell.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| SIGIND | 2018-07-16 | 2018-08-29 | 852.0% | 853.0% | 97.5% | 10 | 65 |
| MUDRA | 2013-05-24 | 2013-07-05 | 63.6% | 73.1% | 36.5% | 22 | 10.8 |
| SUBEXLTD | 2020-09-24 | 2020-11-06 | 71.1% | 73.0% | 17.8% | 10 | 19.55 |
| HITECHPLAS | 2013-07-25 | 2013-09-10 | 56.0% | 65.1% | 41.0% | 20 | 44.65 |
| ARCHIDPLY | 2013-12-05 | 2014-01-17 | 60.0% | 62.8% | 10.4% | 10 | 10 |

**A day moved more than 20% although its limit counts as known.** A move that a 20% limit does not allow. It can be a real relisting or a missing adjustment.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|

**Raw close under Rs 10.** One price step is a big move, and locked days can be accidents of rounding.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| MARKSANS | 2013-06-03 | 2013-07-15 | 97.0% | 103.9% | 7.2% | 0 | 9.85 |
| PROVOGE | 2017-11-06 | 2017-12-18 | 97.0% | 103.6% | 26.9% | 0 | 9.85 |
| ANSALAPI | 2020-12-03 | 2021-01-15 | 97.0% | 99.4% | 13.1% | 0 | 9.95 |
| CCCL | 2017-09-19 | 2017-11-02 | 93.1% | 98.2% | 27.0% | 0 | 9.75 |
| SGL | 2016-06-07 | 2016-07-20 | 97.0% | 98.1% | 26.5% | 0 | 9.85 |

**Within 60 trading days of the first possible day.** The stock is new here. Early rises after a listing are special, and in 2012 every stock is new because the data starts there.

| symbol | start_date | date | stock_return | excess_return | one_day_share | no_trade_days | last_raw_close |
|---|---|---|---|---|---|---|---|
| ORCHPHARMA | 2021-01-28 | 2021-03-12 | 331.7% | 332.7% | 3.3% | 0 | 1,340.9 |
| BIRLATYRE | 2020-05-12 | 2020-06-24 | 317.0% | 303.0% | 3.4% | 0 | 37.95 |
| LAMBODHARA | 2015-05-05 | 2015-06-16 | 208.1% | 221.5% | 16.2% | 0 | 738.7 |
| ROML | 2020-12-31 | 2021-02-12 | 186.0% | 192.8% | 4.6% | 0 | 137.85 |
| HOTELRUGBY | 2012-03-27 | 2012-05-10 | 157.0% | 162.7% | 5.2% | 0 | 15.55 |

Problems inside the 30 days, by kind. A jump can have more than one:

| problem | jumps |
|---|---|
| price break | 3 |
| unadjusted demerger | 0 |
| unclear demerger | 0 |
| rights | 3 |
| merger | 0 |

**The 20 largest jumps:**

| symbol | date | stock_return | excess_return | marks |
|---|---|---|---|---|
| SIGIND | 2018-08-29 | 852.0% | 853.0% | a price break, rights issue, unadjusted demerger or merger in the 30 days; one day gave 80% or more of the rise; 10 or more days without a trade in the 30 days |
| ORCHPHARMA | 2021-03-12 | 331.7% | 332.7% | within 60 trading days of the first possible day |
| ELECTROSL | 2018-09-21 | 303.0% | 316.2% | none found by the checks |
| BIRLATYRE | 2020-06-24 | 317.0% | 303.0% | within 60 trading days of the first possible day |
| MAGNUM | 2017-07-14 | 288.7% | 293.1% | none found by the checks |
| RUCHINFRA | 2020-06-25 | 303.0% | 291.0% | none found by the checks |
| UNIPLY | 2015-06-26 | 236.7% | 244.5% | none found by the checks |
| RASOYPR | 2012-10-26 | 242.3% | 243.2% | none found by the checks |
| SKMEGGPROD | 2014-11-07 | 232.4% | 238.7% | none found by the checks |
| OPTOCIRCUI | 2020-06-30 | 236.6% | 223.1% | none found by the checks |
| LAMBODHARA | 2015-06-16 | 208.1% | 221.5% | within 60 trading days of the first possible day |
| UNIPLY | 2015-03-27 | 200.9% | 217.0% | none found by the checks |
| ROML | 2021-02-12 | 186.0% | 192.8% | within 60 trading days of the first possible day |
| GROBTEA | 2018-01-02 | 191.0% | 191.1% | none found by the checks |
| DIGISPICE | 2021-02-26 | 167.1% | 175.3% | none found by the checks |
| CTE | 2015-01-09 | 166.9% | 174.5% | none found by the checks |
| SORILINFRA | 2018-09-17 | 166.6% | 173.4% | none found by the checks |
| GOODLUCK | 2021-08-05 | 169.1% | 173.3% | none found by the checks |
| PATINTLOG | 2014-11-17 | 163.9% | 165.7% | none found by the checks |
| BALAXI | 2020-08-21 | 165.7% | 164.7% | none found by the checks |

## 7. Are there really enough?

- jumps: 5,025 from 1,394 stocks, in 108 different months
- busiest 3 months: 2021-06 (189), 2020-12 (159), 2021-05 (154). Together 10.0%
- most frequent 10 stocks: SORILINFRA (14), REFEX (13), JUBLINDS (13), SASTASUNDR (12), YAARII (12), ASHAPURMIN (12), GAL (12), HEXATRADEX (12), EMAMIREAL (12), GOLDTECH (12). Together 2.5%
- left after the problems in the 30 days: 5,019 jumps from 1,394 stocks
- from 2014-07-01 on, when the main trapped results start: 4,209 jumps, 4,203 without a problem

**100 jumps in one hot month are not 100 separate pieces of evidence.** They share the same news and the same buyers. If the market then falls, they fall together. So the real amount of evidence lies closer to the number of separate months (108) than to the number of jumps. Phase 4 must show how much its rates change when whole months are left out.

The 12 busiest months:

| month | jumps |
|---|---|
| 2021-06 | 189 |
| 2020-12 | 159 |
| 2021-05 | 154 |
| 2020-06 | 138 |
| 2015-07 | 123 |
| 2021-07 | 113 |
| 2014-05 | 112 |
| 2017-12 | 104 |
| 2020-08 | 100 |
| 2014-06 | 97 |
| 2021-01 | 96 |
| 2014-09 | 94 |

Counts at other thresholds. These are counts only, and no reason to change the rule:

| jump threshold | train and tune jumps |
|---|---|
| 0.40 | 7,472 |
| 0.50 | 5,025 |
| 0.75 | 1,975 |

## 8. Comparison group

| matches | jumps | share | typical turnover, rupees a day | typical raw close |
|---|---|---|---|---|
| 0 | 30 | 0.6% | 6,606.44 | 50.88 |
| 1 to 4 | 158 | 3.1% | 23,843.08 | 23.2 |
| 5 | 4,837 | 96.3% | 880,523.48 | 38.85 |

On a middle jump day, 714 stocks could be a match before turnover and price are compared.

How alike are they? 1 means equal, and the rule allows 0.5 to 2:

| match divided by jump | 10% | middle | 90% |
|---|---|---|---|
| turnover | 0.81 | 1 | 1.25 |
| raw close | 0.82 | 1.01 | 1.25 |

Jumps without any match:

| reason | jumps | typical turnover, rupees a day | typical raw close |
|---|---|---|---|
| no similar stock that day | 30 | 6,606.44 | 50.88 |

Two alike values do not make two alike stocks. The rule does not look at the kind of business, the size of the company or earlier rises.

## 9. Two builds

The 6 result files were built twice. Identical: **yes**.

## 10. Charts for the owner

Ten train jumps, picked at random with a fixed seed. Each chart ends on the jump day. They are **not checked yet**: that is the owner's job, in `phase3_manual_check.csv`.

- [2012-07-24, PRAENG](phase3_charts/2012-07-24_PRAENG.png)
- [2012-08-24, SUVEN](phase3_charts/2012-08-24_SUVEN.png)
- [2013-09-20, SUDAR](phase3_charts/2013-09-20_SUDAR.png)
- [2013-10-08, HGS](phase3_charts/2013-10-08_HGS.png)
- [2014-06-12, INDOTHAI](phase3_charts/2014-06-12_INDOTHAI.png)
- [2015-09-02, UNITEDTEA](phase3_charts/2015-09-02_UNITEDTEA.png)
- [2016-11-30, NUCLEUS](phase3_charts/2016-11-30_NUCLEUS.png)
- [2017-10-05, RAMKY](phase3_charts/2017-10-05_RAMKY.png)
- [2018-09-17, KMSUGAR](phase3_charts/2018-09-17_KMSUGAR.png)
- [2019-05-10, SANCO](phase3_charts/2019-05-10_SANCO.png)
