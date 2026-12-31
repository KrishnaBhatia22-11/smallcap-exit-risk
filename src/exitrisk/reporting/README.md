# reporting

| file | what it does |
|---|---|
| `quality.py` | the `panel` command: builds the data, checks it, and writes the quality report |
| `jumps.py` | the `jumps` command: finds the jumps, runs every check, and writes the jump report, charts and check file |
| `word.py` | turns a phase record from Markdown into Word |

```powershell
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk word docs/phases/phase_02.md
```

`panel` never overwrites `reports/phase2_manual_check.csv`, and `jumps` never overwrites
`reports/phase3_manual_check.csv`, because they may hold the owner's notes. `jumps` refuses to run if the code or
the config is not committed.
