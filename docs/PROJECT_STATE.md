# Project state

Last updated: 2026-12-31. Read this first in every session, then `CLAUDE.md`.

## The question

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell? It is a historical study with a live demo. It is not a prediction service and not
investment advice.

## Where we are

| item | value |
|---|---|
| Phase 0, set up and check the data | passed |
| Phase 1, define and test the rules | passed. Tag `definitions-v1-rc1`. **Not locked** until the owner reviews the rules |
| Phase 2, clean dataset 2012 to 2026 | **passed except manual price check** |
| Phase 3 | not started and **not approved** |

Phases 1 and 2 were built while the owner was away, with approval given in advance for that run only.
From now on the normal rule applies again: one phase at a time, with a plan and an approval first.

## Exact next step

1. The owner compares the 20 rows in `reports/phase2_manual_check.csv` with another source by hand and
   fills in the `my_` columns.
2. The owner reviews `docs/definitions.md` and answers `docs/open_decisions.md` (25 items). The most
   important are 1, 2, 18, 19 and 20.
3. Claude Code applies the answers, logs them, and tags the rules `definitions-v1`.
4. Only then: a plan for Phase 3, and approval.

## Rules and their version

The rules are in `docs/definitions.md`. Every number is in `config/definitions.yaml`, version
`1.0.0-rc2`. The only change since the tag `definitions-v1-rc1` is that one DVR, GATECHDVR, is named so
that it is left out. The owner's answers are at the top of `docs/phase1_approved_decisions.md`.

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
| `src/exitrisk/features`, `models` | empty |
| `tests/` | tests on tiny made-up tables, no internet |
| `api`, `web`, `agent`, `mcp_server` | a one-line README each |

## Key results

These describe the data only. There are no study results: jump rate [X], crash rate [X], trapped
rate [X]. Source: `reports/phase2_data_quality.md`.

| fact, 2012 to 2026 | value |
|---|---|
| rows in the clean dataset | 6,863,438 |
| real trades, equal to the source in every year | 6,620,195 |
| added no-trade rows, marked | 243,243 |
| stocks | 3,819: 3,197 companies, 385 funds, 232 rights entitlements, 5 DVRs |
| trading days | 3,677, from 2012-01-02 to 2026-10-30 |
| first possible jump day | 2012-05-09 |
| splits, bonuses and demergers adjusted | 570, 506 and 143 |
| splits, bonuses and demergers not adjusted or unclear | 2, 12 and 21 |
| raw against adjusted 2012 | no difference |

## Open problems, worst first

1. **Silence is not failure.** 563 companies stopped more than 60 trading days before the end. The
   data does not say why, and only 2 mergers are marked.
2. **70 companies are cut in two** by a new symbol and ISIN or a long gap. The first half looks
   stopped.
3. **Many companies vanish on one day:** 2015-01-29, 19 ended and 21 paused. Cause not proven.
4. **April 2013 to early 2014 has many missing days** for small companies.
5. **No BZ rows before July 2014,** so companies moved there look silent.
6. **Late jumps have no full outcome.** After 2026-07-28 a full 60-day window is not certain.
7. **Large steps without an adjustment.** 57 company breaks are not tiny prices; 30 follow a long gap.
8. **Price limits are doubtful after large dividends** on 334 company ex-dates.
9. **Delivery is missing for all BE and BZ rows,** so "missing" is itself information.
10. The GitHub workflow has never run, because nothing has been pushed.

## Corrections

| date | what was wrong | what is right |
|---|---|---|
| 2026-12-31 | Claude said data to October 2026 covers the test period | It does not; late jumps are incomplete. The owner spotted this |
| 2026-12-31 | The approved decision assumed demergers are never adjusted | 166 of 193 are adjusted |
| 2026-12-31 | The dataset README says the actions file uses the ticker of the ex-date | Some actions use a later name |
| 2026-12-31 | The data card said the top-500 list uses the 63 days before it | It includes the list's own first day |
| 2026-12-31 | Claude's first quality report said 15 companies are cut in two | 70 are. A reviewer spotted this |
| 2026-12-31 | Claude's first quality report said tiny-price breaks could lower the rates | They cannot remove any jump under the rules |

## How we work

- Plan and review in Claude chat, build in Claude Code. One prompt at a time.
- One phase at a time. A plan comes first, then approval, then the build.
- Every phase ends with a report, a phase record (`.md` and `.docx`) and an update to this file.
- Commits stay local until the owner says to push. The GitHub account is KrishnaBhatia22-11.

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
