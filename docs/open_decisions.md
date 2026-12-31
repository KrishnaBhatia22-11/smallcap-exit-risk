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
