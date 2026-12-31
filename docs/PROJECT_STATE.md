# Project state

Last updated: 2026-12-31. Read this first in every session, then `CLAUDE.md`.

## The question

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell? It is a historical study with a live demo. It is not a prediction service and not
investment advice.

## Where we are

| item | value |
|---|---|
| current phase | Phase 2, build the clean dataset (approved in advance by the owner) |
| last gate | Phase 1: passed. Tag `definitions-v1-rc1`. The rules are not locked until the owner reviews them |
| next phase | Phase 3. **Not approved** |

## Exact next step

1. The owner reviews the Phase 0 report and answers the open questions below.
2. Start Phase 1 from `docs/phases/phase_01_brief.md`. Where it differs,
   `docs/phase1_approved_decisions.md` wins.
3. Show a plan and wait for approval before writing anything.

## Locked decisions

No definitions are locked yet. The approved Phase 1 decisions are in
`docs/phase1_approved_decisions.md`. The demerger part is marked "to be confirmed in Phase 1".

## Dataset version

`tejhq/indian-markets` at commit `627518cf9afbce750ebb25e9c4ef8e222f369585`. NSE 2024 is downloaded,
plus the universe, symbol history and demerger files for all years. Checksums are in
`reports/data_manifest.json`. Prices run from 2010-01-04 to 2026-10-30.

## Folder map

| path | what is there |
|---|---|
| `config/data.yaml` | dataset version, file names, settings for data checks |
| `data/` | downloaded files; never in Git |
| `docs/data_card.md` | what the data is, its problems and limits |
| `docs/decisions.md` | every choice with its reason |
| `docs/phases/` | one record per phase, plus the Phase 1 brief |
| `reports/` | generated reports; do not edit by hand |
| `src/exitrisk/ingest/` | download, coverage, checks, 6a-6g answers, profile |
| `src/exitrisk/reporting/` | Markdown to Word |
| `src/exitrisk/clean`, `jumps`, `outcomes`, `features`, `models`, `evaluate` | empty, for later |
| `tests/` | tests on tiny made-up tables, no internet |
| `api`, `web`, `agent`, `mcp_server` | a one-line README each |

## Key results

These describe the data only. There are no study results: jump rate [X], crash rate [X], trapped
rate [X].

| fact, NSE 2024 | value |
|---|---|
| price rows | 547,291 |
| symbols | 2,437 (2,129 company shares, 251 funds or ETFs, 54 rights entitlements, 3 DVR) |
| trading days | 249, of which 3 are weekend sessions |
| rows by series | EQ 467,396, BE 74,144, BZ 5,751, SM 0, ST 0 |
| duplicate rows, impossible prices, zero-volume rows | 0, 0, 0 |
| differences between raw and adjusted files | 0 |

## Open problems, worst first

1. **Unadjusted price breaks** would look like huge jumps or crashes (KAUSHALYA 9.85 to 965.50).
   Phase 1 or 2 needs a rule for them.
2. **Late jumps have no full outcome.** After 2026-07-28 a full 60-day window is not certain; after
   2026-08-03 it is impossible.
3. **Funds and rights entitlements** are mixed with company shares and must be removed by a rule.
4. **`prev_close` shows the old price** on split and bonus ex-dates, so price limits fail there.
5. **Weekly traders.** 60 symbols traded about once a week for 8 or more weeks, which affects the
   "trapped" and "45 of 60 days" rules.
6. **Missing rows** can mean "no trade" or "bad row removed". We cannot tell which.
7. **Following a stock through time** needs both symbol and ISIN.
8. **Mergers** are not marked in the 2024 actions.
9. INFIBEAM and VERTOZ have an adjustment factor near 10 in 2024, from a later event. Not checked: [X].
10. The GitHub workflow has never run, because nothing has been pushed.

## Open questions for the owner

1. Should Phase 1 exclude all demergers, or only the ones the publisher skipped?
2. Should only company shares (ISIN starting INE, with 01 in places 8 and 9) count as small stocks?
3. How should unadjusted price breaks be treated: exclude and count, or fix by hand with a log?
4. Should weekly traders be excluded, or reported separately?
5. Can Phase 2 skip the raw price files for other years?
6. Which GitHub account should own the commits? Two are logged in; the active one was used.

## Corrections

| date | what was wrong | what is right |
|---|---|---|
| 2026-12-31 | Claude said data to October 2026 covers the test period | It does not; late jumps are incomplete. The owner spotted this |
| 2026-12-31 | The approved decision assumed demergers are never adjusted | 166 of 193 are adjusted. To be confirmed in Phase 1 |
| 2026-12-31 | The dataset README says the actions file uses the ticker of the ex-date | 65 actions in 2024 use a different name |

## How we work

- Plan in Claude chat, build in Claude Code.
- One phase at a time. A plan comes first, then approval, then the build.
- Every phase ends with a report, a phase record (`.md` and `.docx`) and an update to this file.
- Commits stay local until the owner says to push.
