# Phase 6 in simple words

Phase 5 wrote a card with 20 facts for each jump. Phase 6 asks: **can a person say with one look which jumps were riskier for a
buyer?** Machine learning comes later, and it must beat this.

All numbers come from `reports/phase6_rule.md`. They cover 2012 to 2021. The years from 2022 on are still sealed.

## The rule: rule-v1

Look at the price of **one share** in rupees on the evening of the jump day.

| price of one share | risk of a crash | crashed, 2015 to 2019 | crashed, 2020 and 2021 |
|---|---|---|---|
| under Rs 20 | **high** | 77 of 291, 26.5% | 36 of 232, 15.5% |
| Rs 20 to under Rs 80 | **medium** | 83 of 599, 13.9% | 30 of 364, 8.2% |
| Rs 80 or more | **low** | 50 of 625, 8.0% | 20 of 465, 4.3% |

A crash is a close 40% or more below the entry price within 60 trading days. In 2015 to 2019 the lines were learned again
before each year, so the last line was Rs 80 there as well.

**When may you use it?** Only for a less traded Indian stock that has just risen by 50% or more in 30 trading days, and by 50
points more than the market. For any other stock it says nothing.

**What it does not say**

- Even in the high group **most jumps did not crash**: about 3 of 4 in the older years, and 5 of 6 in the newer ones
- The percentages are no promise. They were much lower in 2020 and 2021 than before. Only the **order** held: cheap, middle, dear
- Cheap shares crash more often **also without a jump**. Among similar stocks that did not jump, 8.0% crashed between Rs 10 and
  Rs 20, and 2.9% from Rs 100 up (Phase 4). So part of the rule is simply "cheap shares are wilder"
- It never says that somebody manipulated a stock

## Words you need

| word | meaning |
|---|---|
| **rule** | a few facts and lines that a person can check without a computer |
| **learning** | finding the lines, here Rs 20, 40, 80 and 200, from older jumps |
| **walking forward** | learn on all years before 2015, test on 2015. Then learn on all before 2016, test on 2016. And so on |
| **main score** | sort the jumps of a year by risk and take the riskiest 20%. Which share of all crashes is in there? Luck gives 20% |
| **shuffling** | mixing up which jump crashed. A rule must then fall back to luck |
| **frozen** | saved in Git with a tag, and never changed again |
| **train, tune** | jumps of 2012 to 2019, and of 2020 and 2021 |

## How the rule was chosen

Four rules were allowed, no more. They were written down before any was worked out.

| | rule | crashes found in the riskiest 20% | 95% range |
|---|---|---|---|
| R0 | everybody the same | 20.0% | |
| R1 | share price only | **36.4%** | 30.1% to 41.9% |
| R2 | nine boxes: size of the rise, and how busy the trading was | 27.3% | 18.4% to 30.1% |
| R3 | points card with four facts | 37.5% | 31.3% to 42.7% |

R3 is 1.1 points better than R1. The plan said: within 2 points take the simpler one. So **R1** was chosen. It needs one
look at a price. R3 needs a spreadsheet. It was a close call.

Then R1 was frozen, and we opened 2020 and 2021 **one time**: **36.2%** of the crashes were in the riskiest 20%, with a range
of 25.9% to 53.6%. Without the jumps around the Covid crash it was 43.4% (30.1% to 58.8%), from only 42 crashes.

## Two real jumps, step by step

Both were drawn by lot in Phase 4, and both are from the years the rule learned from. So they are examples, not a test.

### INDBANK, 23 January 2018

1. **May we use the rule?** The stock had risen 61.3% in 30 trading days, and the middle small stock 5.0%. Both conditions hold.
2. **The rule.** One share cost **Rs 33.55**. That is between Rs 20 and Rs 80: **medium risk**.
3. **The card for being trapped.** Upper-locked days in the rise: 0, so 0 points. Its normal trading was 0.44 times that of the
   middle small stock. That is not under 0.2, so 0 points. Together **0 points: low risk**.
4. **For comparison, the points card R3** that was not chosen. Price under Rs 30? No. Usual daily swing of 4% or more? No, 2.7%.
   Trading under 0.2 times? No. Rise of 65% or more? No, 61.3%. So 0 of 4 points: low risk.
5. **What happened?** INDBANK **crashed**: on 8 March 2018 it closed more than 40% below the entry price.

So the rule said "medium", and the card said "low". **A crash can come from any group.** In the test years 50 of 210 crashes came
from the low group.

### KEMROCK, 27 August 2014

1. **May we use the rule?** It had risen 54.3%. It is in our list of jumps, so it also beat the market by 50 points.
2. **The rule.** One share cost **Rs 47.90**: **medium risk**.
3. **The card for being trapped.** It was upper-locked on **10** days of the rise, so 1 point. Its normal trading was 0.36 times
   that of the middle small stock, which is not under 0.2, so 0 points. Together **1 point: medium risk**.
4. **R3, for comparison.** Price under Rs 30? No. Swing of 4% or more? Yes, 4.2%. Trading under 0.2 times? No. Rise of 65% or
   more? No. So 1 of 4 points: medium risk.
5. **What happened?** KEMROCK did not crash by our rule, but holders were **trapped** in days on which nobody could sell.

Try it yourself:

```powershell
uv run exitrisk rule --fact raw_price=33.55
uv run exitrisk rule --fact upper_locked_days=10 --fact turnover_vs_market=0.36
```

## Three things that are easy to get wrong

- **"It held up" is a weak sentence.** Our plan asked only for more than 20%, and more crashes in the high group than in the low
  one. We tried it with mixed-up endings: pure luck passes that test in **669 of 1,000** tries. The better sign is that the
  whole range lies above 20%
- **The old scores are flattering.** We had already seen in Phases 4 and 5 that cheap jumps crash more often, also in 2020 and
  2021. A true test needs years that nobody has looked at. That is 2022 and later
- **"Trapped" is mostly about narrow price limits.** 97% of trapped jumps were first locked at a limit of 2% or 5%. So a stock may be
  called trapped because its limit is narrow, and not because it fell more. See `reports/phase5b_checks.md`

## What we may say, and what we may not

| fine | not fine |
|---|---|
| "Among sharp rises of 2012 to 2021, cheap shares crashed more often" | "Cheap shares will crash" |
| "The riskiest 20% by price held 36% of the crashes" | "The rule is right in 36% of cases" |
| "The order held in 2020 and 2021" | "The rule works" or "it is proven" |
| "Models must now beat this rule" | "High risk means that somebody manipulated the stock" |

## Your job

Take three jumps from `reports/phase4_manual_check.csv`. Look at the chart, guess the share price, and say the group aloud. Is the
rule easy enough for a person?
