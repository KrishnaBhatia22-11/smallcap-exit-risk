# Phase 4: the plan, written before any result

Written on 2027-01-01, with rules version `1.1.0` (tag `definitions-v1.1.0`). When this was written and committed, **no
outcome of a real jump had been calculated**. Seen so far: the number of jumps, their marks and their matches.

The plan, all code and all tests are committed before the first real run. Every output names that commit. This page is
not changed after the first run. Anything thought of later goes into a part called "Added later" in the report, and can
never support a main claim.

## The question

Do stocks crash more often after a jump than similar stocks that did not jump?

We compare. We do not say that a jump causes a crash, that anybody manipulated a stock, or that we can predict.

## Data

- **Train and tune only,** jumps from 2012 to 2021. Nothing after 2021-12-31 is used.
- The command first makes a copy of the clean data that ends on 2021-12-31, and works from that copy alone.
- **The stop, came-back and mass-stop labels are worked out again** as if 2021-12-31 were the end of the data. The saved
  labels know what happened until October 2026. Stops that are not confirmed by then stay open and are counted.
- The clean data adds a marked row for a day without a trade only if the stock traded again later. So a row at the end
  of 2021 can give away a trade in 2022. All such rows after a stock's last trade are cut off.

## A. Main result

**Crash rate of the jumps minus the average crash rate of their matches,** with the base rules, and only for jumps
that are in the main rates and still have a usable match. Each jump counts once. Its matches are averaged first.

We say **"higher after jumps"** only if both are true:

1. the 95% range of the difference is above zero
2. the difference is above zero in train and in tune

"Lower after jumps" needs the opposite of both. Everything else is **"no clear difference"**.

## B. Second results

| result | for whom |
|---|---|
| trapped, jumps minus matches, same wording rule as A | main group, weekly windows out |
| trapped counts of the cheap group | apart, with its rate |
| trapped counts of the earlier group | **counts only, never a rate** (open decision 45) |
| share of jumps with the pump-and-dump-like pattern | main group |
| crash rate with and without heavy activity | all jumps in the main rates |
| trapped rate with and without heavy activity | main group |
| trapped rate among jumps that crashed and among the others | main group |
| exit gap: middle, worst, share worse than -10%, and holders with no exit | main group. Cheap apart |
| stopped stocks, and crash rate if each stop were a crash | with and without mass stops |

Main, cheap and earlier trapped results are never added together.

**"Too few to judge"** is written in place of a verdict if fewer than 30 jumps are behind a number, or if fewer than 30 of
the jumps had the bad ending. The counts are shown anyway.

## C. How sure are we?

- Jumps come in waves, and their 60-day windows overlap. So they are not separate pieces of evidence.
- **95% ranges come from resampling whole calendar quarters,** by the jump day: 10,000 times, seed 20270101. Quarters are
  drawn with replacement, as many as there are. The range goes from the 2.5% to the 97.5% point. Each jump stays
  together with its matches.
- The main result also gets ranges by resampling half-years, months and stocks.
- The main result is shown again without each year in turn, and without each month in turn.
- Tune has only 7 quarters. Its own range is rough. We use tune for the direction, as A says.

**Check of the method.** Before it is trusted, the range is tried on made-up jumps whose true difference is known: 1,000
made-up histories in each of four cases: calm, waves inside quarters, waves that cross quarters and bring more jumps,
and no true difference. It should hold the truth in about 95% of them. **It works if it holds the truth in at least 90%
in every case.** With about 38 quarters a little under 95% is normal.

**Seen on made-up data while writing the code, before any real result:** the range held the truth in about 91% to 94% of the
histories. The lowest was with waves that cross quarters. So our "95%" ranges are a little too narrow. A range that only
just misses zero is weak evidence, and we will say so. The range by half-years is there for this reason.

## D. Planned extra checks

None of these changes a rule or replaces the main result.

1. **Similar swings.** Do jumpy stocks simply move more? The main result again, with only those matches whose daily
   price swings were within 1.5 times of the jump stock's. The swing is the standard deviation of the daily moves of the
   adjusted close over days t-89 to t-30. A day without a trade is a move of 0. At least 30 moves must be known.
2. **Jumps that waited.** Open decision 44 keeps the rule for late jumps. We count jumps whose stock was already in a
   jump on its last traded day before, could have had one, but was still inside the 61 days. The main result is shown
   without them.
3. **Fake jumps.** For each used jump, one ordinary stock is drawn at random on the same day: one that could have been a
   match. It is treated as a jump and gets matches by the same rule. The difference should be near zero. This is done 20
   times with fixed seeds. The first set is the main one. **We call our comparison biased** if the average difference
   of the 20 sets is more than 1 point away from zero, or if more than 4 of the 20 ranges leave out zero.
4. **Matches that jump themselves** inside their window are counted. They make the difference look smaller.

## E. The other side

A risk study must not hide the winners. For jumps and for matches, from the entry price:

- **higher** after 60 trading days: more than 5% up. **Lower**: more than 5% down. **About the same**: in between
- the middle 60-day return
- the largest further rise: the highest close in the window against the entry price
- how much better or worse each jump did than the average of its matches

If a stock stopped trading, its last price is used. That can look better than it was, so stopped stocks are counted next
to it.

## Breakdowns

By year, price on the jump day, size of the stock's own rise, heavy activity, and result group. **These are descriptions.**
With so many lines, some will look special by luck. None can support a main claim.

- price: under Rs 10, 10 to 20, 20 to 50, 50 to 100, 100 and more
- own rise: 50% to 75%, 75% to 100%, 100% and more

## Result versions and sensitivity runs

All versions of rule 19 and rule 26, stopped counted as a crash, weekly windows in, silent windows out, and the 7 runs of
rule 22. The locked run stays the main one. The report says which of them change the direction of the answer.

## F. Is there enough for a model in Phase 7?

An outcome needs at least **100 bad cases in the usable train jumps and 30 in tune**. With fewer, we describe it and build
no model. The bad cases are counted in the main version: crashes for all jumps in the main rates, trapped for the main
group without weekly windows.

## Proofs

1. A second program, written from `definitions.md`, works out every window again. It imports nothing from the project.
2. The result files are built twice and must be identical.
3. Every jump is accounted for, and the numbers add up.
4. 20 cases are drawn and compared with the rules by eye: 5 that only crashed, 5 that were only trapped, 5 with both and
   5 with neither, from the main group of train and tune, seed 20270101. If a kind has fewer than 5, all of them.
5. A fresh reviewer tries to show that the result is wrong, and puts at least 20 mistakes into a copy of the code.

## Our new guesses

The older guesses in `expected_results.md` stay as they are. These are for new questions only. All are weak.

| question | guess |
|---|---|
| crash rate of jumps minus that of their matches | +3 to +10 points |
| the same with similar swings only | +2 to +8 points |
| fake jumps, average of 20 sets | -0.5 to +0.5 points |
| trapped, jumps minus matches, main group | +1 to +8 points |
| jumps that waited out the 61 days | 50 to 250 |
| jumps higher after 60 days | 30% to 42% |
| matches higher after 60 days | 33% to 45% |
| middle 60-day return of jumps | -12% to -2% |
| middle largest further rise of jumps | +10% to +22% |
| trapped cases in usable train jumps, main group | 60 to 250 |
| crash cases in usable train jumps | 150 to 400 |
| stops that stay open at the end of 2021, among used jumps | 0 to 10 |

## What would show that we are wrong

Everything in `expected_results.md`, and:

- **"Crashes are more common after jumps"** fails if the range touches zero, or train and tune disagree.
- **"It is not only because jumpy stocks move more"** fails if the difference with similar swings has a range that touches
  zero.
- **"It is not one lucky year"** fails if leaving out a single year moves the range onto zero.
- **The comparison itself** is in doubt if fake jumps show a difference.
- **Any claim** is in doubt if it changes direction when the jumps we left out are put back.
