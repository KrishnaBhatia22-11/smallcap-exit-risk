# Project state

**Pump-and-Dump Risk Radar: A Machine Learning System for Estimating Crash and Exit Risk After Sharp
Price Rises in Small Indian Stocks**

Last updated: 2027-01-02. Read this first in every session, then `CLAUDE.md`.

**Price check: closed.** A script compared our prices with NSE's own files and with Yahoo Finance. It was not done by
hand, and neither source is fully independent of our data. `reports/price_audit.md` says what we may claim.

## Published

| item | value |
|---|---|
| repo | https://github.com/KrishnaBhatia22-11/smallcap-exit-risk, public since 2026-12-31 |
| GitHub Actions | [all runs](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions). The first run **passed** on the files of commit `3ce8d1c`, before the commit messages were cleaned |
| Phases 4 and 5 | pushed on 2027-01-01, last commit `1619666`. GitHub Actions [passed](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions/runs/53147727520) |
| Phases 5B and 6, and the tag `rule-v1` | pushed on 2027-01-01, last commit `a3d4874`. GitHub Actions [passed](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions/runs/53166980198) |
| Phase 7, the tag `model-v1`, the new README and the guided tour | pushed on 2027-01-02. Result of GitHub Actions: see [all runs](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions) |
| branch `build/app` | **not pushed.** Backend, website and the written plan of the final test. It stays on the owner's computer |
| tags on GitHub | `definitions-v1` on commit `3ce8d1c`, `rule-v1` on `2240212`, `model-v1` on `d87c67c`, and `definitions-v1.1.0` for the locked rules |
| secret scanning and push protection | on |

## The question

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell? It is a historical study. A demo on the web is planned and not online. It is not a prediction service and not
investment advice. The repo keeps its short name, `smallcap-exit-risk`.

"Small" means **less traded**: outside the monthly list of the 500 most traded securities. We have no
company size. "Pump-and-dump-like" describes prices only. Never say a stock was manipulated.

## Where we are

| item | value |
|---|---|
| Phase 0, set up and check the data | passed |
| Phase 1, define and test the rules | passed |
| Phase 2, clean dataset 2012 to 2026 | passed. Prices compared by a script, see `reports/price_audit.md` |
| Phase 2b, finish the rules | passed. Version `1.0.0`, tag `definitions-v1` |
| Phase 3, find and check the jumps | **passed**, for the locked rules `1.1.0`. An AI planning chat looked at all 10 charts. The owner has not filled in the check file |
| Phase 4, outcomes | **passed**, accepted by the owner and published. An AI planning chat looked at all 20 charts. The owner has not filled in the check file |
| Phase 5, features | **passed**, accepted by the owner and published |
| Phase 5B, answers to two outside reviews | **passed**, accepted by the owner and published |
| Phase 6, simple rule | **passed**, frozen as `rule-v1`, accepted by the owner and published |
| Phase 7, models | **passed**, frozen as `model-v1`. Not shown to be better than the share price. Published |
| Phase 8, final test | prepared on `build/app`, **not run.** Waits for the go-ahead of the owner |
| Phases 9 and 10, backend and website | a first version on `build/app`, not published. A new design is in work |

All phases are in `docs/ROADMAP.md`. Phases 1, 2, 2b, 3, 4, 5, 5B and 6 were built while the owner was away, with approval given
in advance for those runs only. From now on the normal rule applies again: one phase at a time, with a plan and an
approval first.

## Exact next step

1. The owner reads `README.md` and `docs/START_HERE.md` as a stranger would.
2. The owner decides about the new design of the website, on `build/app`.
3. The final test on 2022 and later stays closed. Only the owner can approve it.

## Who looked at the charts

An AI planning chat looked at all 10 charts of Phase 3 and all 20 charts of Phase 4 and found no wrong label. That is
not a check by a person. The `my_` columns of both check files stay empty.

## Rules and their version

**Version `1.1.0`, LOCKED on 2026-12-31, tag `definitions-v1.1.0`.** No rule changes after the first outcome is seen,
except as a new version, with a reason, the owner's approval, and the old results kept next to the new ones.

What changed since `1.0.0`, always after jumps had been counted and before any outcome was calculated:

1. The market return is the middle 30-day return. The old line linked daily medians and ran too low.
2. Main trapped, exit gap and pattern results need a raw close of Rs 10 or more on the jump day.
3. A jump needs a rise of 50% of the stock itself, as well as 50 points more than the market.
4. Every demerger leaves the main results, also an adjusted one.
5. The 134 days in `config/doubtful_days_v1.csv` count as price breaks. No price was changed.
6. Every main result is shown with and without jumps that are seen late, and jumps that are heavy only through cheap
   locked days. One trapped rate for all prices is never shown.

Version `1.0.0` keeps its tag `definitions-v1`. No tag may ever move. The rules are in `docs/definitions.md`, and
every number is in `config/definitions.yaml`.

**The first outcome was seen on 2027-01-01,** with version `1.1.0`. From now on a rule can only change as a new version,
with the old results kept next to the new ones.

**The one look at tune for the simple rule is used.** `reports/phase6_tune_look.json` holds it. `config/rule_v1.json` and
the tag `rule-v1` never change. **Phase 7 used tune once too:** `reports/phase7_tune_look.json`. `config/model_v1.json` and the tag `model-v1`
never change. Tune may not be used again to choose or improve anything.

**Still forbidden:** anything about test jumps apart from jumps and stocks per year, and any price after 2021-12-31 in
an outcome, a feature, a check or a review. Columns that start with `future_` may never become features.

## Dataset version

`tejhq/indian-markets` at commit `627518cf9afbce750ebb25e9c4ef8e222f369585`. Downloaded: adjusted
prices, delivery and actions for 2012 to 2026, raw prices for 2012 and 2024, and the universe, symbol
history and demerger files. Checksums are in `reports/data_manifest.json`. Prices run to 2026-10-30.

## Folder map

| path | what is there |
|---|---|
| `config/` | `definitions.yaml` (rule numbers) and `data.yaml` (dataset version, check settings) |
| `data/` | downloaded and built files; never in Git |
| `docs/` | rules, decisions, data card, panel schema, phase records; see `docs/README.md` |
| `reports/` | reports made by commands |
| `src/exitrisk/ingest/` | download and first checks |
| `src/exitrisk/clean/` | builds and checks the clean dataset |
| `src/exitrisk/jumps/` | finds the jumps, and seals the test period |
| `src/exitrisk/checks/` | tries to prove the jump list wrong |
| `src/exitrisk/outcomes`, `evaluate` | what happened after a jump, the rates and their 95% ranges |
| `src/exitrisk/proofs/` | tries to prove the outcomes wrong, and the two feature checks that may see outcomes or raw files |
| `src/exitrisk/reporting/` | the reports, charts and Word files |
| `src/exitrisk/features` | 20 facts known on the jump day, for the whole list or one new jump |
| `src/exitrisk/models` | the guarded door to features and labels, the simple rule, and the two machine learning models |
| `tests/` | tests on tiny made-up tables, no internet |
| `api`, `web`, `agent`, `mcp_server` | a one-line README each |

## Key results

**What happened after the jumps,** 2012 to 2021, rules `1.1.0`. Source: `reports/phase4_outcomes.md`.

| result | after jumps | similar stocks | difference, points, with 95% range |
|---|---|---|---|
| crash, 3,426 jumps | 9.8% | 4.4% | **+5.4 (+3.9 to +7.1), higher after jumps** |
| crash in train, and in tune | 10.6%, 8.0% | 4.4%, 4.3% | +6.1, +3.8 |
| trapped, main group, 2,593 jumps | 7.6% | 2.0% | **+5.6 (+4.1 to +7.4), higher after jumps** |
| more than 5% higher after 60 days | 39.8% | 44.9% | -5.1 (-8.3 to -1.6) |
| crash, matches that swung as much during the rise. **Added later** | 9.5% | 5.7% | +3.8 (+2.3 to +5.3) |

- pattern: 7.1% of 2,701 main jumps. Heavy activity: no clear difference. Stops: 16, too few to judge
- path: 3,497 found, 25 could not be bought, 16 had a corporate action, 12 a price break, 18 had no match
- fake jumps -0.0 points. Second implementation: 20,651 windows, 0 differences. No version or sensitivity run changes the
  direction
- enough cases for a crash model. For a trapped model only just: exactly 100 in train, and 100 are needed
- **never say** that jumps cause crashes, that trapped means a loss, or that we predict

**Answers to two outside reviews. Added later.** Source: `reports/phase5b_checks.md`.

| question | answer |
|---|---|
| is trapped only the 5% limit? | 222 of 229 were first locked at 2% or 5%. With jump and match in EQ: +4.5 (+3.4 to +5.9). **We cannot separate more falling from narrower limits** |
| loss while stuck, 10% and 20% | +6.0 and +2.5, but nearly the same cases as trapped. No new support |
| a fall large for the stock, 2 and 3 times | +13.6 and +4.5. Most of such falls are no crashes |
| range with quarters and stocks | crash +3.4 to +7.6, trapped +3.6 to +8.0 |
| without Covid windows | crash +5.3, trapped +5.4. **Only 42 of 85 tune crashes remain** |
| market rules | ESM began 5 June 2023, in the sealed years. See `docs/market_rule_changes.md` |

**The simple rule, `rule-v1`:** price of one share on the jump day. Under Rs 20 high, Rs 20 to 80 medium, Rs 80 or more low.
Source: `reports/phase6_rule.md`.

| result | train, 2015 to 2019 | tune, one look |
|---|---|---|
| crashes among the riskiest 20%. Luck gives 20% | 36.4% (30.1% to 41.9%) | 36.2% (25.9% to 53.6%) |
| without Covid windows | | 43.4% (30.1% to 58.8%), 42 crashes |
| crash rate low, medium, high | 8.0%, 13.9%, 26.5% | 4.3%, 8.2%, 15.5% |
| points card R3, not chosen | 37.5% | 27.0% |
| trapped card, rough | 49.8% | 42.5% |

- second implementation: 15,276 answers, 0 differences. 1,000 shuffles: 20.0% to 22.1%
- **never say** that the rule is proven. We had seen crash rates by price before, and luck "holds up" in 669 of 1,000 shuffles

**Machine learning, `model-v1`:** logistic regression, 12 facts. Source: `reports/phase7_models.md`. Card: `docs/model_card.md`.

| crashes among the riskiest 20%. Luck gives 20% | train, 2015 to 2019 | tune, one look | without Covid windows |
|---|---|---|---|
| share price R1 | 36.4% | **36.2%** | 43.4% |
| M1 logistic regression, chosen | 42.9% (33.4% to 48.1%) | **23.7%** (7.5% to 65.0%) | 42.9% |
| M2 LightGBM | 41.0% | 27.2% | 35.7% |
| M1 minus R1, points, quarters | +6.5 (-2.4 to +11.1) | -12.5 (-25.4 to +20.5) | -0.5 |

- verdict, fixed words: **not shown to be better than the share price**. It may only say low, medium or high
- rough trapped model: 54.8% and 43.4%, not shown to be better than the rough card
- second implementation: 42,656 answers, 0 differences
- **never say** that machine learning beats the price, or quote 42.9% without 23.7%

**What was known on the jump day,** rules `1.1.0`. Source: `reports/phase5_features.md`.

| fact | value |
|---|---|
| features | 20 for each of 3,497 jumps. 12 in the crash set, 5 in the trapped set |
| leak checks | 0 changed values: cut, nonsense, later split, and the raw files cut on 20 days |
| second implementation, and a reviewer's own code | 0 differences |
| alarm, train only, line 0.75 | did not ring. Highest: `raw_price`, 0.66. **Not a ranking** |
| missing | 28 jumps miss at least one feature |
| near-copies | `days_since_high` and `fall_from_high`. No set holds both |
| train against tune | 4 features clearly differ: both market features, `own_return`, `largest_day_share` |

Load features only with `exitrisk.models.inputs`. Checks inside train must keep whole quarters together, because two
features almost give away the day.

**The jump list,** rules `1.1.0`. Source: `reports/phase3_jumps.md`.

| fact | value |
|---|---|
| train and tune jumps | 3,497 (2,414 and 1,083) from 1,241 stocks, in 107 months |
| test jumps, sealed | 1,988. Only counts per year may be shown |
| with rules `1.0.0`, and `1.1.0-rc1` | 5,025 jumps from 1,394 stocks, and 3,634 from 1,256 |
| second implementation | 3,868 against 3,868 jumps with the dropped ones, 0 differences |
| cut the data after 360 days | 0 answers changed |
| main, cheap and early jumps, for trapped results | 2,751, 139 and 607 |
| heavy activity at 3 times | 43.3% |
| at least one comparison stock | 99.4% |
| seen late, and heavy only through cheap locked days | 121, and 78 |
| a doubtful day or a demerger in the 30 days | 2 jumps, and 3 jumps |
| warning signs written in advance | 1 of 13 went off: price limits are weak for all prices together (46.0%). From Rs 10 up it is 4.5% |

**The clean dataset.** Source: `reports/phase2_data_quality.md`.

| fact, 2012 to 2026 | value |
|---|---|
| rows in the clean dataset | 6,862,047 |
| real trades, equal to the source on every trading day | 6,620,181. 14 fund rows of 2012-11-11 are left out |
| added no-trade rows, marked | 241,866 |
| stocks | 3,804: 3,182 companies, 385 funds, 232 rights entitlements, 5 DVRs |
| trading days | 3,676, from 2012-01-02 to 2026-10-30 |
| first possible jump day | 2012-05-09 |
| splits, bonuses and demergers adjusted | 570, 506 and 143 |
| splits, bonuses and demergers not adjusted or unclear | 2, 12 and 21 |
| raw against adjusted 2012 | no difference |

## Open problems, worst first

0. **Jumps and matches are not alike.** They match on turnover and price only. Jump stocks swing more, and part of the
   difference goes with that. A difference is not a cause.
0. **The jumps are not 3,497 separate pieces of evidence.** They come from 37 quarters. Our 95% ranges are a little too
   narrow, most of all in tune.
1. **Silence is not failure.** 494 companies are labelled stopped. The data does not say why, and only 2
   mergers are marked.
2. **Prices cannot be compared across a join.** 15 companies were joined across a new symbol and ISIN, and
   the publisher's factor starts again there. Each join counts as a price break. See decision 26.
3. **55 companies are cut in two** by a gap of more than 30 calendar days. They are labelled "came back
   later", not "stopped".
4. **Prices of companies that stopped trading** could hardly be compared with a second supplier: Yahoo has 72 of 549.
5. **NSE's files hide BZ trading before 9 July 2014,** so companies moved there look silent. The other missing days of
   April 2013 to June 2014 are real days without a trade.
6. **Late jumps have no full outcome.** After 2026-07-28 a full 60-day window is not certain.
7. **Large steps without an adjustment.** 65 company breaks are not tiny prices; 30 follow a long gap.
8. **Many companies vanish on one day:** 2015-01-29, 18 mass stops and 21 pauses. Cause not proven.
9. **Delivery is missing for all BE and BZ rows,** so "missing" is itself information.
10. **No licence yet.** The owner still has to choose one.

## Corrections

| date | what was wrong | what is right |
|---|---|---|
| 2026-12-31 | Claude said data to October 2026 covers the test period | It does not; late jumps are incomplete. The owner spotted this |
| 2026-12-31 | The approved decision assumed demergers are never adjusted | 166 of 193 are adjusted |
| 2026-12-31 | The dataset README says the actions file uses the ticker of the ex-date | Some actions use a later name |
| 2026-12-31 | The data card said the top-500 list uses the 63 days before it | It includes the list's own first day |
| 2026-12-31 | Claude's first quality report said 15 companies are cut in two | 70 are. A reviewer spotted this |
| 2026-12-31 | Claude's first quality report said tiny-price breaks could lower the rates | They cannot remove any jump under the rules |
| 2026-12-31 | The market line of rules `1.0.0` ran too low, -6.1% per 30 days against +0.3%, so jumps were too easy | Rules `1.1.0-rc1`. Seen when we asked why 1,618 jumps rose less than 50% themselves |
| 2026-12-31 | Claude's first Phase 3 report said that 0 of 5 warning signs went off | 1 of 6. It left out the fake price limits. A reviewer spotted this |
| 2026-12-31 | Claude's second Phase 3 report told how many old jumps fell into the wait after a new jump | Forbidden: it uses days after a jump. Removed and logged. A reviewer spotted this |
| 2026-12-31 | 418 jumps of `1.1.0-rc1` had risen less than 50% themselves, while the market fell | A jump must now also rise 50% itself |
| 2026-12-31 | Claude's text called all 134 doubtful days "probably wrong" | 84 have weak evidence only. A reviewer spotted this |
| 2026-12-31 | Claude's first text for decision 26 blamed only company restructuring for the price steps at joins | In 9 of 15 the publisher's factor starts again. A reviewer spotted this |
| 2027-01-01 | Claude's first Phase 4 report made claims that were too strong: a "fair" comparison, heavy activity, and trapped without saying that it is not always a loss | Reworded. No planned number changed. A reviewer spotted this |
| 2027-01-01 | The planned check of similar swings looks only at days before the rise | Said on the first page, and a further check is under "Added later" |
| 2027-01-01 | Claude's first Phase 5 report would have said "No leak found" whatever the checks gave, and did not name that its leak tests start from the finished dataset | The sentence depends on the result, and a fourth test starts from the raw files. A reviewer spotted this |
| 2027-01-01 | The feature plan calls the two swings "the usual size of a daily move" | They measure how uneven the moves are. Formula unchanged |

| 2027-01-01 | Claude's first 5B report said that most of the trapped result remains in series EQ, and not that 97% of the cases are at narrow limits | Said in bold now. A reviewer spotted this |
| 2027-01-01 | Claude's first `model` command would have spent the look at tune even if a check on train had failed, and gave reasons that pointed the wrong way for a quarter of the jumps | Both repaired before the look. A reviewer spotted this |
| 2027-01-01 | The first `rule` command would have opened tune in any run after the freeze | It needs a flag and the tag. Found by a reviewer before the look |

## How we work

- Plan and review in Claude chat, build in Claude Code. One prompt at a time.
- One phase at a time. A plan comes first, then approval, then the build.
- Every phase ends with a report, a phase record (`.md` and `.docx`) and an update to this file.
- Commits stay local until the owner says to push. The GitHub account is KrishnaBhatia22-11. The repo is public,
  so check for private content before every push.

## Commands

```powershell
uv sync
uv run exitrisk download --years 2012-2026
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk outcomes
uv run exitrisk features
uv run exitrisk review-checks
uv run exitrisk rule
uv run exitrisk rule --fact raw_price=33.55
uv run exitrisk model
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```
