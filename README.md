# Small-Cap Exit Risk

After a small Indian stock shoots up, how often does it crash within 60 trading days, and could
holders even sell?

This is a historical study with a planned live demo.

## Status

Phase 0 is done: the project is set up and the data has been checked. There are no study results
yet. See `docs/PROJECT_STATE.md`.

## Run it (Windows PowerShell)

You need [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run exitrisk download --years 2024 --raw
uv run exitrisk coverage
uv run exitrisk profile --years 2024
```

`download` skips files you already have. `--years` also accepts `2012-2026` or `2020,2024`. Leave
out `--raw` to skip the raw price files, which hold the same values as the adjusted ones in 2024.

Run the checks:

```powershell
uv run ruff check
uv run mypy
uv run pytest
```

## Data

The data comes from [tejhq/indian-markets](https://huggingface.co/datasets/tejhq/indian-markets) at
a fixed version. It is not stored in this repo. Its authors cannot grant rights on behalf of the
exchanges. Read `docs/data_card.md` before using it.

## Disclaimer

This is a study of the past for learning. It is not a prediction service and not investment advice.
