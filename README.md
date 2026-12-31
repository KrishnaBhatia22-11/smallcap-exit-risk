# Small-Cap Exit Risk

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell?

This is a historical study with a planned live demo.

## Status

| phase | state |
|---|---|
| 0. Set up and check the data | done |
| 1. Define and test the rules | done; waiting for the owner's review before they are locked |
| 2. Clean dataset, 2012 to 2026 | done, except the manual price check |
| 3 and later | not started |

There are **no study results yet**. No jump, crash or trapped case has been counted. See
`docs/PROJECT_STATE.md`.

## Run it (Windows PowerShell)

You need [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run exitrisk download --years 2012-2026
uv run exitrisk download --years 2012,2024 --raw
uv run exitrisk panel
```

This downloads about 290 MB and builds the clean dataset in `data/processed`. The build takes about
10 seconds and up to 2.5 GB of memory on the owner's computer. `download` skips files you already
have and checks every checksum. `--raw` also gets the raw price files, which are only needed to
compare them with the adjusted ones.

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
