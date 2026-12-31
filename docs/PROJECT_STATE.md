# Project state

**Pump-and-Dump Risk Radar: A Machine Learning System for Estimating Crash and Exit Risk After Sharp
Price Rises in Small Indian Stocks**

Last updated: 2026-12-31. Read this first in every session, then `CLAUDE.md`.

**PENDING, OWNER'S JOB:** the 20-row price check in `reports/phase2_manual_check.csv` is not done. The new
chat must remind the owner before Phase 3 starts and explain it step by step. Phase 4 results must not be
published or used on a resume until it is done. Until then, never say that prices were checked against
another source.

## Published

| item | value |
|---|---|
| repo | https://github.com/KrishnaBhatia22-11/smallcap-exit-risk, public since 2026-12-31 |
| GitHub Actions | [all runs](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions). The first run **passed** on the files of commit `3ce8d1c`, before the commit messages were cleaned |
| tags on GitHub | `definitions-v1` only, on commit `3ce8d1c` |
| secret scanning and push protection | on |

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
| Phase 2b, finish the rules | passed. The rules are **LOCKED**: version `1.0.0`, tag `definitions-v1` |
| Phase 3 | not started and **not approved** |

Phases 1, 2 and 2b were built while the owner was away, with approval given in advance for those runs only.
From now on the normal rule applies again: one phase at a time, with a plan and an approval first.

## Exact next step

1. The new chat reminds the owner of the pending price check above and explains it step by step.
2. The new chat writes a **plan** for Phase 3, price limits and jumps. The owner approves it before anything is
   built.

## Rules and their version

**The rules are LOCKED.** Version `1.0.0`, approved by the owner on 2026-12-31, tag `definitions-v1`. Any later
change needs a new version, a reason in `docs/decisions.md` and the owner's approval.

The rules are in `docs/definitions.md`. Every number is in `config/definitions.yaml`. All 35 open decisions are
answered in `docs/open_decisions.md`. No number and no rule logic changed since `definitions-v1-rc3`. The older
tags `definitions-v1-rc1` and `definitions-v1-rc3` exist only on the owner's computer.

The jump, outcome and rate rules have **never been run on real data**.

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
| `src/exitrisk/jumps`, `outcomes`, `evaluate` | the study rules, tested on made-up tables only |
| `src/exitrisk/reporting/` | quality report and Word files |
| `src/exitrisk/features` | heavy activity, known on the jump day; tested on made-up tables only |
| `src/exitrisk/models` | empty |
| `tests/` | tests on tiny made-up tables, no internet |
| `api`, `web`, `agent`, `mcp_server` | a one-line README each |

## Key results

These describe the data only. There are no study results: jump rate [X], crash rate [X], trapped
rate [X], comparison rate [X], pattern share [X]. Source: `reports/phase2_data_quality.md`.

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
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```
