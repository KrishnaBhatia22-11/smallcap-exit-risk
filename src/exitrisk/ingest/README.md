# ingest

Gets the source files and describes them.

| file | what it does |
|---|---|
| `download.py` | downloads a pinned version, checks every SHA-256 checksum, skips files we have |
| `coverage.py` | finds the first and last date of each file type |
| `checks.py` | small checks: duplicates, impossible prices, weekly traders |
| `answers.py` | answers the questions of Phase 0 |
| `profile.py` | writes `reports/phase0_data_profile.md` |
| `markdown.py` | turns tables into Markdown |

```powershell
uv run exitrisk download --years 2012-2026
uv run exitrisk download --years 2012 --raw
```

If a checksum does not match, the download stops with an error.
