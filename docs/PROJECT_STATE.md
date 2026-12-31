# Project state

**Pump-and-Dump Risk Radar: A Machine Learning System for Estimating Crash and Exit Risk After Sharp
Price Rises in Small Indian Stocks**

Last updated: 2026-12-31. Read this first in every session, then `CLAUDE.md`.

**PENDING, OWNER'S JOB, BEFORE PHASE 4 STARTS:** finish the 20-row price check. The owner chose to start Phase 3
with it still open. So far the planning chat compared 10 of the 20 rows with public price pages: 9 match and 1 has
a likely explanation (`reports/phase2_price_check_web.md`). All ten are from 2021 or later. **The 10 rows from 2012
to 2020 are not checked, so no price of the training years was checked against another source.** Never say
otherwise. The second job is to look at the ten charts of Phase 3 (`reports/phase3_manual_check.csv`).

## Published

| item | value |
|---|---|
| repo | https://github.com/KrishnaBhatia22-11/smallcap-exit-risk, public since 2026-12-31 |
| GitHub Actions | [all runs](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions). The first run **passed** on the files of commit `3ce8d1c`, before the commit messages were cleaned |
| tags on GitHub | `definitions-v1` only, on commit `3ce8d1c` |
| secret scanning and push protection | on |

Everything from Phase 3 is **committed locally and not pushed**. GitHub still shows the state before Phase 3.

## The question

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell? It is a historical study with a live demo. It is not a prediction service and not
investment advice. The repo keeps its short name, `smallcap-exit-risk`.

"Small" means **less traded**: outside the monthly list of the 500 most traded securities. We have no
company size. "Pump-and-dump-like" describes prices only. Never say a stock was manipulated.

## Where we are

| item | value |
|---|---|
| Phase 0, set up and check the data | passed |
| Phase 1, define and test the rules | passed |
| Phase 2, clean dataset 2012 to 2026 | **passed except manual price check** |
| Phase 2b, finish the rules | passed. Version `1.0.0`, tag `definitions-v1` |
| Phase 3, find and check the jumps | **passed**, for rules `1.1.0-rc1`. The owner's two checks are open |
| Phase 4, outcomes | not started and **not approved** |

Phases 1, 2, 2b and 3 were built while the owner was away, with approval given in advance for those runs only.
From now on the normal rule applies again: one phase at a time, with a plan and an approval first.

## Exact next step

1. The owner looks at the ten charts, with the 5 steps in `docs/phase3_explained.md`.
2. The owner checks the 10 open price rows from 2012 to 2020.
3. The owner answers open decisions 36 to 43. Then the rules can be locked as `1.1.0`.
4. Only then: a **plan** for Phase 4, which the owner approves before anything is built.

## Rules and their version

**Version `1.1.0-rc1`, not locked yet.** Local tag `definitions-v1.1.0-rc1`. The owner approved two changes to
`1.0.0` on 2026-12-31, after the jumps had been counted and before any outcome was calculated:

1. The market return is the middle 30-day return. The old line linked daily medians and ran too low.
2. Main trapped, exit gap and pattern results need a raw close of Rs 10 or more on the jump day.

Version `1.0.0` keeps its tag `definitions-v1`, which must never move. The rules are in `docs/definitions.md`, and
every number is in `config/definitions.yaml`. A change needs a new version, a reason in `docs/decisions.md` and the
owner's approval.

The outcome and rate rules have **never been run on real data**. The jump rules have, since Phase 3.

**Three things that stay forbidden until the owner says so:** any outcome; anything about test jumps apart from
jumps and stocks per year; any price or jump after a jump day, in any check or review.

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
| `src/exitrisk/outcomes`, `evaluate` | what happens after a jump, and the rates; tested on made-up tables only |
| `src/exitrisk/reporting/` | quality report and Word files |
| `src/exitrisk/features` | heavy activity, known on the jump day |
| `src/exitrisk/models` | empty |
| `tests/` | tests on tiny made-up tables, no internet |
| `api`, `web`, `agent`, `mcp_server` | a one-line README each |

## Key results

There are no study results: crash rate [X], trapped rate [X], comparison rate [X], pattern share [X].

**The jump list,** rules `1.1.0-rc1`. Source: `reports/phase3_jumps.md`.

| fact | value |
|---|---|
| train and tune jumps | 3,634 (2,518 and 1,116) from 1,256 stocks, in 108 months |
| test jumps, sealed | 2,109. Only counts per year may be shown |
| with rules `1.0.0` | 5,025 jumps from 1,394 stocks. 1,496 are the same stock and day |
| second program | 4,029 against 4,029 jumps with the dropped ones, 0 differences |
| cut the data after 358 days | 0 answers changed |
| main, cheap and early jumps, for trapped results | 2,847, 156 and 631 |
| heavy activity at 3 times | 42.4% |
| at least one comparison stock | 99.4% |
| warning signs written in advance | 1 of 10 went off: price limits are weak for all prices together (46.0%). From Rs 10 up it is 4.5% |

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

0. **The jumps are not 3,634 separate pieces of evidence.** They come in waves. Phase 4 must leave out whole months
   and see how much its rates move.
1. **Silence is not failure.** 494 companies are labelled stopped. The data does not say why, and only 2
   mergers are marked.
2. **Prices cannot be compared across a join.** 15 companies were joined across a new symbol and ISIN, and
   the publisher's factor starts again there. Each join counts as a price break. See decision 26.
3. **55 companies are cut in two** by a gap of more than 30 calendar days. They are labelled "came back
   later", not "stopped".
4. **April 2013 to early 2014 has many missing days** for small companies.
5. **No BZ rows before July 2014,** so companies moved there look silent.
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
| 2026-12-31 | Claude's first text for decision 26 blamed only company restructuring for the price steps at joins | In 9 of 15 the publisher's factor starts again. A reviewer spotted this |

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
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```
