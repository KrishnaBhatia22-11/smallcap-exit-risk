# Roadmap

Where the project is going, phase by phase. **Everything that is not marked done is a plan, not a promise.** One phase
is done at a time, and each needs the owner's approval before it starts.

## Rules for the roadmap

- No new phase is added before version V1 is online
- Phase 8 opens the sealed test period one time. Phase 18 never uses those results to choose a model
- Phase 15 saves estimates with their time from the launch on, and never changes them
- Phase 8B needs usable data, and phase 13 needs results that are strong enough
- **Never planned:** price targets, trading tips, or collecting posts from social media
- Exact numbers for a pass mark are written in the plan of a phase, before its first result is seen

## Overview

| version | phase | name | status |
|---|---|---|---|
| V1 | 0 | Data check | done |
| V1 | 1 | Rules | done |
| V1 | 2 | Clean data | done, with phase 2b that finished the rules |
| V1 | 3 | Jumps | done. The rules are locked as version 1.1.0 |
| V1 | 4 | Outcomes | done and published |
| V1 | 5 | Features | done and published |
| V1 | 6 | Simple rule | done and published. With phase 5B, answers to two outside reviews |
| V1 | 7 | Models | done. Not shown to be better than the share price. Published |
| V1 | 8 | Final test | prepared, not run |
| V1 | 9 | Backend | a first version on a local branch, not published |
| V1 | 10 | Website | a first version on a local branch, not published |
| V1 | 11 | Launch | planned |
| V2 | 12 | AI agent | planned |
| V2 | 14 | MCP server | planned |
| V2 | 15 | Live scoreboard | planned |
| V2 | 16 | Monitoring, alerts and watchlist | planned |
| V3 | 8B | SME stocks | planned, only if there is usable data |
| V3 | 17 | SEBI case library | planned |
| V3 | 18 | Stronger models | planned |
| V3 | 13 | Research paper | planned, only if the results are strong enough |
| V3 | 19 | Public package, blog and feedback | planned |

The phases of V2 and V3 have the numbers they were first given, so the numbers are not in order.

## V1: a working project

### Phase 0: Data check

**Goal.** See if the public data is good enough for this study.

**Steps**

1. Download one fixed version with checksums
2. Look closely at one year
3. Write a data card with every limit

- **Pass mark.** Data can be downloaded again and gives the same files. Its limits are written down.
- **The owner checks.** Read the data card.
- **Main risk.** The data has gaps that nobody notices.
- **Status.** Done.

### Phase 1: Rules

**Goal.** Say in exact words and numbers what a jump, a crash and a trapped holder are.

**Steps**

1. Write every rule with its number and reason
2. Write a test for every rule on made-up prices
3. Write down what we expect before seeing any result

- **Pass mark.** Every rule has a test, and the owner has answered the open choices.
- **The owner checks.** Read the rules and answer the open choices.
- **Main risk.** A rule quietly uses the future.
- **Status.** Done.

### Phase 2: Clean data

**Goal.** One clean table of all stocks and days from 2012 to 2026.

**Steps**

1. Follow each stock through new names and codes
2. Mark days without a trade, price breaks and company actions
3. Compare with the source, and with other sources

- **Pass mark.** The clean table equals its source, and two builds give the same files.
- **The owner checks.** Look at the price audit.
- **Main risk.** A wrong adjustment looks like a jump.
- **Status.** Done, with phase 2b that finished the rules.

### Phase 3: Jumps

**Goal.** Find every jump, and prove that the list can be trusted.

**Steps**

1. Find the jumps and similar stocks that did not jump
2. Find them again with a second implementation
3. Cut off the future and see that nothing changes
4. Seal the test period from 2022

- **Pass mark.** At least 300 jumps from 150 stocks in train and tune, both programs agree, nothing uses the future,
  and no outcome was calculated.
- **The owner checks.** Look at ten charts.
- **Main risk.** The jumps come in waves, so they are fewer separate cases than they seem.
- **Status.** Done. The rules are locked as version 1.1.0.

### Phase 4: Outcomes

**Goal.** Measure how often jumps of 2012 to 2021 crashed, and how often holders could not sell.

**Steps**

1. Run the locked outcome rules on train and tune only
2. Compare with the similar stocks
3. Show every result that rule 26 asks for, and leave out whole months to see how much the rates move
4. Check the outcomes with a second implementation

- **Pass mark.** Both programs agree, every jump is counted in a rate or in a reason for leaving it out, and the
  test period is still sealed.
- **The owner checks.** Follow some jumps by hand on a chart, and read the warning signs.
- **Main risk.** Wanting to change a rule after seeing a result. That is not allowed. A change needs a new version,
  and the old results stay.
- **Status.** Done. The owner accepted the results, and they are published.

### Phase 5: Features

**Goal.** Describe each jump with facts that were known on its day.

**Steps**

1. List the facts and why each may matter
2. Build each one with a test that cuts off the future
3. Check for missing values

- **Pass mark.** No feature changes when later days are deleted.
- **The owner checks.** Read the list of features.
- **Main risk.** A feature that knows the future makes a model look good and is worthless.
- **Status.** Done. 20 features for 3,497 jumps. No value changes when later days are deleted.

### Phase 6: Simple rule

**Goal.** A rule that a person can use without a computer, as the thing to beat.

**Steps**

1. Write one or two simple rules
2. Choose their numbers on train and check them on tune
3. Write down the result before any model is trained

- **Pass mark.** The rule and its result are saved before phase 7 starts.
- **The owner checks.** Agree that the rule is fair and not weak on purpose.
- **Main risk.** A weak rule makes every model look clever.
- **Status.** Done. The rule is the share price alone, frozen as `rule-v1`. The riskiest 20% of jumps held 36% of the
  crashes, on train and in the one look at tune.

### Phase 7: Models

**Goal.** Estimate the risk of a crash and of being unable to sell.

**Steps**

1. Train a few simple models on train
2. Choose inside train, walking forward, and look at tune once
3. Check if an estimate of 30% really comes true about 30% of the time

- **Pass mark.** One model and its settings are fixed in writing, with its result on tune next to the simple rule. A
  model that does not beat the rule is reported as such.
- **The owner checks.** Read the comparison with the simple rule.
- **Main risk.** Trying so many models that one wins by luck.
- **Status.** Done. `model-v1`, a logistic regression, is frozen. The riskiest 20% held 42.9% of the crashes on train and 23.7% in the
  one look at tune. The share price held 36.4% and 36.2%. So the model is **not shown to be better than the share price**.

### Phase 8: Final test

**Goal.** Find out once how the fixed model does on jumps from 2022 on.

**Steps**

1. Write down the model, the rule and the way to judge them
2. Open the sealed period once
3. Report the result, good or bad

- **Pass mark.** The test ran one time, with nothing changed afterwards.
- **The owner checks.** Give a written go-ahead to open the seal.
- **Main risk.** Looking twice. Then the test period is no longer a test.
- **Status.** Prepared on 2 January 2027, not run. Waits for the go-ahead of the owner.

### Phase 9: Backend

**Goal.** A service that gives the data and estimates to a website.

**Steps**

1. Offer search, history and estimates
2. Add tests and limits on use
3. Say with every answer how old the data is

- **Pass mark.** All tests pass, and answers equal the numbers in the reports.
- **The owner checks.** Try some stocks.
- **Main risk.** The data licence may not allow showing prices in public. This must be settled first.
- **Status.** Built on the branch `build/app`. Phase record missing.

### Phase 10: Website

**Goal.** Show the results so that a beginner understands them.

**Steps**

1. Design the pages
2. Show charts, the evidence and its limits
3. Test on a phone

- **Pass mark.** A person who does not know the project can explain what a page says and what it does not say.
- **The owner checks.** Read every page as a beginner.
- **Main risk.** A reader takes an estimate for advice.
- **Status.** First version on the branch `build/app`. Nobody outside the project has tried it. Phase record missing.

### Phase 11: Launch

**Goal.** Put the project online and explain it.

**Steps**

1. Put the service and the website online
2. Start saving time-stamped estimates
3. Write the final readme and a short demo

- **Pass mark.** It runs for some days without a repair, and a stranger can use it with the readme alone.
- **The owner checks.** Read everything in public once more.
- **Main risk.** It breaks when the source of the data changes.
- **Status.** Planned.

## V2: smart and live

### Phase 12: AI agent

**Goal.** Answer questions in plain words, using only the project's own results.

**Steps**

1. Let the agent call the backend and nothing else
2. Make it show the source of each number
3. Test it with questions that try to get advice out of it

- **Pass mark.** It gives no number without a source, and refuses to give advice, on a fixed list of test questions.
- **The owner checks.** Ask it hard questions.
- **Main risk.** It makes up a number.
- **Status.** Planned.

### Phase 14: MCP server

**Goal.** Let other AI tools ask the project for its data in a standard way.

**Steps**

1. Offer a few read-only tools
2. Write how to use them
3. Test with two different programs

- **Pass mark.** Every tool returns the same numbers as the backend, and none can change anything.
- **The owner checks.** Connect it once.
- **Main risk.** It is used without its warnings and limits.
- **Status.** Planned.

### Phase 15: Live scoreboard

**Goal.** Show in public how the estimates turn out.

**Steps**

1. Save each estimate with its time, from launch on
2. Never change or delete a saved estimate
3. Compare with what happened once the 60 days are over

- **Pass mark.** Every saved estimate can be shown to be unchanged, and misses are shown next to hits.
- **The owner checks.** Compare some entries with the saved files.
- **Main risk.** Few jumps in the first months, so luck decides how it looks.
- **Status.** Planned.

### Phase 16: Monitoring, alerts and watchlist

**Goal.** Notice when something breaks, and let a user follow stocks.

**Steps**

1. Watch for missing data and strange estimates
2. Alert the owner about faults, and users about new jumps of a followed stock
3. Collect as little personal data as possible

- **Pass mark.** A planted fault is noticed, and an alert never says buy or sell.
- **The owner checks.** Break something on purpose.
- **Main risk.** An alert is read as a trading tip.
- **Status.** Planned.

## V3: research and scale

### Phase 8B: SME stocks

**Goal.** Repeat the study for the small-company sections of the exchanges.

**Steps**

1. Look for usable public data
2. Check its quality as in phase 0
3. If it is good, run the same rules as a separate study

- **Pass mark.** The data passes the same checks as the main data. If not, the phase stops with a report about why.
- **The owner checks.** Decide if the data is good enough.
- **Main risk.** There may be no usable data with a clear licence.
- **Status.** Planned, only if there is usable data.

### Phase 17: SEBI case library

**Goal.** See if stocks named in public SEBI orders look like our pattern.

**Steps**

1. Collect public orders by hand, with links
2. Note the stock and the dates that the order gives
3. Compare with our jumps and with similar stocks

- **Pass mark.** Every entry links to a public order and uses its words only.
- **The owner checks.** Read each entry.
- **Main risk.** It could read as an accusation. We describe orders and never add our own claim.
- **Status.** Planned.

### Phase 18: Stronger models

**Goal.** See if more advanced machine learning does better.

**Steps**

1. Try stronger models on train and tune
2. Fix the choice in writing
3. Judge it on estimates saved after launch

- **Pass mark.** The choice never used the test results of 2022 to 2026.
- **The owner checks.** Check in writing how the choice was made.
- **Main risk.** After phase 8 the test results are known, so they could steer the choice without anybody noticing.
- **Status.** Planned.

### Phase 13: Research paper

**Goal.** Write the study up for researchers.

**Steps**

1. Compare with earlier work
2. Write methods, results and limits
3. Ask somebody outside the project to read it

- **Pass mark.** Every number can be made again from the repo.
- **The owner checks.** Decide if the results are strong enough to write up.
- **Main risk.** The results are too weak or not new. Then there is no paper.
- **Status.** Planned, only if the results are strong enough.

### Phase 19: Public package, blog and feedback

**Goal.** Let others reuse the work and tell us what is wrong.

**Steps**

1. Publish the reusable code as a package
2. Write about what was learned, mistakes too
3. Collect and answer feedback

- **Pass mark.** A stranger can install it and repeat one result.
- **The owner checks.** Read the text before it is published.
- **Main risk.** It takes time to look after.
- **Status.** Planned.
