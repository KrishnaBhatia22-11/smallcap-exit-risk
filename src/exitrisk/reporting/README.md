# reporting

| file | what it does |
|---|---|
| `quality.py` | the `panel` command: builds the data, checks it, and writes the quality report |
| `word.py` | turns a phase record from Markdown into Word |

```powershell
uv run exitrisk panel
uv run exitrisk word docs/phases/phase_02.md
```

`panel` never overwrites `reports/phase2_manual_check.csv`, because it may hold the owner's notes.
