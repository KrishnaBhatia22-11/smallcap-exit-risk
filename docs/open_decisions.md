# Open decisions

Choices Claude made while the owner was away. **1 to 55 are answered.**
The answers to 1 to 35 gave version `1.0.0`, and 36 to 43 gave `1.1.0`. The text under an answered item is kept as it was written, so
"Choice" there can be the old one. The rule for choosing was: use the reading that is most careful
about future information and least flattering to our results.

## Most important

### 1. Is complete silence "weekly trading"?

**Answered 2026-12-31: approved as it is.**

- **Question.** Your rule says "at most one day a week for 3 or more weeks". Read literally, a stock
  that locks once and never trades again also fits, and would leave the main trapped rate.
- **Choice.** The stock must trade in at least 3 weeks of the run, and a stock that stops for good is
  never left out.
- **Why.** The literal reading would remove some of the worst cases. My first version asked for only 2
  weeks with a trade. The reviewer showed that it still hid a stock that locked twice and vanished.
- **Alternative.** The literal reading. It is calculated too, as `trapped_rate_leaving_out_silent`.
- **What would change.** The main trapped rate. It could go up or down, because the number of jumps it
  is divided by changes too.

### 2. A symbol moves to an ISIN with a different company code within 30 days

**Answered 2026-12-31: approved as it is.**

- **Question.** Your rule links these, but also says never to link two different companies.
- **Choice.** Not linked. Listed as doubtful.
- **Why.** The company code is the best evidence we have of who the company is.
- **Alternative.** Link all of them, or decide each one by hand.
- **What would change.** Unlinked stocks can look as if they stopped trading, and the new part needs 60
  days of history again.

### 3. There is no comparison group

**Answered 2026-12-31: add a comparison group.** Built as rule 23.

- **Question.** A crash rate means little alone. How often do small stocks that did not jump crash?
- **Choice.** Nothing was added. This needs your decision before any result is shown.
- **Why.** It changes the design of the study.
- **Alternative.** Compare each jump with similar small stocks on the same day.
- **What would change.** We could say whether jumps raise the risk, not only how often crashes follow.

### 4. A new ISIN that has already traded under another symbol

**Answered 2026-12-31: approved as it is.**

- **Choice.** Not linked. Listed as doubtful. **Why.** Joining two existing histories would change what
  the past looked like, which uses the future. **Alternative.** Join them by hand after a check.
- **What would change.** A few stocks would have a longer history.

## Jumps

### 5. Does a fall on a no-trade day reset the jump?

**Answered 2026-12-31: approved as it is.**

- **Choice.** No. Only traded days count. **Why.** A carried price is not new information.
- **Alternative.** Count every day. **What would change.** Slightly more second jumps.

### 6. Do excluded jumps start the 61-day wait?

**Answered 2026-12-31: approved as it is.**

- **Choice.** Yes. **Why.** Exclusion depends on events after the jump, so using it would let the future
  decide what a jump is. **Alternative.** Restart at once. **What would change.** A few more jumps.

### 7. Which raw close decides the Rs 5 rule on a no-trade day?

**Answered 2026-12-31: approved as it is.**

- **Choice.** The last real raw close. **Why.** It is the last price anyone saw.
- **Alternative.** Not small on such days. **What would change.** Fewer eligible days.

### 8. What if no top-500 list is valid on a day?

**Answered 2026-12-31: approved as it is.**

- **Choice.** No stock is small on that day. **Why.** We cannot check it.
- **Alternative.** Use the last list. **What would change.** Nothing, if every study day has a list.

### 9. How many stocks does the market return need?

**Answered 2026-12-31: changed.** At least 30 stocks, otherwise the return is unknown.

- **Choice.** One is enough, and the number of stocks is stored. **Why.** You set no minimum.
- **Alternative.** For example at least 30. **What would change.** Some days would become unknown.

### 10. Does the reset level change in the jump sensitivity runs?

**Answered 2026-12-31: approved as it is.**

- **Choice.** Yes: the run with 0.40 also resets at 0.40. **Why.** It is the same rule with one number
  changed. **Alternative.** Always 0.50. **What would change.** The number of second jumps.

## Price limits and outcomes

### 11. The stock did not trade on the ex-date

**Answered 2026-12-31: approved as it is.**

- **Choice.** The effect moves to its next traded day. **Why.** That is where the old `prev_close` shows.
- **Alternative.** Use the ex-date only. **What would change.** A few false locked days.

### 12. Two limits match at a very low price

**Answered 2026-12-31: approved as it is.**

- **Choice.** The nearest one. **Why.** It does not change whether the day is locked.
- **Alternative.** Mark it unknown. **What would change.** Fewer locked days in very cheap stocks.

### 13. "Stop unconfirmed" in the version where stopped stocks count as crashes

**Answered 2026-12-31: approved as it is.**

- **Choice.** Only confirmed stops count. **Why.** You defined them as separate.
- **Alternative.** Count both. **What would change.** That rate would be higher or equal.

## Exclusions

### 14. An adjusted action leaves a step of 1.5 times or more

**Answered 2026-12-31: approved as it is.**

- **Choice.** It is still a break. **Why.** The adjustment did not explain the step.
- **Alternative.** Any adjusted action that day explains it. **What would change.** Fewer exclusions.

### 15. Mergers

**Answered 2026-12-31: approved as it is.**

- **Choice.** Still excluded. **Why.** Your new answer does not mention them, so the older decision
  stands. **Alternative.** Keep them in. **What would change.** Nothing if none are marked.

### 16. Demergers whose adjustment is unclear

**Answered 2026-12-31: approved as it is.**

- **Choice.** Treated like unadjusted ones. **Why.** An unclear price should not be in the main result.
- **Alternative.** Keep and flag. **What would change.** Slightly more jumps in the rates.

### 17. The days between the jump and the entry

**Answered 2026-12-31: approved as it is.**

- **Choice.** Events on these days also exclude a jump. **Why.** The price is doubtful there too.
- **Alternative.** Ignore them. **What would change.** Very few jumps.

## From building the dataset (Phase 2)

### 18. Should companies cut in two be joined?

**Answered 2026-12-31: changed.** Join when code and kind match, the gap is 1 to 30 calendar days, the
new ISIN never traded before and exactly one old stock fits. Longer gaps are not joined; the old stock is
labelled "came back later". 15 companies were joined and 55 have the label.

- **Question.** 70 companies are followed later by a new stock with the same company code. They changed
  symbol and ISIN together, or came back after more than 30 calendar days. Your rule links neither.
- **Choice.** Not linked. All are listed in `reports/phase2_data_quality.md`, and `stocks.parquet` has a
  column `later_stock_id` for reports only.
- **Why.** Your rule says so, and linking makes fewer stocks look stopped, which flatters the results.
- **Alternative.** Link them if the company code is the same and the gap is at most 30 days (15 pairs),
  or at any gap (70 companies).
- **What would change.** 70 of the 563 silent companies would no longer look as if they had stopped.

### 19. How should mass disappearances be treated?

**Answered 2026-12-31: changed.** 10 or more companies with the same last trade date make a "mass stop".
Stopped results are shown with and without them. Only 2015-01-29 qualifies.

- **Question.** On 2015-01-29, 19 companies had their last trade and 21 more began a long gap. The data
  does not say why.
- **Choice.** Nothing is removed or marked as failed.
- **Why.** Guessing the reason would be inventing data.
- **Alternative.** Show the results with and without stops that share a date with many others.
- **What would change.** The stopped-trading and trapped rates, mostly in the training period.

### 20. Can the years 2013 and 2014 be trusted for "could not sell"?

**Answered 2026-12-31: changed.** Main trapped results use jumps from 2014-07-01. Earlier ones are shown
separately. Crash results use every year.

- **Question.** Company no-trade rows jump from 12,817 in 2012 to 40,693 in 2013. BZ rows are missing
  before July 2014.
- **Choice.** The rows are kept and marked `traded = false`.
- **Why.** We cannot tell a day without trades from a row that the source left out.
- **Alternative.** Report trapped rates by year, or leave April 2013 to June 2014 out of the main rate.
- **What would change.** The training period's trapped rate could fall.

### 21. The session without any company, and the short sessions

**Answered 2026-12-31: changed.** A trading day needs at least one company trade. 2012-11-11 is out; the
other short and weekend sessions stay.

- **Question.** On Sunday 2012-11-11 only 14 funds traded. In all, 29 sessions were short or on a
  weekend.
- **Choice.** All stay in the calendar, as you asked. Each one is a trading day in every count.
- **Why.** You said not to remove them.
- **Alternative.** Leave out 2012-11-11, because no company could trade.
- **What would change.** On that day every company gets an added no-trade row, and no market return can
  be calculated for it.

### 22. Large dividends and price limits

**Answered 2026-12-31: changed.** The limit is unknown when dividends are 2% or more of the last raw close.

- **Question.** On 334 company ex-dates a dividend moved the price by more than 5%, and the exchange's
  previous close was still the old price. Your rule does not cover dividends.
- **Choice.** The limit stays "known", as the rule says.
- **Why.** Changing a rule needs your approval.
- **Alternative.** Mark the limit unknown on these days too.
- **What would change.** A few false locked days would go away.

### 23. One DVR has an ordinary ISIN

**Answered 2026-12-31: approved as it is.**

- **Question.** GATECHDVR (`INE224E01036`) looks like an ordinary share by its ISIN.
- **Choice.** It is named in `config/definitions.yaml` as a DVR. This made the rules version
  `1.0.0-rc2`. The tag `definitions-v1-rc1` still points to the older version.
- **Why.** You said DVRs must be left out.
- **Alternative.** Use only the ISIN pattern. **What would change.** One stock.

### 24. Rename and ISIN conflicts in the actions file

**Answered 2026-12-31: approved as it is.**

- **Question.** Two dividends of DTIL are filed under another company's ISIN.
- **Choice.** If ISIN and symbol point to two different trading stocks, the symbol wins and the action
  is marked `conflict`.
- **Why.** The text of the notice names DTIL. **Alternative.** Mark both as unmatched.
- **What would change.** Nothing now. Dividends create no event.

### 25. An adjusted action that leaves a step under 1.5 times

**Answered 2026-12-31: changed.** A step above 1.25 times, or below 1/1.25, after an adjusted action is a
price break.

- **Question.** FEL's demerger on 2013-06-21 is marked adjusted but still leaves a step of 1.34 times.
- **Choice.** It stays in, because adjusted demergers stay in and the step is under 1.5.
- **Why.** That is what the approved rules say. **Alternative.** Exclude adjusted actions with a step
  of 1.25 times or more. **What would change.** Only this one case is new; the other two are already
  price breaks.

## From finishing the rules (Phase 2b)

### 26. Prices on both sides of a join under a new symbol and ISIN

**Answered 2026-12-31: approved as it is.**

- **Question.** 15 companies are now joined across a new symbol and ISIN. Their prices before and after
  the join cannot be compared, for two reasons:
  1. The publisher's adjustment factor starts again at the join. In 9 of the 15 it changes although no
     action takes effect that day. For CASTROL on 2014-03-14 the raw open was 4% above the last close,
     but the adjusted price falls by 68%.
  2. Some companies restructured while they were away, for example by turning many old shares into one.
     The prices were not adjusted for it. MONNETISPA has such a notice, and still opened 1.498 times
     higher, just under the limit of 1.5.
- **Choice.** The first day after every such join counts as a price break, whatever the step. Jumps near it
  stay out of the main rates and are counted. The source prices are not changed.
- **Why.** Without this, 6 joins would stay in the main rates with steps that are not real: MONNETISPA
  1.498, ESL 1.227, SUBEX 1.027, GULFOILCOR 0.823, OCLINDIA 0.764 and FUTUREVENT 0.676. GULFOILCOR really
  opened 2.6% higher, but looks 18% lower. A reviewer found the first reason.
- **Alternative.** Multiply the old prices so that the factor continues, and keep the normal 1.5 rule. That
  changes source values and still trusts the restructured prices. Or do not join at all.
- **What would change.** Only jumps near these 15 days.
- **Careful.** The version "with price breaks" puts these jumps back, so it can contain false crashes.

### 27. The threshold for comparison stocks in the sensitivity runs

**Answered 2026-12-31: approved as it is.**

- **Choice.** A run with a jump threshold of 0.40 or 0.75 uses the same number for "had an excess return
  below". **Why.** Otherwise a stock could be a jump and a match at once, or neither.
- **Alternative.** Always 0.50. **What would change.** Only the two jump runs.

### 28. A match that is later left out

**Answered 2026-12-31: approved as it is.**

- **Choice.** It is counted and not replaced by the sixth-nearest stock. If all matches of a jump are left
  out, the jump is counted apart and not compared. **Why.** The reason lies after day t, so replacing it
  would use the future. **Alternative.** Replace it. **What would change.** A few more matches.

### 29. What starts on 2014-07-01 besides trapped

**Answered 2026-12-31: approved as it is.**

- **Choice.** Also the exit gap, the weekly flag and the runs made only of no-trade days. The jump date
  decides. **Why.** They depend on the same doubtful no-trade days. **Alternative.** Only the trapped rate.
- **What would change.** The exit gap of early jumps is shown separately.

### 30. Which stocks can be joined under a new symbol

**Answered 2026-12-31: approved as it is.**

- **Choice.** Only companies. **Why.** In a fund's ISIN the code names the fund house, so unrelated funds
  match. Two rights entitlements of one company belong to two different issues. **Alternative.** Every
  kind. **What would change.** Nothing in the study, which uses companies only.

### 31. How a mass stop is counted

**Answered 2026-12-31: approved as it is.**

- **Choice.** Every company with that last trade date counts towards the 10, but only confirmed stops get
  the label. So on 2015-01-29, 19 companies share the date and 18 are labelled; one came back later.
- **Why.** You wrote "share the last trade date". Near the end of the data a shared date means nothing yet.
- **Alternative.** Count confirmed stops only. **What would change.** Nothing now.

### 32. Dividends without an amount, and several on one day

**Answered 2026-12-31: approved as it is.**

- **Choice.** Dividends of one day are added together. If an amount is missing, the limit is unknown.
- **Why.** We cannot rule out a large one. **Alternative.** Keep the limit known.
- **What would change.** 19 dividends of companies reach a price and have no amount.

### 33. Do dividends count as adjusted actions in decision 25?

**Answered 2026-12-31: approved as it is.**

- **Choice.** Yes, every adjusted action. **Why.** You wrote "an adjusted action". This adds LAKSHVILAS on
  2014-07-25 (a step of 0.755). FEL on 2013-06-21 (1.342) is the other new one.
- **Alternative.** Only splits, bonuses and demergers. **What would change.** One event.

### 34. Heavy activity: weekly windows, doubtful locked days and zero turnover

**Answered 2026-12-31: approved as it is.**

- **Choice.** The main pattern share leaves weekly windows out, like the main trapped rate; the share with
  them is reported too. Upper-locked days under Rs 10 count like any other. If the earlier median turnover
  is 0, the turnover part is unknown.
- **Why.** The pattern contains "trapped", so it should follow the same rule. Dividing by 0 has no meaning.
- **Alternative.** Keep weekly windows in, or ignore low-confidence locked days.
- **What would change.** The share of jumps with the pattern.

### 35. An old ISIN that trades again after it was joined

**Answered 2026-12-31: approved as it is.**

- **Question.** A join is decided on the new ISIN's first day. If the old ISIN trades again later, one stock
  would have two prices on one day.
- **Choice.** The build stops with an error. **Why.** Guessing which price is right could damage the data
  silently. It does not happen in this dataset. **Alternative.** Keep one of the two prices.
- **What would change.** Nothing now. A newer version of the data could stop the build until you decide.

## From Phase 3

All numbers are for train and tune with rules `1.1.0-rc1`. The source is `reports/phase3_rules_1.1.0-rc1/`. No
outcome was known when these were written, and none when they were answered.

### 36. Lock the rules as version 1.1.0?

**Answered 2026-12-31:** lock it as 1.1.0 after three last rule changes (version 1.1.0-rc2) are built and checked, if the Phase 3 gate passes and no serious finding is open.

- **Question.** The two changes you approved are built and checked. The version is still a release candidate.
- **Choice.** Not locked. The tag `definitions-v1.1.0-rc1` exists only on the owner's computer.
- **Recommendation.** Lock it after you have looked at the ten charts and answered 37 to 43, and before any outcome
  is calculated.
- **What would change.** After that, no rule may change because of a result.

### 37. Jumps that are seen late

**Answered 2026-12-31:** they stay in. Results are shown with and without them. This is now rule 26.

- **Question.** 133 jumps (3.7%) were already 50% above the market on their last traded day before the jump day.
  They could not be a jump then, because the stock did not count as small 30 days before: it was too cheap, too new
  or in the top list. 59 of them are in the main group, 47 are cheap and 27 are early. Many of the largest jumps
  are of this kind. A buyer on the jump day comes late.
- **Choice.** They stay in and carry a mark. Rule 7 is unchanged.
- **Recommendation.** Keep the rule. In Phase 4, show the main results with them and without them.
- **Alternative.** A new rule: a stock must have been below 50% on a day on which it could have had a jump.

### 38. Jumps that come from a falling market

**Answered 2026-12-31:** changed. A jump also needs an own return of 0.50 or more. These jumps are not a sharp price rise. This is now part of rule 7.

- **Question.** 418 jumps (11.5%) rose less than 50% themselves. They pass because the middle stock fell. 37 of
  them are in April 2020.
- **Choice.** They stay in, because the rule is "50% above the market".
- **Recommendation.** Keep the rule. Show the main results without them too.
- **Alternative.** Ask for a rise of 50% as well. That is a rule change.

### 39. Doubtful locked days inside the main group

**Answered 2026-12-31:** they stay in. Results are shown with and without them. This is now rule 26.

- **Question.** The Rs 10 line is checked on the jump day only. 329 main jumps were under Rs 10 when their rise
  began. 82 jumps count as heavy only because of locked days under Rs 10, and 38 of them are in the main group.
- **Choice.** Your rule was built as you wrote it. The numbers are only reported.
- **Recommendation.** Keep the rule, and show the pattern without these 38.
- **Alternative.** Do not count locked days under Rs 10 for heavy activity. That is a rule change.

### 40. A match must be in the same price group as its jump

**Answered 2026-12-31:** yes, a match must be in the same price group.

- **Question.** Your rule names jumps only. May a jump at Rs 12 be compared with a stock at Rs 8 in the main
  trapped results?
- **Choice.** No. A match counts there only if its own raw close on the jump day is Rs 10 or more. Of 2,830 main
  jumps with a match, 2,727 keep at least one.
- **Why.** Otherwise doubtful locked days come back in through the comparison group.
- **Alternative.** Let every match count. Then 103 more main jumps can be compared.

### 41. Two small readings of the new market rule

**Answered 2026-12-31:** approved as written.

- **Choice.** A stock without a trade on day t-30 itself is measured from its last close before. A stock that does
  not trade on day t is left out, also if it stopped trading in between.
- **Why.** The first is how the jump rule measures too. The second is your text, "traded on day t".
- **What would change.** Little. A stock that stopped for good may have fallen a lot, so the line may be slightly
  too high.

### 42. The price limits are weak for all prices together

**Answered 2026-12-31:** go on. Never show one trapped rate for all prices together. This is now rule 26.

- **Question.** One warning sign went off: fake limits match 46.0% as often as real ones, and the line was one third.
- **Choice.** Go on, because the reason is known. Under Rs 5 the rate is 84.2%, from Rs 5 to 10 it is 11.1%, from
  Rs 10 to 20 it is 7.2%, and from Rs 20 it is 3.2%. The main trapped results start at Rs 10, where it is 4.5%.
- **Recommendation.** Accept it, and never show a trapped rate for all prices together.

### 43. The sealed test file is a guard, not a safe

**Answered 2026-12-31:** the seal is good enough.

- **Choice.** The file is stored backwards, needs a clear word and a reason to open, and writes a log. Somebody
  who wants to can still open it, or calculate the test jumps from the clean dataset.
- **Why.** All data is public, so real secrecy is not possible. The guard stops accidents.
- **Alternative.** Do not write the file at all until the final test. The counts per year would stay.

## Before Phase 4

These two came from the last review. Nothing in the rules was changed for them. A change would need a new version,
and it must come **before** the first outcome is seen.

### 44. Should "seen late" also cover jumps that had to wait?

**Answered 2027-01-01:** keep the rule. Count jumps that had to wait out the 61 days as an extra check.

- **Question.** After a jump, the next one must wait 61 trading days. If the stock is in a jump again after 40 days,
  the new jump is dated on day 61, although the rise is 21 days old. Rule 26 does not call that late. The same is
  true for jumps on 2012-05-09, the first day with a known market return.
- **Choice so far.** Named as a weakness in rule 26. Not marked.
- **Recommendation.** Leave the rule, and count these jumps in Phase 4 as an extra check.
- **Alternative.** Widen the mark in a new version.

### 45. The group `earlier` holds every price

**Answered 2027-01-01:** show trapped counts only for `earlier`, never a rate.

- **Question.** You said that one trapped rate for all prices must never be shown. Rule 14 puts all jumps before
  July 2014 into one group, `earlier`, at any price. It has 607 jumps, and 27 of them are under Rs 10.
- **Choice so far.** The group stays, is never mixed with `main`, and its trapped results must say that it holds
  every price.
- **Recommendation.** Do not show a trapped rate for `earlier` at all, only the counts. Its trapped cases are
  doubtful anyway, because NSE's files hide BZ trading in those years.
- **Alternative.** Split it at Rs 10, in a new version.

## After Phase 4

### 46. May the results be published?

**Answered 2027-01-01:** yes, publish, with the main result, its limits and what we do not claim in the README.

- **Question.** The commits of Phase 4 are local. The repo is public, so a push shows the results to everyone. The
  README names no result.
- **Recommendation.** Read the report first. Then push, and add two sentences to the README: the main result with its
  range, and what it does not show.
- **Alternative.** Keep everything local until the final test.

### 47. Should Phase 7 build a model for trapped?

**Answered 2027-01-01:** the crash model first. Trapped is a rough second model with few inputs and a warning.

- **Question.** The plan asks for 100 bad cases in train. There are exactly 100. So the written rule says yes, but only
  just.
- **Recommendation.** Build the crash model first. Treat trapped as a second, rough model with few inputs, and say on
  every page how few cases it has.
- **Alternative.** Describe trapped cases, and build no model.

### 48. Is a research paper worth the work?

**Answered 2027-01-01:** decide after the final test.

- **Question.** The main difference is clear and held in every check. But part of it goes with how wild the stocks are,
  and nobody has yet looked at what others have published.
- **Recommendation.** Maybe. Decide after the final test, and after a search of earlier work.
- **Alternative.** Decide now, and plan for it.

## After Phase 5

### 49. Publish Phase 5 on GitHub?

**Answered 2027-01-01:** yes.

- **Question.** The commits of Phase 5 are local. They show no new result about crashes, apart from the alarm table: how
  well each single feature separates crashes in train.
- **Recommendation.** Yes, after reading the report. The alarm table already says that it is no ranking.
- **Alternative.** Push together with Phase 6.

### 50. Add a feature for the size of the daily moves?

**Answered 2027-01-01:** no. The features stay as they are.

- **Question.** The two swings measure how uneven the daily moves are. A stock that rises 5% every day looks calm. A feature
  such as "average size of a daily move" would see it.
- **Recommendation.** No. A reviewer found 4 such jumps among 3,497, and `own_return` and the locked days see them too. Adding features
  after looking at values is how studies fool themselves.
- **Alternative.** Add it now, before any model, as version 2 of the plan, with the reason written down.

### 51. May Phase 6, the simple rule, start?

**Answered 2027-01-01:** yes, with a plan first.

- **Question.** Phase 6 writes one or two rules that a person can use without a computer. Their numbers are chosen on
  train, and checked once on tune. A model must beat them later.
- **Recommendation.** Yes, with a plan first. The plan must say how many rules are tried, and how they are judged. Checks
  inside train must keep whole quarters together, because two features almost give away the day.
- **Alternative.** Pause until the owner has looked at the open charts of Phases 3 and 4.

## After Phases 5B and 6

### 52. May Phases 5B and 6 be published?

**Answered 2027-01-01:** yes, with the tag `rule-v1`.

- **Question.** Both are committed locally. The tag `rule-v1` is local too.
- **Recommendation.** Yes, push `main` and the tag `rule-v1`. A public tag with a date shows that the rule was fixed before Phase 7. The
  README then says that "trapped" is mostly about narrow limits.
- **Alternative.** Wait until Phase 7 is done. Then nobody can see that the rule came first.

### 53. What must a model beat in Phase 7?

**Answered 2027-01-01:** R1, with the 95% range of the difference above zero. R3 is shown for information.

- **Question.** R1, the share price, is the chosen rule. R3, the points card, was 1.1 points better on train and 9.2 points worse on tune.
- **Recommendation.** A model must beat R1, with a range for the difference that stays above zero. Show R3 next to it, for information.
- **Alternative.** It must beat both. That is stricter, but R3 was not chosen, so this would be a second choice after the look.

### 54. Show the final test in two parts, before and from 5 June 2023?

**Answered 2027-01-01:** yes, as a whole and also in these two parts.

- **Question.** From that day ESM can put a limit of 5% or 2% on small stocks after a sharp rise. That lies in the sealed years.
- **Recommendation.** Yes. The whole period stays the main result, and the two parts stand next to it. This must be in the plan of Phase 8
  before the seal is opened.
- **Alternative.** One result only. A worse result would then mix a weaker model with new market rules.

### 55. May Phase 7, the models, start?

**Answered 2027-01-01:** yes, with a plan first.

- **Question.** The plan would name the few models, how they are judged, and what "beats the rule" means. Tune was now used once for the
  rule. Phase 7 needs it once more, to compare the chosen model with R1.
- **Recommendation.** Yes, with a plan first. All choices inside train, walking forward as here. Tune only once, at the end.
- **Alternative.** Publish first and pause.

## After Phase 7

### 56. May Phase 7 be published, with the tag `model-v1`?

- **Question.** The answer is "not shown to be better than the share price".
- **Recommendation.** Yes. An honest "no" is a result.
- **Alternative.** Keep it local until the final test.

**Answered 2027-01-02:** yes, with the tag `model-v1`, together with a new README.

### 57. Which one does the website show as the main answer?

- **Question.** The share price rule is simpler and was steadier. The model gives reasons.
- **Recommendation.** Show `rule-v1` as the risk level. Show the model next to it, with its reasons and the sentence that it is not shown to be better.
- **Alternative.** Show the model alone. That would sell the weaker answer as the cleverer one.
