# Phase 5B: answers to two outside reviews

Date: 2027-01-01. The owner approved this part in advance. It is committed locally and not pushed.

## Goal and gate result

Goal: answer six questions of two outside reviews. All of it came **after** the results of Phase 4. So it stands under "Added later"
and never replaces the main result. No rule, no feature and no label changed.

**Gate: passed.**

| condition | result |
|---|---|
| the plan came first | yes. Plan `4ddda40`, code `d69ea6d`, first run after both. The plan was never changed |
| old main results come out again | yes: 3,426 jumps, 335 crashes, 197 trapped |
| the second implementation agrees | 124,101 answers, 0 differences |
| twice the same numbers | yes |
| no label of the 20 cases changed | yes, compared by code |
| nothing of 2022 or later was read | the last price is from 2021-12-31 |

## What was built

- the command `uv run exitrisk review-checks`, with a report and all its numbers
- a measure of what a holder lost during one run of blocked days, and a score for a fall that is large for this stock
- ranges that draw quarters and stocks
- `docs/market_rule_changes.md`, from official NSE and SEBI documents
- the 20 case charts again, with locked days on top of the other marks

## Files and their purpose

| file | purpose |
|---|---|
| `docs/plan_phase5b.md` | the plan, written before any code. Never to be changed |
| `src/exitrisk/evaluate/stuck.py` | the worst loss during one run of blocked days |
| `src/exitrisk/evaluate/fall_score.py` | the fall, divided by what is usual for the stock |
| `src/exitrisk/evaluate/resample.py` | now also draws quarters and stocks together |
| `src/exitrisk/reporting/review_checks.py` | the command, the gate and the report |
| `src/exitrisk/proofs/second_review.py` | the second implementation |
| `reports/phase5b_checks.md`, `.json` | **the report,** and every number |
| `reports/phase5b_first_results.json` | the numbers of the first run, unchanged |
| `docs/market_rule_changes.md` | when NSE and SEBI changed the rules of the market |

## How it works

1. Read the copy that ends in 2021, find the jumps and matches again, and compare them with the saved list.
2. Work out the old main results again. They must be the same.
3. Work out each check for jumps and matches alike, in the way of Phase 4: each jump against the average of its own matches.
4. Do everything twice, and ask the second implementation.
5. Draw the 20 cases again and compare each label with the owner's file, which is not touched.

## Real results

All from `reports/phase5b_checks.md`. The differences are in points, with 95% ranges.

| question | old | new | what we say now |
|---|---|---|---|
| A. trapped, jump and match both in series EQ | +5.6 | **+4.5** (+3.4 to +5.9) | most of it remains (80%) |
| A. trapped, only at limits of 2% or 5% | +5.6 | **+5.5** (+3.9 to +7.2) | **almost all of it is at narrow limits** |
| A. lost 10% or more while stuck | +5.6 | +6.0 (+4.5 to +7.7) | nearly the same cases as trapped, so no new support |
| A. lost 20% or more while stuck | +5.6 | +2.5 (+1.7 to +3.3) | part of it, and again nearly the same cases |
| B. fall of 2 times the usual or more | +5.4 | +13.6 (+11.5 to +15.7) | another measure. Higher after jumps |
| B. fall of 3 times the usual or more | +5.4 | +4.5 (+3.3 to +5.7) | another measure. Higher after jumps |
| C. crash range, quarters and stocks | +3.9 to +7.1 | +3.4 to +7.6 | a little wider, far from zero |
| C. trapped range, quarters and stocks | +4.1 to +7.4 | +3.6 to +8.0 | the same |
| D. crash without Covid windows | +5.4 | +5.3 (+3.8 to +7.1) | the result does not come from Covid |
| D. trapped without Covid windows | +5.6 | +5.4 (+3.9 to +7.0) | the same |

**A, in simple words.** The first locked day was at the 5% limit for 215 of 229 trapped jumps, at 2% for 7 and at 10% for 7. In series BE,
64 of 231 jumps were trapped (27.7%), and in EQ 162 of 2,464 (6.6%). Series EQ does not help much, because most trapped EQ
stocks also had a 5% limit. **So we cannot tell whether jump stocks fall more, or only have narrower limits.** The true limits are not
in our data.

**B, in simple words.** The extra crashes are not only the wildness that these stocks had before the rise. But a score of 2 is not a
crash: of 853 such jumps, only 281 fell by 40%.

**D.** 84 jumps touch February to April 2020. Of 85 crashes in tune, **only 42 remain**. So half of the crashes of tune belong to one
event.

**E.** One reviewer was right: ESM began on **5 June 2023**. That lies in the sealed years. It puts a limit of 5% or 2% on small stocks
after a sharp rise, so "trapped" may mean something else from then on.

**Guesses:** 5 of 7 right. We guessed too low for losses of 10% while stuck, and far too low for the score of 2. The guess for the range
with quarters and stocks, +3.5 to +7.5, was close: +3.4 to +7.6.

## What we must now say differently

- **Trapped:** always add that almost all cases are at narrow limits, which our data cannot explain
- **Tune:** always add that half of its crashes touch the Covid months
- **The crash result** stands as it was. It is not weaker in any of these checks

## Decisions and rejected options

| choice | rejected | why |
|---|---|---|
| results under "Added later" | change the main result | the questions came after the results |
| draw quarters and stocks as a product of two weights | draw stocks only | both can hang together |
| name the limits of EQ traps too | show EQ alone | EQ alone looks like an answer and is none |
| keep the share "44% remains" with a note | leave it out | the plan had promised it, and it is the less pleasant number |
| read single official documents | scrape NSE or SEBI | not allowed here |

## Real check output

See `docs/phases/phase_06.md`. Both parts were checked together.

## Problems and fixes

Worst first. A fresh reviewer calculated every number of the table above again with own code: no wrong number. The words were the problem.

1. **Our first report did not answer question A.** It said "most of it remains (80%)" for EQ and never that 97% of the cases are at narrow
   limits. Now it stands in bold
2. **"Lost 10% while stuck" looked like new support and is not.** At a 5% limit it needs three locked days, which is the
   definition of trapped. 213 of 215 such jumps are also trapped. The plan had missed that. Now a table shows it
3. **The first report left out a number that the plan had promised:** 44% remains at a loss of 20%. It is in now
4. **"A fair crash measure" was too strong a name.** Most of such falls are no crashes. Renamed, and split
5. **The page about rule changes contradicted itself** for the ASM changes of December 2020 and June 2021. Corrected, and sources added
6. **The first two reports forgot one guess of the plan,** the one for the range with quarters and stocks. I saw it while writing this
   record, and it is in now
7. **Tests missed real mistakes,** such as a holder who is already locked on the entry day. New tests catch them

## Limits

1. The true price limit of a stock on a day is unknown. This cannot be repaired with our data
2. Two ways of counting loss while stuck still depend on limits
3. The score uses swings from before the rise. It does not explain why a stock falls
4. Ranges for quarters and stocks are known to be a little wide. The same stock as a match of many jumps is not covered
5. Some circulars could not be opened. They are marked [X] in `docs/market_rule_changes.md`
6. The same AI wrote both implementations

## Five interview questions

**1. Two reviewers doubted your "trapped" result. What did you find?**
They had a point. 97% of trapped jumps were first locked at a limit of 2% or 5%. The difference stays when jump and match are both in
the normal series, but most of those also had a 5% limit. So I say that holders were blocked more often after jumps, and that
I cannot separate that from narrower limits.

**2. Why did you not replace your main result with the new checks?**
Because they came after I had seen the results. If I may pick the measure afterwards, I can always find a nicer one. So they stand
apart, and I report them whatever they show.

**3. What is special about drawing quarters and stocks?**
Jumps of one quarter hang together, and so do jumps of one stock. Drawing both with replacement lets both kinds of luck move the
result. The range became a little wider, +3.4 to +7.6 in place of +3.9 to +7.1, and stayed far from zero.

**4. Is your result just the Covid crash?**
No. Without all windows that touch February to April 2020 the crash difference is +5.3 in place of +5.4. But in 2020 and 2021 half of
the crashes disappear, so any statement about these two years alone is weak.

**5. Why does a rule of the exchange matter for your study?**
Since June 2023 small stocks that rise sharply can get a limit of 5% or 2%. Then being blocked becomes easier. If a model
does worse after that date, the reason may be the market's rules. That is why I suggest showing both times apart in the final test.

## Commands

```powershell
uv run exitrisk review-checks
uv run pytest tests/test_review_checks.py tests/test_review_command.py
```

## Next step

Phase 6, the simple rule. See `docs/phases/phase_06.md`.
