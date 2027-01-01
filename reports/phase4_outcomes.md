# Phase 4: what happened after the jumps?

Made by `uv run exitrisk outcomes` with rules version 1.1.0. Code commit `94448a9f4ca241e31c40da43baf79c94fb3ee36f`. The first real run used commit `2d0c02f71061cded1faea7e3aca4acd30cd64612` and started at 2027-01-01T07:34:40+00:00. The plan is `docs/analysis_plan_phase4.md`. **Train and tune only. The years from 2022 on are sealed.**

## 1. The result on one page

**Crashes were more common after jumps** than in similar stocks: 9.8% against 4.4%. The difference is +5.4 points, with a 95% range of +3.9 to +7.1 points.

- **What was compared:** 3,426 jumps, and 16,813 times a similar stock that did not jump on the same day. They come from 1,564 different stocks. Each window starts when somebody could really buy, and lasts 60 trading days. A crash is a close 40% or more below the entry price
- **Both periods:** train +6.1 points, tune +3.8 points
- **Is it only because jumpy stocks move more?** With matches whose daily swings *before the rise* were alike, the difference is +5.0 points, range +3.5 to +6.7: higher after jumps. With matches that also swung as much *during* the rise it is +3.8 points, range +2.3 to +5.3. That second check was added after the results were seen. See part 14
- **Ordinary stocks treated as jumps** show -0.0 points on average over 20 tries. So the calculation adds no difference of its own. This cannot show that the two kinds of stocks are alike
- **Trapped for 3 days or more,** main group: 7.6% after jumps against 2.0%: higher after jumps. Trapped does not always mean a loss: in 105 of 229 cases the price was not below entry at that moment
- **Heavy activity** on the way up: no clear difference in crashes, and no clear difference in trapped cases
- **The other side:** 39.8% of the jumps stood more than 5% above entry after 60 days. The middle jump stood at -2.9%, and its highest close on the way was 17.4% from entry

**What this does not show**

- It does not show that a jump *causes* a crash. Stocks that jump differ in many ways from those that do not
- It does not show that anybody manipulated a stock
- It is not a forecast. It describes 2012 to 2021. The years from 2022 on are still sealed
- The 3,426 jumps are not 3,426 separate pieces of evidence. They come in waves, in 37 quarters

## 2. From the list to the jumps that count

371 more jumps fell into the last 95 trading days of a period. They were dropped before this table starts.

|  | train | tune | together |
|---|---|---|---|
| jumps in the list | 2,414 | 1,083 | 3,497 |
| - could not be bought within 5 days | 9 | 16 | 25 |
| - window runs past the end of the data | 0 | 0 | 0 |
| - demerger, rights issue or merger | 15 | 1 | 16 |
| - price break or doubtful day | 7 | 5 | 12 |
| **in the main rates** | 2,383 | 1,061 | 3,444 |
| - had no match | 14 | 4 | 18 |
| - no match left that can be used | 0 | 0 | 0 |
| **compared with their matches** | 2,369 | 1,057 | 3,426 |

- of the jumps that could not be bought, 0 were silent from then on, and 0 of these count as stopped
- of the jumps left out for a corporate action, 9 had a demerger
- 11 windows in the main rates overlap an earlier window of the same stock

**Matches.** There are 17,154. 242 belong to a jump that is left out. Of the others, 24 could not be bought, 0 were incomplete, 61 had a corporate action, 14 a price break, and 16,813 are used. No match is replaced.

## 3. Main result: crashes

For each jump, its matches are averaged first. So each jump counts once.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 2,369 | 250 | 10.6% | 7.6% to 14.0% | 4.4% | +6.1 | +4.1 to +8.2 |
| tune | 1,057 | 85 | 8.0% | 3.4% to 19.3% | 4.3% | +3.8 | +2.6 to +5.1 |
| **together** | 3,426 | 335 | 9.8% | 6.9% to 13.6% | 4.4% | +5.4 | +3.9 to +7.1 |

Verdict: **higher after jumps**. The words need a 95% range on one side of zero, and train and tune on the same side. Counting all jumps in the main rates, also those without a usable match, 340 of 3,444 crashed: 9.9%, range 7.0% to 13.8%.

**Tune has only 7 quarters, so its ranges are too narrow.** On made-up data such a range holds the truth clearly less often than 95%. We use tune for the direction only, as the plan says.

## 4. Second results

### Trapped, main group

Jumps from July 2014 on, at Rs 10 or more, without weekly windows. Trapped means 3 or more days in a row locked at the lower limit or without a trade, at least one of them locked.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 1,637 | 87 | 5.3% | 4.1% to 6.8% | 1.4% | +3.9 | +2.8 to +5.3 |
| tune | 956 | 110 | 11.5% | 8.9% to 15.1% | 2.9% | +8.6 | +6.5 to +11.6 |
| **together** | 2,593 | 197 | 7.6% | 5.8% to 9.6% | 2.0% | +5.6 | +4.1 to +7.4 |

Verdict: **higher after jumps**. **Tune has only 7 quarters, so its ranges are too narrow.** On made-up data such a range holds the truth clearly less often than 95%. We use tune for the direction only, as the plan says.

**Two counts.** 229 of all 2,701 main jumps were trapped: 8.5%. The table leaves out the 108 jumps without a usable match. 32 of those were trapped.

**Trapped is a word for blocked days, not for a loss.** A stock can double after entry and then be locked for 3 days. See part 14.

Of the 229 trapped jumps, 0 depend on silence after the last trade, and 12 on locked days under Rs 10. 16 more jumps had 3 or more days without a trade but no locked day. They do not count as trapped.

### Trapped, cheap group

Under Rs 10 almost any one-price day looks locked. So this stands apart and is never added to the main group.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 81 | 19 | too few to judge |  |  |  |  |
| tune | 52 | 21 | too few to judge |  |  |  |  |
| **together** | 133 | 40 | 30.1% | 19.7% to 40.3% | 13.2% | +16.9 | +7.5 to +26.4 |

Verdict: **higher after jumps**. Of 41 trapped jumps, 27 depend on locked days under Rs 10.

### Trapped, earlier group: counts only

Jumps before July 2014 hold every price, and some trading is missing in the data. So there is no rate.

|  | windows without weekly ones | trapped | weekly windows | decides to sell | no exit in the window |
|---|---|---|---|---|---|
| jumps | 599 | 45 | 2 | 370 | 1 |
| matches | 2,942 | 81 | 4 | 1,234 | 13 |

### Pump-and-dump-like pattern, main group

A jump with heavy activity that then crashed or trapped its holders. **It describes prices. It never means that a stock was manipulated.**

|  | main jumps | heavy activity | with the pattern | share | 95% range | share with weekly windows |
|---|---|---|---|---|---|---|
| train | 1,700 | 636 | 112 | 6.6% | 4.5% to 9.3% | 6.6% |
| tune | 1,001 | 445 | 79 | 7.9% | 5.2% to 11.5% | 8.0% |
| **together** | 2,701 | 1,081 | 191 | 7.1% | 5.3% to 9.1% | 7.1% |
| without late jumps | 2,645 | 1,043 | 174 | 6.6% | 4.9% to 8.5% | 6.6% |
| without cheap locked days | 2,667 | 1,047 | 175 | 6.6% | 4.9% to 8.5% | 6.6% |
| all excluded put back | 2,725 | 1,091 | 193 | 7.1% | 5.3% to 9.1% | 7.1% |

Judgement: enough cases. Apart from the main group, the pattern was seen in 41 cheap and 31 earlier jumps.

### With and without heavy activity

Crash, all jumps in the main rates:

|  | heavy activity | 95% range | no heavy activity | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 112 of 1,002: 11.2% | 7.3% to 16.5% | 142 of 1,381: 10.3% | 7.6% to 13.0% | +0.9 | -2.3 to +4.9 |
| tune | 40 of 481: 8.3% | 5.1% to 15.0% | 46 of 580: 7.9% | 1.7% to 24.0% | +0.4 | -10.3 to +5.1 |
| together | 152 of 1,483: 10.2% | 7.3% to 14.4% | 188 of 1,961: 9.6% | 6.3% to 14.1% | +0.7 | -2.6 to +3.8 |

Verdict for the first column: **no clear difference**.

Crash, main group only. The plan does not name this table. It was written before the first run:

|  | heavy activity | 95% range | no heavy activity | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 82 of 636: 12.9% | 8.1% to 19.4% | 117 of 1,064: 11.0% | 8.1% to 14.2% | +1.9 | -2.1 to +6.9 |
| tune | 34 of 445: 7.6% | 4.1% to 15.0% | 41 of 556: 7.4% | 1.4% to 22.7% | +0.3 | -9.6 to +4.8 |
| together | 116 of 1,081: 10.7% | 7.3% to 15.7% | 158 of 1,620: 9.8% | 6.1% to 15.0% | +1.0 | -2.5 to +4.5 |

Verdict for the first column: **no clear difference**.

Trapped, main group:

|  | heavy activity | 95% range | no heavy activity | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 48 of 636: 7.5% | 5.3% to 10.5% | 52 of 1,064: 4.9% | 3.5% to 6.5% | +2.7 | -0.1 to +5.8 |
| tune | 62 of 445: 13.9% | 8.8% to 23.4% | 67 of 556: 12.1% | 9.0% to 15.0% | +1.9 | -3.4 to +9.8 |
| together | 110 of 1,081: 10.2% | 7.2% to 14.2% | 119 of 1,620: 7.3% | 5.2% to 9.5% | +2.8 | -0.1 to +6.3 |

Verdict for the first column: **no clear difference**.

### Do trapped cases go with crashes? Main group

|  | trapped among crashes | 95% range | trapped among others | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 34 of 199: 17.1% | 11.7% to 24.3% | 66 of 1,501: 4.4% | 3.4% to 5.7% | +12.7 | +6.9 to +20.1 |
| tune | 34 of 75: 45.3% | 35.4% to 73.0% | 95 of 926: 10.3% | 7.3% to 14.0% | +35.1 | +24.6 to +61.5 |
| together | 68 of 274: 24.8% | 17.6% to 33.2% | 161 of 2,427: 6.6% | 4.7% to 8.7% | +18.2 | +11.5 to +25.8 |

Verdict for the first column: **higher**.

### Exit gap

Somebody decides to sell at the first close 10% or more below entry. The gap compares the first later day on which a sale was possible with the price of the decision.

|  | windows | fell 10%, so decides to sell | could sell | on the next day | no exit in the window | of these decided on its last day | middle gap | 95% range | worst gap | gaps worse than -10% | longest wait, days |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main, jumps | 2,706 | 1,898 | 1,893 | 1,785 | 5 | 5 | -0.7% | -1.1% to -0.4% | -53.0% | 52, 2.7% | 15 |
| main, matches | 12,012 | 6,296 | 6,260 | 6,188 | 36 | 32 | 0.0% | -0.1% to 0.1% | -42.8% | 66, 1.1% | 30 |
| cheap, jumps | 137 | 113 | 113 | 90 | 0 | 0 | -2.3% | -3.2% to -0.6% | -21.1% | 11, 9.7% | 30 |
| cheap, matches | 1,855 | 1,223 | 1,220 | 1,163 | 3 | 1 | 0.0% | -0.6% to 0.0% | -43.8% | 23, 1.9% | 15 |

### Stocks that stopped trading

We do not know why a stock stopped. These labels were worked out as if the data ended on 2021-12-31, so some are still open.

|  | windows | stopped | of these on a mass-stop day | stopped and crashed before | came back later | still open at the end of 2021 |
|---|---|---|---|---|---|---|
| jumps | 3,444 | 16 | 5 | 0 | 2 | 0 |
| matches | 16,813 | 55 | 11 | 5 | 9 | 0 |

Stopped, jumps against matches:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| all stops | 3,426 | 16 | too few to judge |  |  |  |  |
| without mass stops | 3,421 | 11 | too few to judge |  |  |  |  |

Verdict: **too few to judge**, and without mass stops **too few to judge**.

## 5. Breakdowns

**These are descriptions, not proof.** With so many lines, some look special by luck. Lines with fewer than 30 jumps or 30 bad endings are too few to judge, as the plan says. The tables by year show no ranges: a year has 4 quarters, and ranges from so few do not hold what they promise. The group `earlier` has only 9 quarters, so its range is rough.

### Crash by year of the jump

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| 2012 | 162 | 6 | too few to judge |  |  |  |  |
| 2013 | 176 | 10 | too few to judge |  |  |  |  |
| 2014 | 526 | 27 | too few to judge |  |  |  |  |
| 2015 | 436 | 65 | 14.9% |  | 4.0% | +10.9 |  |
| 2016 | 378 | 43 | 11.4% |  | 4.2% | +7.2 |  |
| 2017 | 431 | 33 | 7.7% |  | 2.2% | +5.5 |  |
| 2018 | 188 | 49 | 26.1% |  | 13.9% | +12.1 |  |
| 2019 | 72 | 17 | too few to judge |  |  |  |  |
| 2020 | 550 | 60 | 10.9% |  | 7.0% | +3.9 |  |
| 2021 | 507 | 25 | too few to judge |  |  |  |  |

### Crash by price on the jump day

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| under Rs 10 | 162 | 34 | 21.0% | 13.6% to 29.1% | 7.3% | +13.7 | +8.0 to +19.7 |
| Rs 10 to Rs 20 | 558 | 93 | 16.7% | 11.3% to 23.7% | 8.0% | +8.7 | +5.1 to +12.5 |
| Rs 20 to Rs 50 | 844 | 96 | 11.4% | 7.7% to 16.0% | 4.7% | +6.7 | +4.0 to +9.8 |
| Rs 50 to Rs 100 | 629 | 48 | 7.6% | 5.2% to 10.5% | 2.9% | +4.8 | +2.5 to +7.2 |
| Rs 100 and more | 1,233 | 64 | 5.2% | 2.8% to 8.8% | 2.9% | +2.2 | +0.8 to +4.0 |

### Crash by the stock's own rise in 30 days

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| under 75% | 2,785 | 262 | 9.4% | 6.3% to 13.6% | 4.6% | +4.9 | +3.3 to +6.6 |
| 75% to 100% | 578 | 61 | 10.6% | 7.3% to 15.6% | 3.8% | +6.7 | +4.2 to +10.3 |
| 100% and more | 63 | 12 | too few to judge |  |  |  |  |

### Crash by activity

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| heavy activity | 1,469 | 148 | 10.1% | 7.2% to 14.0% | 4.1% | +6.0 | +4.2 to +8.2 |
| no heavy activity | 1,957 | 187 | 9.6% | 6.3% to 14.1% | 4.6% | +4.9 | +3.2 to +6.9 |

### Crash by result group

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| main | 2,692 | 272 | 10.1% | 6.9% to 14.7% | 4.5% | +5.6 | +4.0 to +7.6 |
| cheap | 136 | 33 | 24.3% | 15.9% to 34.5% | 7.5% | +16.8 | +10.6 to +23.8 |
| earlier | 598 | 30 | 5.0% | 3.9% to 6.5% | 3.3% | +1.8 | -0.3 to +3.2 |

### Trapped, main group, by year of the jump

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| 2014 | 243 | 5 | too few to judge |  |  |  |  |
| 2015 | 413 | 16 | too few to judge |  |  |  |  |
| 2016 | 343 | 15 | too few to judge |  |  |  |  |
| 2017 | 404 | 24 | too few to judge |  |  |  |  |
| 2018 | 172 | 20 | too few to judge |  |  |  |  |
| 2019 | 62 | 7 | too few to judge |  |  |  |  |
| 2020 | 490 | 67 | 13.7% |  | 3.0% | +10.7 |  |
| 2021 | 466 | 43 | 9.2% |  | 2.9% | +6.3 |  |

### Trapped, main group, by price on the jump day

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| Rs 10 to Rs 20 | 332 | 52 | 15.7% | 10.5% to 20.2% | 5.6% | +10.1 | +6.8 to +12.9 |
| Rs 20 to Rs 50 | 666 | 62 | 9.3% | 6.4% to 12.6% | 2.7% | +6.6 | +4.1 to +9.6 |
| Rs 50 to Rs 100 | 527 | 47 | 8.9% | 6.3% to 11.9% | 1.4% | +7.6 | +5.4 to +10.1 |
| Rs 100 and more | 1,068 | 36 | 3.4% | 2.0% to 5.0% | 0.7% | +2.7 | +1.3 to +4.2 |

### Trapped, main group, by the stock's own rise in 30 days

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| under 75% | 2,146 | 148 | 6.9% | 5.0% to 9.1% | 1.8% | +5.1 | +3.5 to +6.9 |
| 75% to 100% | 404 | 33 | 8.2% | 4.9% to 11.7% | 2.6% | +5.5 | +2.3 to +9.3 |
| 100% and more | 43 | 16 | too few to judge |  |  |  |  |

### Trapped, main group, by activity

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| heavy activity | 1,030 | 87 | 8.4% | 6.2% to 11.5% | 2.2% | +6.3 | +4.0 to +9.2 |
| no heavy activity | 1,563 | 110 | 7.0% | 4.9% to 9.1% | 1.8% | +5.2 | +3.6 to +6.8 |

## 6. Other versions and other numbers

The locked run stays the main one. The last column says if the answer changes direction.

### Crash, all versions

| version | jumps compared | rate after jumps | rate of matches | difference, points | 95% range | train | tune | verdict | direction |
|---|---|---|---|---|---|---|---|---|---|
| main | 3,426 | 9.8% | 4.4% | +5.4 | +3.9 to +7.1 | +6.1 | +3.8 | higher after jumps | same |
| with corporate actions | 3,441 | 9.9% | 4.4% | +5.5 | +3.9 to +7.2 | +6.2 | +3.8 | higher after jumps | same |
| with demergers | 3,435 | 9.9% | 4.4% | +5.5 | +4.0 to +7.2 | +6.2 | +3.8 | higher after jumps | same |
| with price breaks | 3,438 | 9.8% | 4.4% | +5.4 | +3.9 to +7.1 | +6.1 | +3.8 | higher after jumps | same |
| with all excluded | 3,454 | 9.9% | 4.4% | +5.5 | +4.0 to +7.2 | +6.3 | +3.7 | higher after jumps | same |
| without late jumps | 3,317 | 9.3% | 4.3% | +5.0 | +3.4 to +6.8 | +5.9 | +3.0 | higher after jumps | same |
| without cheap locks | 3,352 | 9.5% | 4.3% | +5.2 | +3.7 to +6.9 | +5.9 | +3.4 | higher after jumps | same |
| stopped counts as crash | 3,426 | 10.2% | 4.7% | +5.6 | +4.0 to +7.3 | +6.3 | +4.0 | higher after jumps | same |
| stopped counts as crash without mass stops | 3,421 | 10.1% | 4.6% | +5.5 | +4.0 to +7.2 | +6.2 | +4.0 | higher after jumps | same |

### Trapped, main group, all versions

| version | jumps compared | rate after jumps | rate of matches | difference, points | 95% range | train | tune | verdict | direction |
|---|---|---|---|---|---|---|---|---|---|
| main | 2,593 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 | +3.9 | +8.6 | higher after jumps | same |
| with corporate actions | 2,606 | 7.7% | 2.0% | +5.7 | +4.2 to +7.3 | +4.0 | +8.5 | higher after jumps | same |
| with demergers | 2,600 | 7.7% | 2.0% | +5.7 | +4.2 to +7.4 | +4.0 | +8.5 | higher after jumps | same |
| with price breaks | 2,602 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 | +4.0 | +8.5 | higher after jumps | same |
| with all excluded | 2,616 | 7.7% | 2.0% | +5.7 | +4.2 to +7.4 | +4.1 | +8.4 | higher after jumps | same |
| without late jumps | 2,553 | 7.4% | 1.9% | +5.5 | +4.0 to +7.2 | +3.8 | +8.4 | higher after jumps | same |
| without cheap locks | 2,577 | 7.5% | 2.0% | +5.5 | +4.1 to +7.2 | +3.9 | +8.3 | higher after jumps | same |
| with weekly windows | 2,599 | 7.8% | 2.1% | +5.7 | +4.1 to +7.4 | +3.8 | +8.8 | higher after jumps | same |
| without silent windows | 2,584 | 7.6% | 1.9% | +5.7 | +4.2 to +7.4 | +4.0 | +8.6 | higher after jumps | same |

### Crash, the 7 sensitivity runs

| run | jumps compared | rate after jumps | rate of matches | difference, points | 95% range | train | tune | verdict | direction |
|---|---|---|---|---|---|---|---|---|---|
| base | 3,426 | 9.8% | 4.4% | +5.4 | +3.9 to +7.1 | +6.1 | +3.8 | higher after jumps | same |
| jump 0.4 | 4,315 | 8.9% | 4.6% | +4.3 | +3.0 to +5.7 | +4.9 | +3.0 | higher after jumps | same |
| jump 0.75 | 1,396 | 15.2% | 5.2% | +10.0 | +7.8 to +12.3 | +11.1 | +7.7 | higher after jumps | same |
| crash 0.3 | 3,426 | 23.4% | 11.1% | +12.3 | +10.1 to +14.7 | +13.2 | +10.5 | higher after jumps | same |
| crash 0.5 | 3,426 | 3.3% | 1.7% | +1.6 | +0.8 to +2.7 | +1.8 | +1.3 | higher after jumps | same |
| window 30 | 3,434 | 3.7% | 1.3% | +2.3 | +1.4 to +3.5 | +2.6 | +1.6 | higher after jumps | same |
| window 90 | 3,422 | 14.1% | 7.4% | +6.7 | +5.1 to +8.5 | +7.7 | +4.3 | higher after jumps | same |

### Trapped, main group, the sensitivity runs

The crash line plays no part in being trapped, so those two runs equal the base run.

| run | jumps compared | rate after jumps | rate of matches | difference, points | 95% range | train | tune | verdict | direction |
|---|---|---|---|---|---|---|---|---|---|
| base | 2,593 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 | +3.9 | +8.6 | higher after jumps | same |
| jump 0.4 | 3,267 | 6.4% | 2.1% | +4.3 | +3.1 to +5.8 | +2.9 | +6.6 | higher after jumps | same |
| jump 0.75 | 1,093 | 14.0% | 3.4% | +10.6 | +8.1 to +13.5 | +8.3 | +14.6 | higher after jumps | same |
| crash 0.3 | 2,593 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 | +3.9 | +8.6 | higher after jumps | same |
| crash 0.5 | 2,593 | 7.6% | 2.0% | +5.6 | +4.1 to +7.4 | +3.9 | +8.6 | higher after jumps | same |
| window 30 | 2,604 | 5.8% | 1.1% | +4.7 | +3.3 to +6.3 | +3.0 | +7.7 | higher after jumps | same |
| window 90 | 2,586 | 8.6% | 3.0% | +5.6 | +4.1 to +7.5 | +3.8 | +8.8 | higher after jumps | same |

## 7. The winners

Against the entry price, 60 trading days later. Higher means more than 5% up, lower more than 5% down.

|  | jumps compared | rate after jumps | 95% range | rate of matches | difference, points | 95% range  | jumps |
|---|---|---|---|---|---|---|---|
| higher | 3,426 | 39.8% | 35.0% to 43.8% | 44.9% | -5.1 | -8.3 to -1.6 | 1,363 |
| about the same | 3,426 | 13.1% | 11.7% to 14.4% | 17.9% | -4.8 | -6.7 to -3.0 | 450 |
| lower | 3,426 | 47.1% | 42.4% to 52.5% | 37.2% | +9.9 | +7.1 to +12.5 | 1,613 |

|  | middle jump | 95% range | middle match | 95% range  | jump minus its own matches, middle, points | 95% range   | average jump | average match | largest jump |
|---|---|---|---|---|---|---|---|---|---|
| return after 60 days | -2.9% | -6.9% to 0.0% | 2.1% | -1.7% to 5.6% | -8.9 | -10.6 to -7.0 | 6.6% | 8.7% | 871% |
| highest close on the way | 17.4% | 14.4% to 20.6% | 18.5% | 14.2% to 22.8% | -5.7 | -7.5 to -3.8 | 30.7% | 28.8% | 871% |

Middle return after 60 days: train -4.8%, tune 1.3%. An average can be far above the middle, because a few stocks rise very much. If a stock stopped trading, its last price is used, which can look better than it was.

## 8. Does it hold?

### Fake jumps

**What this can and cannot show.** It shows if our calculation makes up a difference. It cannot show if jump stocks differ from their matches in some other way, because fakes and matches come from the same pool.

For each used jump, one ordinary stock of the same day is treated as a jump. Done 20 times. The difference should be near zero. Our comparison is not biased by the line in the plan.

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| crash, first set | 3,389 | 113 | 3.3% | 1.7% to 6.2% | 3.6% | -0.2 | -0.8 to +0.3 |
| trapped, first set, main group | 2,590 | 27 | too few to judge |  |  |  |  |

- average crash difference over all sets: -0.0 points. 0 of 20 ranges leave out zero
- average trapped difference: +0.0 points. 1 of 20 ranges leave out zero
- middle 60-day return in the first set: 3.8% for the fake jumps and 2.8% for their matches

### Similar swings before the rise

**This planned check looks only at days before the rise.** Swings during the rise are another matter. See part 14.

Only matches whose daily price swings before the rise were within 1.5 times of the jump stock's. 12,325 of 17,154 matches pass.

Crash:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 2,291 | 238 | 10.4% | 7.5% to 13.7% | 4.7% | +5.7 | +3.6 to +7.8 |
| tune | 1,039 | 82 | 7.9% | 3.3% to 19.1% | 4.3% | +3.6 | +2.5 to +5.0 |
| **together** | 3,330 | 320 | 9.6% | 6.8% to 13.4% | 4.6% | +5.0 | +3.5 to +6.7 |

Verdict: **higher after jumps**.

Trapped, main group:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 1,550 | 77 | 5.0% | 3.9% to 6.4% | 1.4% | +3.6 | +2.5 to +5.0 |
| tune | 930 | 102 | 11.0% | 8.5% to 14.3% | 2.7% | +8.2 | +6.5 to +10.9 |
| **together** | 2,480 | 179 | 7.2% | 5.5% to 9.2% | 1.9% | +5.3 | +3.9 to +7.0 |

Verdict: **higher after jumps**.

### Leaving out each year

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| without 2012 | 3,264 | 329 | 10.1% | 7.2% to 14.1% | 4.5% | +5.6 | +4.1 to +7.4 |
| without 2013 | 3,250 | 325 | 10.0% | 7.0% to 14.2% | 4.3% | +5.7 | +4.2 to +7.5 |
| without 2014 | 2,900 | 308 | 10.6% | 7.3% to 15.1% | 4.7% | +5.9 | +4.2 to +7.8 |
| without 2015 | 2,990 | 270 | 9.0% | 6.1% to 13.3% | 4.4% | +4.6 | +3.3 to +6.2 |
| without 2016 | 3,048 | 292 | 9.6% | 6.7% to 13.7% | 4.4% | +5.2 | +3.6 to +7.0 |
| without 2017 | 2,995 | 302 | 10.1% | 7.0% to 14.5% | 4.7% | +5.4 | +3.9 to +7.2 |
| without 2018 | 3,238 | 286 | 8.8% | 6.1% to 12.6% | 3.8% | +5.0 | +3.5 to +6.7 |
| without 2019 | 3,354 | 318 | 9.5% | 6.6% to 13.3% | 4.2% | +5.3 | +3.8 to +7.0 |
| without 2020 | 2,876 | 275 | 9.6% | 7.1% to 12.7% | 3.9% | +5.7 | +4.0 to +7.6 |
| without 2021 | 2,919 | 310 | 10.6% | 7.4% to 14.9% | 4.9% | +5.7 | +4.0 to +7.6 |

Leaving out one of the 107 months in turn moves the difference only between +4.9 points (without 2015-12) and +5.6 points (without 2021-05).

### Other ways to draw the range

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| by quarter, the main one | 3,426 | 335 | 9.8% | 6.9% to 13.6% | 4.4% | +5.4 | +3.9 to +7.1 |
| by half-year | 3,426 | 335 | 9.8% | 6.9% to 13.5% | 4.4% | +5.4 | +3.8 to +7.4 |
| by month | 3,426 | 335 | 9.8% | 7.2% to 12.9% | 4.4% | +5.4 | +3.9 to +7.1 |
| by stock | 3,426 | 335 | 9.8% | 8.7% to 10.9% | 4.4% | +5.4 | +4.4 to +6.4 |

### Jumps that had to wait out the 61 days

108 jumps waited, and 108 of them are in the main rates. Their rise had begun long before. Without them:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 2,307 | 239 | 10.4% | 7.5% to 13.7% | 4.5% | +5.9 | +3.9 to +8.0 |
| tune | 1,011 | 82 | 8.1% | 3.4% to 19.6% | 4.3% | +3.8 | +2.6 to +5.2 |
| **together** | 3,318 | 321 | 9.7% | 6.8% to 13.5% | 4.4% | +5.3 | +3.8 to +6.9 |

Verdict: **higher after jumps**. For trapped, main group: +5.2 points, **higher after jumps**.

### Matches that jump themselves

2,542 of 16,813 used matches started a jump of their own inside their window. They stay in, because nobody could know that on the day.

## 9. Our guesses against the results

| question | guessed | guess | result | our guess was |
|---|---|---|---|---|
| crash rate of all jumps | before the rules were locked | 5.0% to 20.0% | 9.9% | right |
| trapped rate of all main jumps | before the rules were locked | 2.0% to 15.0% | 8.5% | right |
| jumps that cannot be bought | before the rules were locked | 0.0% to 10.0% | 0.7% | right |
| stocks that stop inside the window | before the rules were locked | 0.0% to 3.0% | 0.5% | right |
| crash rate of the matches | before the rules were locked | 2.0% to 8.0% | 4.4% | right |
| share with the pattern | before the rules were locked | 5.0% to 20.0% | 7.1% | right |
| crash, jumps minus matches | in the plan | +3.0 to +10.0 | +5.4 | right |
| the same with similar swings | in the plan | +2.0 to +8.0 | +5.0 | right |
| fake jumps, average difference | in the plan | -0.5 to +0.5 | -0.0 | right |
| trapped, jumps minus matches | in the plan | +1.0 to +8.0 | +5.6 | right |
| jumps that waited out the 61 days | in the plan | 50 to 250 | 108 | right |
| jumps higher after 60 days | in the plan | 30.0% to 42.0% | 39.8% | right |
| matches higher after 60 days | in the plan | 33.0% to 45.0% | 44.9% | right |
| middle 60-day return of jumps | in the plan | -12.0% to -2.0% | -2.9% | right |
| middle highest close of jumps | in the plan | 10.0% to 22.0% | 17.4% | right |
| trapped jumps in train, main group | in the plan | 60 to 250 | 100 | right |
| crashed jumps in train | in the plan | 150 to 400 | 254 | right |
| stops still open, among used jumps | in the plan | 0 to 10 | 0 | right |

We do not take credit for this. Most of the ranges were wide, and many were written when jump counts were known.

**What would have shown us wrong,** written before the results:

| claim | it is wrong if | we found | sign went off |
|---|---|---|---|
| crashes after jumps are common | the crash rate is under 5% | 9.9% | no |
| holders can get trapped | the trapped rate is under 2%, with and without weekly windows | 8.5%, with weekly 8.6% | no |
| trapped cases go with crashes | the trapped rate is the same or lower among crashes | +18.2 points | no |
| crashes are more common after jumps | the range touches zero, or train and tune disagree | +3.9 to +7.1 points | no |
| trapped cases are more common after jumps | the range touches zero, or train and tune disagree | +4.1 to +7.4 points | no |
| it is not only because jumpy stocks move more | the range with similar swings touches zero | +3.5 to +6.7 points | no |
| it is not one lucky year | leaving out one year moves the range onto zero | no year does | no |
| the calculation adds no difference of its own | fake jumps show a difference | -0.0 points on average | no |
| the answer is reliable | it changes direction when jumps are put back | no version does | no |
| heavy activity goes with bad endings | the rate is the same or lower after heavy activity | crash +0.7 (-2.6 to +3.8), trapped +2.8 (-0.1 to +6.3) points | no. **But the claim is not supported:** the ranges hold zero |

## 10. Is there enough for a model?

| outcome | bad in train | needed | bad in tune | needed  | enough |
|---|---|---|---|---|---|
| crash | 254 of 2,383 | 100 | 86 of 1,061 | 30 | yes |
| trapped | 100 of 1,700 | 100 | 129 of 1,001 | 30 | yes |

**Only just enough:** trapped in train has exactly the number that the plan asks for. One case fewer, and the answer would be no.

## 11. Limits, worst first

1. **Jumps and matches are not alike.** They match on turnover and price only. A difference is not proof that the jump caused it. Jump stocks also swing more during the rise. See part 14.
2. **The evidence is thinner than 3,426 jumps.** It comes from 37 quarters, and tune from 7. 43 of the 86 crashes in tune come from one quarter, 2020-Q1.
3. **The 95% ranges are somewhat too narrow,** most of all those of tune.
4. **The rules were changed twice after jumps had been counted,** though before any outcome was known.
5. **Price limits are worked out, not given.** Trapped results depend on them, most of all under Rs 10.
6. **Nobody knows why a stock stopped.** Silence can be a failure, a merger or a pause. Two suppliers could not be compared for most stopped companies.
7. **Entry and exit are on paper.** They use closing prices, any amount and no costs.
8. **Left-out jumps may differ from the others.** The versions above show them put back.
9. **Labels end with 2021.** A stop that is open here may have been a pause.
10. **The clean data was built with all years.** A price factor or an added row without a trade can hint at later years. Factors cancel out in a return, and such rows are cut off before anything is worked out.
11. **Many lines, much luck.** The breakdowns are descriptions.

## 12. Checks

Gate: **PASSED**. It is about correctness, not about a nice result.

- yes: the plan (commit `daeafaa`, 2027-01-01T13:04:34+05:30) came before the first run (2027-01-01T07:34:40+00:00) and was not changed since
- yes: all 3,497 jumps are accounted for and the numbers add up
- yes: the second method agrees on all 20,651 windows: 0 differences
- yes: the second method gives the same main and trapped result
- yes: both builds give identical files: added_later.json, jump_outcomes.parquet, match_outcomes.parquet, results.json
- yes: the 95% range holds the truth in at least 90% of made-up histories: the lowest is 90.8%
- yes: no sealed data was used: the last price is from 2021-12-31, and the sealed part starts on 2022-01-01

### The second method

Separate code, written from `definitions.md`, that imports nothing from the project.

| answer | jumps compared | different | matches compared | different  |
|---|---|---|---|---|
| result group | 3,497 | 0 | 17,154 | 0 |
| status | 3,497 | 0 | 17,154 | 0 |
| entry day | 3,497 | 0 | 17,154 | 0 |
| other action | 3,497 | 0 | 17,154 | 0 |
| demerger | 3,497 | 0 | 17,154 | 0 |
| price break | 3,497 | 0 | 17,154 | 0 |
| crashed | 3,472 | 0 | 17,130 | 0 |
| crash day | 3,472 | 0 | 17,130 | 0 |
| trapped | 3,472 | 0 | 17,130 | 0 |
| no trade only run | 3,472 | 0 | 17,130 | 0 |
| stop status | 3,497 | 0 | 17,154 | 0 |
| mass stop | 3,497 | 0 | 17,154 | 0 |
| exit status | 3,472 | 0 | 17,130 | 0 |
| exit gap | 3,472 | 0 | 17,130 | 0 |
| weekly | 3,472 | 0 | 17,130 | 0 |
| weekly or silent | 3,472 | 0 | 17,130 | 0 |
| return at end | 3,472 | 0 | 17,130 | 0 |

It draws its own ranges with other random numbers, so they may differ a little:

| result | project | second method | jumps |
|---|---|---|---|
| main | +5.4 (+3.9 to +7.1) | +5.4 (+3.9 to +7.1) | 3,426 |
| trapped | +5.6 (+4.1 to +7.4) | +5.6 (+4.1 to +7.4) | 2,593 |

### The 95% ranges on made-up data

1,000 made-up histories of 38 quarters for each line, with 1,000 draws each. The goal is 95%, and the pass mark was 90%.

| made-up history | true difference, points | our range holds it | if single jumps were used | our range lies above zero |
|---|---|---|---|---|
| calm | +7.0 | 95.1% | 95.5% | 100.0% |
| waves inside quarters | +7.0 | 93.1% | 81.2% | 100.0% |
| waves that cross quarters and bring more jumps | +7.5 | 90.8% | 84.9% | 100.0% |
| no true difference, with waves | +0.0 | 93.9% | 68.7% | 2.9% |

The fourth column shows why single jumps would be wrong: with waves, that range is too narrow. In the last line the truth is zero, so its last column shows false alarms. Our own ranges are a little too narrow as well. So a range that only just misses zero is weak evidence.

## 13. Charts and cases

- [crash jumps and matches](phase4_charts/1_crash_jumps_and_matches.png)
- [crash by year](phase4_charts/2_crash_by_year.png)
- [trapped](phase4_charts/3_trapped.png)
- [exit gaps](phase4_charts/4_exit_gaps.png)
- [returns](phase4_charts/5_returns.png)

20 cases for the eye are in [phase4_cases](phase4_cases) and `phase4_manual_check.csv`. **The owner has not checked them yet.**

## 14. Added later

**Everything here was thought of after the first run,** mostly by the reviewer. It cannot support a main claim. The first report is kept in `phase4_first_run/`. Every planned number is the same as in the first run. Code compared them.

### Matches that swung as much during the rise

New matches were drawn by the locked rule, but only among stocks whose daily swings over the same 30 days were within 1.25 times of the jump stock's. 13,934 matches. Crash:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 2,199 | 226 | 10.3% | 7.3% to 13.8% | 6.2% | +4.1 | +2.0 to +6.1 |
| tune | 1,012 | 79 | 7.8% | 3.2% to 19.1% | 4.7% | +3.2 | +2.0 to +4.2 |
| **together** | 3,211 | 305 | 9.5% | 6.6% to 13.5% | 5.7% | +3.8 | +2.3 to +5.3 |

Trapped, main group:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 1,532 | 77 | 5.0% | 3.9% to 6.5% | 1.5% | +3.6 | +2.5 to +4.9 |
| tune | 920 | 103 | 11.2% | 8.4% to 15.4% | 2.4% | +8.8 | +6.2 to +12.9 |
| **together** | 2,452 | 180 | 7.3% | 5.5% to 9.5% | 1.8% | +5.5 | +3.9 to +7.5 |

Verdict for crashes: **higher after jumps**, for trapped: **higher after jumps**. This check may take away too much, because the jump itself makes its own swings larger.

| daily swings | middle jump | middle match |
|---|---|---|
| before the rise | 3.4% | 3.2% |
| during the rise | 4.8% | 3.1% |

### Two kinds of heavy activity

Heavy activity means 3 times the normal turnover, **or** 5 or more days locked at the upper limit. Main group, trapped, by turnover alone:

|  | turnover 3x | 95% range | turnover below 3x | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 31 of 574: 5.4% | 3.6% to 7.9% | 69 of 1,126: 6.1% | 4.7% to 7.9% | -0.7 | -2.9 to +1.7 |
| tune | 35 of 360: 9.7% | 4.9% to 18.8% | 94 of 641: 14.7% | 11.0% to 18.9% | -4.9 | -11.2 to +3.4 |
| together | 66 of 934: 7.1% | 4.7% to 10.3% | 163 of 1,767: 9.2% | 6.8% to 11.8% | -2.2 | -5.0 to +0.9 |

Verdict for the first column: **no clear difference**.

Trapped, by locked days alone:

|  | 5+ locked days | 95% range | fewer locked days | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 28 of 85: 32.9% | 24.6% to 42.1% | 72 of 1,615: 4.5% | 3.4% to 5.7% | +28.5 | +20.4 to +37.1 |
| tune | 44 of 123: 35.8% | 28.6% to 44.6% | 85 of 878: 9.7% | 6.9% to 12.9% | +26.1 | +20.0 to +33.1 |
| together | 72 of 208: 34.6% | 29.0% to 40.7% | 157 of 2,493: 6.3% | 4.7% to 8.1% | +28.3 | +23.1 to +34.1 |

Verdict for the first column: **higher**.

Crash, all jumps in the main rates, by turnover alone:

|  | turnover 3x | 95% range | turnover below 3x | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 93 of 895: 10.4% | 6.7% to 15.3% | 161 of 1,488: 10.8% | 8.0% to 13.9% | -0.4 | -3.4 to +3.1 |
| tune | 29 of 377: 7.7% | 5.0% to 12.6% | 57 of 684: 8.3% | 2.1% to 24.6% | -0.6 | -14.0 to +5.8 |
| together | 122 of 1,272: 9.6% | 6.8% to 13.4% | 218 of 2,172: 10.0% | 6.6% to 14.9% | -0.4 | -4.6 to +3.1 |

Verdict for the first column: **no clear difference**.

Crash, by locked days alone:

|  | 5+ locked days | 95% range | fewer locked days | 95% range  | difference, points | 95% range   |
|---|---|---|---|---|---|---|
| train | 35 of 172: 20.3% | 11.5% to 31.5% | 219 of 2,211: 9.9% | 7.2% to 13.0% | +10.4 | +2.7 to +19.7 |
| tune | 19 of 148: 12.8% | 6.7% to 25.5% | 67 of 913: 7.3% | 2.4% to 18.7% | +5.5 | +1.8 to +10.0 |
| together | 54 of 320: 16.9% | 11.1% to 25.4% | 286 of 3,124: 9.2% | 6.4% to 12.8% | +7.7 | +3.4 to +13.9 |

Verdict for the first column: **higher**.

### Trapped, but not below entry

Of the 229 trapped main jumps, 105 were not below the entry price on the third blocked day of their first trap. Counting only holders who were below it then:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 1,637 | 52 | 3.2% | 2.2% to 4.5% | 0.9% | +2.3 | +1.4 to +3.5 |
| tune | 956 | 57 | 6.0% | 4.5% to 8.2% | 1.0% | +4.9 | +3.7 to +6.6 |
| **together** | 2,593 | 109 | 4.2% | 3.1% to 5.4% | 0.9% | +3.3 | +2.3 to +4.4 |

Some were trapped again later. Counting holders who were below entry in any of their traps:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 1,637 | 57 | 3.5% | 2.5% to 4.8% | 0.9% | +2.6 | +1.7 to +3.8 |
| tune | 956 | 61 | 6.4% | 4.8% to 8.9% | 1.1% | +5.3 | +4.0 to +7.1 |
| **together** | 2,593 | 118 | 4.6% | 3.5% to 5.8% | 1.0% | +3.6 | +2.6 to +4.7 |

The first locked day of these runs, by price limit: 10% limit: 7, 2% limit: 7, 5% limit: 215. A stock with a small limit is blocked sooner.

### Only the first jump of each stock

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| train | 981 | 77 | 7.8% | 5.6% to 10.9% | 4.3% | +3.6 | +1.9 to +5.5 |
| tune | 222 | 18 | too few to judge |  |  |  |  |
| **together** | 1,203 | 95 | 7.9% | 5.8% to 10.8% | 4.5% | +3.4 | +1.8 to +5.1 |

### A few quarters carry much of it

The 5 strongest quarters (2015-Q4, 2017-Q4, 2015-Q3, 2018-Q1, 2016-Q1) give 42% of the difference. Without them:

|  | jumps compared | bad | rate after jumps | 95% range | rate of matches | difference, points | 95% range  |
|---|---|---|---|---|---|---|---|
| without them | 2,862 | 217 | 7.6% | 5.3% to 11.5% | 3.9% | +3.7 | +2.8 to +4.7 |

In tune, 43 of 86 crashes come from the 55 jumps of 2020-Q1.

### How good are ranges from fewer quarters?

How often the range holds the truth on made-up data. One year has 4 quarters, tune has 7, and the trapped main group has 28.

| quarters | calm | waves inside quarters | waves that cross quarters and bring more jumps | no true difference, with waves |
|---|---|---|---|---|
| 4 | 78.9% | 77.6% | 72.9% | 79.4% |
| 7 | 86.0% | 86.9% | 80.3% | 85.8% |
| 28 | 93.7% | 92.0% | 88.4% | 91.6% |
