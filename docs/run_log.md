# Run log

Times are local (India). Newest at the bottom. This log covers the run where the owner was away and
approved Phase 1 and Phase 2 in advance.

## Phase 0 data problems 1 and 2, repeated for the owner

1. **Some price breaks are not adjusted.** KAUSHALYA goes from 9.85 to 965.50 with no recorded action
   and no factor change. In 2024, seven company rows open 1.5 times above or below the last close
   even after adjustment. Two have a rights issue on that day (BALKRISHNA, NAGREEKEXP). Five have no
   matching action (KAUSHALYA, KEEPLEARN, SHEKHAWATI, TIL, UEL). They could look like false jumps or
   false crashes.
2. **Late jumps have no full outcome.** Prices end on 2026-10-30. A full 60-day window is only
   certain for a jump up to 2026-07-28, and impossible after 2026-08-03.

## Log

| time | what was done | what failed or was found |
|---|---|---|
| 2026-12-31 15:57 | Read all project files. Checked the handoff folder. Git is clean at 000a4c4 | START_HERE.md and HANDOFF.md are not in the handoff folder, so they cannot be corrected |
| 2026-12-31 16:04 | Phase 1: wrote config, loader and 131 rule test cases first (all failed: no code), then the rule functions. 165 tests pass | Real bug found by rereading: days with an unknown market return were removed before counting, so the 61-day wait was wrong. A failing test was added first, then the fix. One test helper forgot to adjust its prices; the helper was fixed, not the rule |
| 2026-12-31 16:14 | Phase 1 self-review: fresh subagent as hostile reviewer, plus my own check that changed every config number by a little | My check: 7 numbers could change without a test noticing. Reviewer: 2 high, 5 medium and 6 low findings, listed in phase_01.md |
| 2026-12-31 16:23 | Phase 1 gate passed: 199 tests, ruff, format and mypy clean. All review findings fixed or recorded | The first weekly rule (2 weeks) was wrong and was changed to 3; see open decision 1 |
| 2026-12-31 16:26 | Phase 2: downloaded 2012-2026 and raw 2012 (43 new files, all checksums match). Raw 2012 equals adjusted 2012 in all 379,065 rows, so other raw years are skipped | nothing failed |
| 2026-12-31 16:28 | Explored identity, calendar and actions before writing the build. No duplicate keys, no missing ISIN | On 2012-11-11 only 14 funds traded and no company did. 15 company stocks changed symbol and ISIN together. BZ rows start only in July 2014 |
| 2026-12-31 16:31 | Built the panel 2012-2026 in about 10 seconds; 8 checks against the source files, 0 problems in every year | Two first-run test failures: my check joined on a clashing column name (last_traded_date) and my test read a CSV wrongly. Both fixed, no test weakened |
| 2026-12-31 16:39 | Added the command `exitrisk panel`, the quality report and the manual check file. Built the dataset five times: identical files | Found by comparing counts: reading year by year cut identity stretches at 31 December, giving 204 false "changed together" pairs instead of 51 and losing 2 action matches. No stock_id was wrong. Fixed with a test. The ID table also had ties in random order; fixed |
| 2026-12-31 16:39 | Fixed two bugs in action checks | A split filed together with a bonus used only the split ratio (21 false "unclear"). Actions after a stock's last trade, such as mergers, were dropped from the events. Tests failed first, then passed |
| 2026-12-31 16:45 | Second-method recount with pyarrow and plain Python: 6,863,438 rows, 3,819 stocks, 3,677 days, 2,136 breaks, no difference. Fresh reviewer finished: panel correct; 9 findings on identity lists, one DVR, report wording and test gaps | Fixing these next |
| 2026-12-31 16:51 | Fixed the review findings, tests first. Broke a copy of the code in 11 ways: all 11 caught. Rebuilt; the recount still agrees | 70 companies are cut in two, not 15: long gaps were not listed. One DVR counted as a company. Two DTIL dividends sat on another company. The report wrongly said tiny-price breaks matter. Five code paths had no real test |
| 2026-12-31 16:52 | Wrote the Phase 2 record, READMEs, schema and project state. ruff, format, mypy and pytest pass: 232 tests. Word files checked | Gate: passed except manual price check |
| 2026-12-31 16:56 | Fresh clone: downloaded all files again, rebuilt, ran all checks. Data files are byte-identical; 232 tests pass | Only download times and the measured memory differ in the reports |
| 2026-12-31 16:57 | Copied the files to the handoff folder and wrote LATEST_HANDOFF.md. The owner's Word files there were read, not changed | I had written 28 unusual sessions; counted by code it is 29. Corrected |
| 2026-12-31 17:22 | Phase 2b: tests first, then the owner's answers, comparison group, heavy activity and pattern. Rebuilt the dataset; 9 checks pass for 15 years; second-method recount agrees, 0 differences; 19 data files identical in three builds | My first join code failed on renamed stocks; tests caught it. One report sentence would have printed a variable name instead of a number. Report tables changed order between runs. All fixed with tests |
| 2026-12-31 17:38 | A fresh reviewer tried to break the rules. Fixed the findings, tests first, rebuilt twice (identical) and recounted (0 differences). Repeated the reviewer's 71 mistakes: 60 caught, 8 harmless, 3 no longer apply | Prices cannot be compared across the new joins: the publisher's factor starts again. Every join is now a price break (decision 26). The owner had the manual check file open, so Git was told to leave it alone during the run |
| 2026-12-31 17:44 | Locked the rules as version 1.0.0 after the owner approved decisions 26 to 35. Added the problem statement and the pending price check to the records. Searched every file and the full history for private content before publishing | Nothing private found. No study rule was run |
| 2026-12-31 17:48 | Published the repo with `main` and the tag `definitions-v1`. GitHub Actions passed on the first run. Turned on secret scanning and push protection | Nothing failed |
| 2026-12-31 17:55 | Removed the co-author line from all 14 commit messages after a full backup. Compared every old commit with its new version: files, authors, dates and order are the same. Moved the three tags to the matching commits. Turned attribution off in the Claude Code settings | Nothing failed. All commit IDs changed |
