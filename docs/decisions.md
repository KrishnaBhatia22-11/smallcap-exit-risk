# Decisions

Newest at the bottom. Phase 1 decisions made in advance are in `docs/phase1_approved_decisions.md`.

| date | choice | reason | rejected option |
|---|---|---|---|
| 2026-12-31 | Pin the dataset to commit `627518cf` | The publisher updates it often; a fixed version gives the same files every time | Always use the newest version |
| 2026-12-31 | Read the file list first and stop if a wanted file is missing | A guessed name fails late or fetches the wrong file | Build web addresses from guessed names |
| 2026-12-31 | Check SHA-256 against the published value on every run | A file can be damaged and keep the same size | Compare file size only |
| 2026-12-31 | Refuse to mix two dataset versions in `data/raw` | Mixed versions would give results nobody can repeat | Overwrite old files quietly |
| 2026-12-31 | Download the raw 2024 prices once | Matching column names do not prove matching values | Trust the column names |
| 2026-12-31 | Keep both price files for 2024. Proposal, not yet approved: skip raw files in Phase 2 | All 547,291 rows match in every shared column, but only 2024 was checked | Skip raw files without telling the owner |
| 2026-12-31 | Read only the date columns of the 2010 and 2026 files | Gives the true first and last dates without downloading more years | Report 2024 dates as if they were the dataset's dates |
| 2026-12-31 | Add `demerger_factors` | Shows which demergers were adjusted | Judge demergers from price moves |
| 2026-12-31 | Leave the demerger decision unchanged and mark it "to be confirmed in Phase 1" | Evidence disagrees with it, but the owner decides | Change it silently |
| 2026-12-31 | Read the kind of security from the ISIN | EQ and BE rows include funds and rights entitlements | Guess from the symbol's ending |
| 2026-12-31 | Estimate nothing for missing rows | "No trade" and "bad row removed" cannot be told apart | Invent a split between the two |
| 2026-12-31 | Keep numbers used by data checks in `config/data.yaml` | They are easy to see and change; they are not study definitions | Type them into the code |
| 2026-12-31 | Keep list numbers as plain text in Word files | Word's own numbering runs on from one list to the next | Word automatic numbering |
| 2026-12-31 | Run pre-commit hooks from the project's own tools | Same versions as `uv.lock` | Download separate hook versions |
| 2026-12-31 | Add `types-PyYAML` (approved) and a mypy exception for pyarrow | PyYAML has a types package; pyarrow ships none | Turn off strict checking |
| 2026-12-31 | Run the GitHub checks on Windows | The project is built and used on Windows | Linux only |
| 2026-12-31 | Use a GitHub no-reply address for this repo only | Commits store an email address forever | Use the personal address |
| 2026-12-31 | Owner approved Phase 1 and 2 in advance and answered the open questions | Recorded at the top of `docs/phase1_approved_decisions.md` | Wait for each approval |
| 2026-12-31 | Tag the rules `definitions-v1-rc1`, not `definitions-v1` | The owner must review them first | Lock them without review |
| 2026-12-31 | One config file with a strict loader, and a test that finds numbers typed in rule code | A number in two places will one day differ | Trust ourselves to remember |
| 2026-12-31 | Outcome rules work on one stock at a time in plain Python | Easy to read and test; there will be far fewer jumps than price rows | One large table expression |
| 2026-12-31 | Weekly trading needs a trade in 3 weeks, and never applies to a stock that stops | Two reviews showed that looser rules hide the worst cases | The literal reading, reported separately |
| 2026-12-31 | An identity link uses only what was known on the new ISIN's first day | A later row must not change an earlier jump | Compare the full histories of both ISINs |
| 2026-12-31 | Event names come from a fixed list; anything else is an error | A misspelled name would quietly exclude nothing | Accept any text |
| 2026-12-31 | Stop with an error on two rows for one stock and day, on a missing ISIN, or on a missing security type | A quiet mistake would shift every day count | Drop or guess |
| 2026-12-31 | Skip the raw files of 2013 to 2026 | Raw and adjusted 2012 match in all 379,065 rows and 11 columns, as in 2024 | Download 14 more years |
| 2026-12-31 | Build one year at a time and carry the last row of each stock forward | Less memory, and gaps across a new year are still filled | Load all years at once |
| 2026-12-31 | Leave prices empty on added rows | They can never be mistaken for real trades | Copy the last price into open, high, low and close |
| 2026-12-31 | Call an action adjusted only if the factor moved within 1% of what the notice says | The word of the source is not proof | Trust the type of action |
| 2026-12-31 | Keep an action dated after a stock's last trade as an event | A merger often comes after the last trade | Drop it |
| 2026-12-31 | Name GATECHDVR as a DVR in the rules; version is now 1.0.0-rc2 | Its ISIN looks like an ordinary share, but the owner excluded DVRs | Trust the ISIN alone |
| 2026-12-31 | List companies that come back under a new symbol and ISIN, whatever the gap | A reviewer found 49 that were listed nowhere | List only gaps up to 30 days |
| 2026-12-31 | When ISIN and symbol point to two trading stocks, use the symbol | Two notices for DTIL carry another company's ISIN | Always trust the ISIN |
| 2026-12-31 | Never overwrite the manual check file | It may hold the owner's notes | Write it again on each build |
| 2026-12-31 | Owner answered open decisions 1 to 25; rules are now 1.0.0-rc3 | Each answer is written under its item in `docs/open_decisions.md` | Leave the rules as they were |
| 2026-12-31 | Add a comparison group: up to 5 similar stocks per jump, matched on day t-30 | A crash rate means little without a normal rate beside it | Compare with all small stocks |
| 2026-12-31 | Do not replace a match that is left out later | The reason lies after day t | Take the sixth-nearest stock |
| 2026-12-31 | Add heavy activity and the pump-and-dump-like pattern | The owner asked for it. It is an outcome and never says manipulation | Leave it out |
| 2026-12-31 | A test forbids `features/` from importing outcomes or rates | A rule on paper can be forgotten | Rely on care |
| 2026-12-31 | Join a new symbol and ISIN only for companies, on the new ISIN's first day | The owner's rule; fund codes name the fund house | Join every kind of security |
| 2026-12-31 | The jump date itself decides whether trapped results are main | Nobody can forget to pass the date later | A separate list of dates |
| 2026-12-31 | Leave rows of sessions without a company out of the panel, and list them in the report | They are not trading days | Keep rows without a day number |
| 2026-12-31 | Copy documents to `Project Files` on the Desktop | The owner asked for it | The old handoff folder |
| 2026-12-31 | Every join under a new symbol and ISIN is a price break. Confirmed by the owner in decision 26 | The publisher's factor does not carry over, so prices on both sides cannot be compared | Trust steps under 1.5 times, or rescale the old prices |
| 2026-12-31 | A company may go back to an older symbol and still be joined | The owner's rule asks only for code, type, gap, new ISIN and one fit | My first version refused it |
| 2026-12-31 | Owner approved open decisions 26 to 35 as they are. Rules locked as version 1.0.0, tag `definitions-v1` | The rules must be fixed before any result is seen. No number and no rule logic changed since `definitions-v1-rc3` | Keep the rules open during Phase 3 |
| 2026-12-31 | Publish the repo on GitHub without a licence | The owner approved the push. The licence is still to be decided | Pick a licence without asking |
| 2026-12-31 | Commit messages were cleaned of co-author lines, so all commit IDs changed. Files, authors, dates and order are the same | The owner asked for it | Keep the old messages |
| 2026-12-31 | Keep the first run of Phase 3 and its report unchanged, in `reports/phase3_rules_1.0.0/` | Nobody can say later that a bad first result was hidden | Overwrite it with the new run |
| 2026-12-31 | **Rules 1.1.0-rc1, change 1: the market return is the middle 30-day return.** Approved by the owner | The old line linked the middle return of each day and ran too low: -6.1% per 30 days against +0.3%. In train and tune small stocks fell on 51.9% of their days and rose on 45.2%, but a rise was 2.6% on average and a fall 2.1%. The middle of one day misses the large rises, and linking adds up the miss. So 1,618 of 5,025 jumps rose less than 50% themselves. Found after the first run, by asking why so many jumps had a small stock return. We had seen jump counts, but no outcome | Keep the locked rule and only warn; use the average, which a few extreme stocks can move |
| 2026-12-31 | **Rules 1.1.0-rc1, change 2: main trapped, exit gap and pattern results start at a raw close of Rs 10.** Approved by the owner | Under Rs 5 a fake limit matches 84.2% as often as a real one, so a locked day says little there. From Rs 10 to 20 it is 7.2%. Cheaper jumps are shown apart, and crash results use every price | Leave cheap jumps out completely; choose another price after seeing outcomes |
| 2026-12-31 | The guess for the new number of jumps is 3,600 to 3,670 | An extra check of the first run had already counted 3,634. We say so, because it is not a real guess | Pretend not to know |
| 2026-12-31 | Compare the two lists on the same stock and day only | Looking for a later jump of the same stock would use prices after a jump day | Count jumps that moved by some days |
| 2026-12-31 | In the jump code only the sealing step may read prices from 2022 on, and it must say so with a clear word. About the test period it returns counts only. Building and checking the clean dataset still reads every year, as in Phase 2. (Corrected after the second review: the first text said "the only code") | Before, only the finished file was guarded, not the prices | Trust ourselves to pass a date |
| 2026-12-31 | Do not show how many test jumps were dropped at the end of the data | The owner allows jumps and stocks per year only. The first report shows that number, which is one too many. It stays there, because that report is not rewritten | Keep the third number |
| 2026-12-31 | Take a sentence out of the report that told how many old jumps fell into the wait after a new jump | It says something about prices after a jump day, which the owner had just forbidden. A reviewer found it. It is logged openly in `run_log.md` | Leave it, because it is not an outcome |
| 2026-12-31 | Mark jumps that are "seen late": already 50% above the market the day before, but the stock did not count as small then | A reviewer found that this weakness of rule 7 was named but never counted. They stay in the list. The rule is unchanged | Remove them, which would change a rule |
| 2026-12-31 | Count warning signs by written line, 10 in all, and not by table row, 12 | Two lines name two limits each. Counting rows makes one warning look smaller | Keep "1 of 12" |
| 2026-12-31 | Compare the old rule with the list of the first run by a checksum of stock and date | Before, only the yearly counts were compared, while the text said "the list" | Change only the text |
| 2026-12-31 | **Rules 1.1.0-rc2, change 1: a jump needs an own return of 0.50 too.** Approved by the owner. We had seen jump counts of two versions, but no outcome | 418 of the 3,634 jumps of rc1 rose less than 50% themselves. They passed because the middle stock fell. That is not a sharp price rise | Keep them and show results without them |
| 2026-12-31 | **Rules 1.1.0-rc2, change 2: every demerger leaves the main results,** also an adjusted one. Counted, and shown put back. Approved by the owner | A price check found that 3 to 6 of 98 demerger adjustments are probably wrong | Leave out only the ones that look wrong, which means judging each by its price |
| 2026-12-31 | **Rules 1.1.0-rc2, change 3: every day on the error list of the price check is a price break.** Approved by the owner | We know that these days are doubtful. No price is changed, because a corrected price would be our own invention | Correct the prices; use only the days marked strong |
| 2026-12-31 | The list of doubtful days is `config/doubtful_days_v1.csv`, and the rules hold its checksum | So nobody can change the list after the lock without a new version | Keep it with the data, outside Git |
| 2026-12-31 | The build stops if a doubtful day does not fit a stock and a day on which it traded | A misspelled code would quietly do nothing | Skip days that do not fit |
| 2026-12-31 | The jump runs of the sensitivity test change only the line for the excess return. The own return stays at 0.50 | Rule 22 says that one value changes at a time | Move both lines together |
| 2026-12-31 | A late jump is one whose stock was already *in a jump*, by both returns, on its last traded day before | "In a jump" now means both returns, so the mark must use the same words | Keep the old mark, which looked at the excess only |
| 2026-12-31 | Save the marks `late` and `heavy_only_cheap_locks` with every jump, and write both into the rules | The owner wants every main result with and without them. The meaning must be fixed before an outcome is seen | Define them in Phase 4 |
| 2026-12-31 | Replace the results version "without any demerger" by "with demergers put back" | Demergers are now out of the main results, so the old version would equal the main one | Keep a version that says nothing |
| 2026-12-31 | The 20-row price check is closed. A script compared the rows; 17 match, SGIL matches after an adjustment, SHILPI and LLOYDELENG were not found | The owner closed it. We say that it was automatic, and that Yahoo and NSE's files are not fully independent of our data | Call it a manual check |
| 2026-12-31 | Keep the report of rc1 unchanged in `reports/phase3_rules_1.1.0-rc1/` | The same as for 1.0.0: an earlier result must stay visible | Overwrite it |
| 2026-12-31 | The event files hold a checksum of the rules that made them, and `exitrisk jumps` refuses other ones | A reviewer found that old events could be used with a new list of doubtful days, and the gate would pass | Trust that nobody forgets to build again |
| 2026-12-31 | Name two gaps of the mark "seen late" as a weakness, and do not widen it | Widening changes a rule beyond what the owner approved. See open decision 44 | Change it without asking |
| 2026-12-31 | Say "wrong or may be wrong" about the doubtful days | 84 of the 134 have weak evidence, so "probably wrong" was too strong. A reviewer found it | Use only the strong ones |
| 2027-01-01 | **Phase 4 plan written and committed before the first real run,** with all code and tests. Every output names the commit | A plan written after seeing results can be bent to fit them | Write the analysis first and explain it later |
| 2027-01-01 | Open decision 44: the rule for late jumps stays. Jumps that had to wait out the 61 days are counted, and the main result is shown without them. Decided by the owner | A change would need a new version, and the extra check shows if it matters | Widen the mark |
| 2027-01-01 | Open decision 45: the group `earlier` gets trapped counts only, never a rate. Decided by the owner | It holds every price, and its trapped cases are doubtful | Split it at Rs 10 in a new version |
| 2027-01-01 | Phase 4 works from a copy of the data that ends on 2021-12-31 | Then no later price can reach a result, not even by mistake. The saved stop labels are not copied, because they know what happened until 2026 | Filter the dates in each step |
| 2027-01-01 | Cut off the added no-trade rows after the last real trade of a stock in the copy | Such a row exists only because the stock traded again after 2021. It would give away the future | Keep them, and mark fewer stocks as silent |
| 2027-01-01 | 95% ranges come from drawing whole quarters 10,000 times | Jumps come in waves and their windows overlap. On made-up waves, ranges from single jumps hold the truth in only 68% to 86% of the cases, and ranges from quarters in 91% to 94% | Treat each jump as its own piece of evidence |
| 2027-01-01 | Say "too few to judge" if fewer than 30 jumps, or fewer than 30 bad endings, are behind a verdict | A rate from a few cases jumps around | Show every rate alike |
| 2027-01-01 | Call our comparison biased if 20 sets of fake jumps differ by more than 1 point on average, or if more than 4 of their ranges leave out zero | The line must be fixed before we see the answer | Judge it afterwards |
| 2027-01-01 | The checks of Phase 4 live in their own folder, `proofs` | Two old tests forbid outcome code in the folder `checks`, which the jump command uses. They failed when I put it there, and I moved the code, not the tests | Loosen the tests |
| 2027-01-01 | Keep the first run of Phase 4 unchanged in `reports/phase4_first_run/`, and let the command compare every planned number with it | An earlier result must stay visible, and "nothing changed" must be shown by code | Overwrite it, or only say so |
| 2027-01-01 | The reviewer's new checks stand in a part called "Added later": swings during the rise, two kinds of heavy activity, trapped below entry, first jump of each stock, strongest quarters, ranges from fewer quarters | They were thought of after the results were seen, so they can never support a main claim | Replace the planned check, or leave them out |
| 2027-01-01 | The first page names the weaker result with similar swings during the rise, +3.8 points, next to the main one | A reader who sees only +5.4 would believe too much | Name it only at the end |
| 2027-01-01 | No 95% ranges in the tables by year, and a warning at every range of tune | On made-up data ranges from 4 quarters held the truth in 73% to 79% of the cases, and from 7 quarters in 80% to 87% | Show them without a word |
| 2027-01-01 | "Heavy activity goes with bad endings" is called "not supported" | Its ranges hold zero. The written warning sign asked only if the rate is the same or lower, and that was too easy to pass | Keep "sign did not go off" alone |
| 2027-01-01 | Owner accepted Phase 4 and answered open decisions 46 to 48: publish, crash model first with trapped as a rough second model, and decide on a paper after the final test | Each answer is written under its item in `docs/open_decisions.md` | Keep the results local until the final test |
| 2027-01-01 | The README names the smaller gap of +3.8 points and that most jumps did not crash, next to the main result | A reader who sees only +5.4 would believe too much | Name the main result alone |
| 2027-01-01 | The features of Phase 5 come from a plan that was committed before any code. 20 features, 12 for the crash model, 5 for the trapped one | There are only 254 crashes and 100 trapped cases in train. Every choice has a reason in `docs/feature_plan_phase5.md` | Try many features and keep what fits |
| 2027-01-01 | Leave the excess return out | It is exactly own return minus market return, so it adds nothing | Keep all three |
| 2027-01-01 | *Late* and *waited* become one feature, `old_rise` | Each covers about 3% of the jumps and both mean that the rise began long before | Two rare marks |
| 2027-01-01 | A day on our list of doubtful days is no price break for a feature | The list was made in 2026. Nobody had it on the jump day | Use it, which is a small leak |
| 2027-01-01 | `listed_days` stops at 250, and turnover is compared with other stocks of the same day | Otherwise both numbers would grow with the calendar year | Plain numbers |
| 2027-01-01 | Labels are in their own file, and a guard refuses files that changed after the checks or a date that does not fit its period | One wrong join would be enough to spoil a model. A reviewer showed that a check of names alone is not enough | One file, and care |
| 2027-01-01 | A fourth leak test cuts the **raw** files on 20 days and builds the whole dataset again. Added after the review | The other tests start from the finished dataset, so they could not see a look-ahead made while it was built | Only name the blind spot |
| 2027-01-01 | The function for one new jump refuses a history with holes, double rows or a late start, and asks up to which day the events are complete | A reviewer showed that it gave wrong numbers without any error. The live demo will use it | Trust the caller |
| 2027-01-01 | The two swings keep their formula, and only their description changes: they measure how uneven the moves are | The plan is fixed, and the words in it were not exact | Change the formula after seeing values |
| 2027-01-01 | The nonsense test fills 95 days after the jump and drops the later ones. The plan says every later day | The longest window in the rules is 90 days, and it keeps the test at about an hour. The cut test removes every later day | Fill all years with nonsense |
