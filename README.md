# Pump-and-Dump Risk Radar: A Machine Learning System for Estimating Crash and Exit Risk After Sharp Price Rises in Small Indian Stocks

**This measures the risk for a buyer after a sharp price rise. It is not a scam detector, and it does not show that
anybody manipulated a stock.**

The repo keeps its short name, `smallcap-exit-risk`.

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell?

This is a historical study. The machine learning part and the web application are **planned and not built
yet**.

## The main result, 2012 to 2021

**Crashes were more common after jumps than in similar stocks.** A jump is a rise of 50% or more in 30 trading days,
and 50 points more than the typical small stock. A crash is a close 40% or more below the entry price within
60 trading days after the day on which somebody could first buy.

| | cases | crashed | share |
|---|---|---|---|
| after a jump | 3,426 | 335 | **9.8%** |
| similar stocks that did not jump, same days | 16,813 comparisons | averaged per jump | **4.4%** |

The difference is **+5.4 points, with a 95% range of +3.9 to +7.1**.

- **Most jumps did not crash.** About 90 of 100 did not. After 60 days 39.8% stood more than 5% higher
- **Part of the gap goes with how wild these stocks are.** Against stocks that swung as much during the rise, the gap is
  smaller: **+3.8 points (+2.3 to +5.3)**. We added this check after seeing the results, so it is weaker evidence
- **Heavy activity was not a clear warning sign.** With much more trading or many locked days on the way up, 10.2%
  crashed, and 9.6% without. The range of that difference, -2.6 to +3.8 points, holds zero
- "Similar" means nearly the same price and turnover. It does not mean alike in every way

**What we do not claim**

- That a jump *causes* a crash. This is a comparison, not proof of a cause
- That anybody manipulated a stock. We describe prices only
- That we can predict what a stock will do. This describes 2012 to 2021, and later years are still sealed
- That 3,426 jumps are 3,426 separate pieces of evidence. They come in waves, in 37 quarters

The full report, with trapped holders, other versions and limits, is `reports/phase4_outcomes.md`. In simple words:
`docs/phase4_explained.md`.

**What "small" means here.** Small means *less traded*: a company share outside the monthly list of the
500 most traded securities. We have no company size, so a big company that trades little can count as
small. The full rule is in `docs/definitions.md`.

**What "pump-and-dump" means here.** We look for price patterns that are *pump-and-dump-like*: a sharp,
busy rise that ends in a crash or in days on which holders could not sell. That is a description of
prices. It never says that anybody manipulated a stock.

## Status

`docs/problem_statement.md` describes the finished project. This is what exists today.

| part | state |
|---|---|
| Download at a fixed version, with checksums | done |
| Clean dataset, 2012 to 2026 | done. It matches its source. A script also compared it with NSE's files and Yahoo Finance, see `reports/price_audit.md` |
| Rules for jumps, crashes, trapped holders and similar stocks | done, locked as version `1.1.0` |
| List of jumps, 2012 to 2021 | done: 3,497 jumps from 1,241 stocks, see `reports/phase3_jumps.md` |
| What happened after the jumps, 2012 to 2021 | done, see `reports/phase4_outcomes.md` |
| 20 facts about each jump that were known on its day | done and checked for leaks, see `reports/phase5_features.md`. Not yet tested as warning signs |
| A simple rule that a person can use | next |
| Machine learning models that must beat the simple rule | planned |
| Final test on 2022 and later | planned. These years are **sealed**: only the number of jumps and stocks per year is known |
| Stocks named in SEBI orders, and a web application | planned |

Phases 2 to 5 each have a **second implementation** that must give the same numbers. The same AI wrote both, so they can
share a misunderstanding. It catches slips, and it is not an independent check.

## How it works

```mermaid
flowchart LR
    A[Public NSE data, 2012 to 2026] --> B[Clean dataset]
    B --> C[Jumps and similar stocks]
    C --> D[Outcomes: crash, trapped]
    C --> E[20 facts known on the jump day]
    D --> F[Simple rule, next]
    E --> F
    F --> G[Models, planned]
    G --> H[Final test on 2022 and later, sealed]
    H --> I[Web application, planned]
```

## How I used AI

I worked with Claude as a planning partner and Claude Code to write most of the code. I chose the question, approved the
rules before any outcome was seen, and decided what to publish. Every phase has tests, a second implementation and a
written record of mistakes.

Phases 0 and 1 are the exception for the second implementation: they have rules and tests, but no study results to work out twice. The
mistakes are in `docs/run_log.md` and in the record of each phase, in `docs/phases/`.

## How the rules changed

**The rules were changed twice after a first count, and are now locked.** The first market line ran too low, so it
found 5,025 jumps, and many of them had hardly beaten a typical small stock. The second version found 3,634, but 418
of these had risen less than 50% themselves, while the market fell. Both changes were made before looking at any
ending, and both older runs are kept in `reports/`. The story is in `docs/phase3_explained.md`.

The project state is in `docs/PROJECT_STATE.md`, and the plan for all phases in `docs/ROADMAP.md`.

## Run it (Windows PowerShell)

You need [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run exitrisk download --years 2012-2026
uv run exitrisk download --years 2012,2024 --raw
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk outcomes
uv run exitrisk features
```

This downloads about 290 MB and builds the clean dataset in `data/processed`. The build takes about
10 seconds and up to 2.5 GB of memory on the owner's computer. `download` skips files you already
have and checks every checksum. `--raw` also gets the raw price files, which are only needed to
compare them with the adjusted ones.

`jumps` finds the jumps, runs every check and writes the report. It takes about 20 minutes. `outcomes` works out what
happened after them, up to the end of 2021, and takes about 10 minutes. `features` describes each
jump by what was known on its day, and tries to find a leak. It takes 1 to 1.5 hours. All three refuse to run if the code is
not committed.

The Phase 0 profile of one year: `uv run exitrisk coverage`, then
`uv run exitrisk profile --years 2024`.

Run the checks:

```powershell
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

## Where things are

| folder | what is inside |
|---|---|
| `config/` | the rule numbers and the data settings |
| `src/exitrisk/` | the code |
| `tests/` | tests on tiny made-up tables |
| `docs/` | rules, decisions, data card, phase records |
| `reports/` | reports made by the commands |
| `data/` | downloaded and built files; never in Git |

Each folder has its own README. The columns of the clean dataset are in `docs/panel_schema.md`.

## Data

The data comes from [tejhq/indian-markets](https://huggingface.co/datasets/tejhq/indian-markets) at
a fixed version. It is not stored in this repo. Its authors cannot grant rights on behalf of the
exchanges. Read `docs/data_card.md` before using it.

## Disclaimer

This is a study of the past for learning. It is not a prediction service and not investment advice.
