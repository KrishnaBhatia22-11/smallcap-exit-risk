# Open decisions

Choices Claude made while the owner was away. Each one needs a yes or a change. The rule for choosing
was: use the reading that is most careful about future information and least flattering to our
results.

## Most important

### 1. Is complete silence "weekly trading"?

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

- **Question.** Your rule links these, but also says never to link two different companies.
- **Choice.** Not linked. Listed as doubtful.
- **Why.** The company code is the best evidence we have of who the company is.
- **Alternative.** Link all of them, or decide each one by hand.
- **What would change.** Unlinked stocks can look as if they stopped trading, and the new part needs 60
  days of history again.

### 3. There is no comparison group

- **Question.** A crash rate means little alone. How often do small stocks that did not jump crash?
- **Choice.** Nothing was added. This needs your decision before any result is shown.
- **Why.** It changes the design of the study.
- **Alternative.** Compare each jump with similar small stocks on the same day.
- **What would change.** We could say whether jumps raise the risk, not only how often crashes follow.

### 4. A new ISIN that has already traded under another symbol

- **Choice.** Not linked. Listed as doubtful. **Why.** Joining two existing histories would change what
  the past looked like, which uses the future. **Alternative.** Join them by hand after a check.
- **What would change.** A few stocks would have a longer history.

## Jumps

### 5. Does a fall on a no-trade day reset the jump?

- **Choice.** No. Only traded days count. **Why.** A carried price is not new information.
- **Alternative.** Count every day. **What would change.** Slightly more second jumps.

### 6. Do excluded jumps start the 61-day wait?

- **Choice.** Yes. **Why.** Exclusion depends on events after the jump, so using it would let the future
  decide what a jump is. **Alternative.** Restart at once. **What would change.** A few more jumps.

### 7. Which raw close decides the Rs 5 rule on a no-trade day?

- **Choice.** The last real raw close. **Why.** It is the last price anyone saw.
- **Alternative.** Not small on such days. **What would change.** Fewer eligible days.

### 8. What if no top-500 list is valid on a day?

- **Choice.** No stock is small on that day. **Why.** We cannot check it.
- **Alternative.** Use the last list. **What would change.** Nothing, if every study day has a list.

### 9. How many stocks does the market return need?

- **Choice.** One is enough, and the number of stocks is stored. **Why.** You set no minimum.
- **Alternative.** For example at least 30. **What would change.** Some days would become unknown.

### 10. Does the reset level change in the jump sensitivity runs?

- **Choice.** Yes: the run with 0.40 also resets at 0.40. **Why.** It is the same rule with one number
  changed. **Alternative.** Always 0.50. **What would change.** The number of second jumps.

## Price limits and outcomes

### 11. The stock did not trade on the ex-date

- **Choice.** The effect moves to its next traded day. **Why.** That is where the old `prev_close` shows.
- **Alternative.** Use the ex-date only. **What would change.** A few false locked days.

### 12. Two limits match at a very low price

- **Choice.** The nearest one. **Why.** It does not change whether the day is locked.
- **Alternative.** Mark it unknown. **What would change.** Fewer locked days in very cheap stocks.

### 13. "Stop unconfirmed" in the version where stopped stocks count as crashes

- **Choice.** Only confirmed stops count. **Why.** You defined them as separate.
- **Alternative.** Count both. **What would change.** That rate would be higher or equal.

## Exclusions

### 14. An adjusted action leaves a step of 1.5 times or more

- **Choice.** It is still a break. **Why.** The adjustment did not explain the step.
- **Alternative.** Any adjusted action that day explains it. **What would change.** Fewer exclusions.

### 15. Mergers

- **Choice.** Still excluded. **Why.** Your new answer does not mention them, so the older decision
  stands. **Alternative.** Keep them in. **What would change.** Nothing if none are marked.

### 16. Demergers whose adjustment is unclear

- **Choice.** Treated like unadjusted ones. **Why.** An unclear price should not be in the main result.
- **Alternative.** Keep and flag. **What would change.** Slightly more jumps in the rates.

### 17. The days between the jump and the entry

- **Choice.** Events on these days also exclude a jump. **Why.** The price is doubtful there too.
- **Alternative.** Ignore them. **What would change.** Very few jumps.

## From building the dataset (Phase 2)

### 18. Should companies cut in two be joined?

- **Question.** 70 companies are followed later by a new stock with the same company code. They changed
  symbol and ISIN together, or came back after more than 30 calendar days. Your rule links neither.
- **Choice.** Not linked. All are listed in `reports/phase2_data_quality.md`, and `stocks.parquet` has a
  column `later_stock_id` for reports only.
- **Why.** Your rule says so, and linking makes fewer stocks look stopped, which flatters the results.
- **Alternative.** Link them if the company code is the same and the gap is at most 30 days (15 pairs),
  or at any gap (70 companies).
- **What would change.** 70 of the 563 silent companies would no longer look as if they had stopped.

### 19. How should mass disappearances be treated?

- **Question.** On 2015-01-29, 19 companies had their last trade and 21 more began a long gap. The data
  does not say why.
- **Choice.** Nothing is removed or marked as failed.
- **Why.** Guessing the reason would be inventing data.
- **Alternative.** Show the results with and without stops that share a date with many others.
- **What would change.** The stopped-trading and trapped rates, mostly in the training period.

### 20. Can the years 2013 and 2014 be trusted for "could not sell"?

- **Question.** Company no-trade rows jump from 12,817 in 2012 to 40,693 in 2013. BZ rows are missing
  before July 2014.
- **Choice.** The rows are kept and marked `traded = false`.
- **Why.** We cannot tell a day without trades from a row that the source left out.
- **Alternative.** Report trapped rates by year, or leave April 2013 to June 2014 out of the main rate.
- **What would change.** The training period's trapped rate could fall.

### 21. The session without any company, and the short sessions

- **Question.** On Sunday 2012-11-11 only 14 funds traded. In all, 28 sessions were short or on a
  weekend.
- **Choice.** All stay in the calendar, as you asked. Each one is a trading day in every count.
- **Why.** You said not to remove them.
- **Alternative.** Leave out 2012-11-11, because no company could trade.
- **What would change.** On that day every company gets an added no-trade row, and no market return can
  be calculated for it.

### 22. Large dividends and price limits

- **Question.** On 334 company ex-dates a dividend moved the price by more than 5%, and the exchange's
  previous close was still the old price. Your rule does not cover dividends.
- **Choice.** The limit stays "known", as the rule says.
- **Why.** Changing a rule needs your approval.
- **Alternative.** Mark the limit unknown on these days too.
- **What would change.** A few false locked days would go away.

### 23. One DVR has an ordinary ISIN

- **Question.** GATECHDVR (`INE224E01036`) looks like an ordinary share by its ISIN.
- **Choice.** It is named in `config/definitions.yaml` as a DVR. This made the rules version
  `1.0.0-rc2`. The tag `definitions-v1-rc1` still points to the older version.
- **Why.** You said DVRs must be left out.
- **Alternative.** Use only the ISIN pattern. **What would change.** One stock.

### 24. Rename and ISIN conflicts in the actions file

- **Question.** Two dividends of DTIL are filed under another company's ISIN.
- **Choice.** If ISIN and symbol point to two different trading stocks, the symbol wins and the action
  is marked `conflict`.
- **Why.** The text of the notice names DTIL. **Alternative.** Mark both as unmatched.
- **What would change.** Nothing now. Dividends create no event.

### 25. An adjusted action that leaves a step under 1.5 times

- **Question.** FEL's demerger on 2013-06-21 is marked adjusted but still leaves a step of 1.34 times.
- **Choice.** It stays in, because adjusted demergers stay in and the step is under 1.5.
- **Why.** That is what the approved rules say. **Alternative.** Exclude adjusted actions with a step
  of 1.25 times or more. **What would change.** Only this one case is new; the other two are already
  price breaks.
