# reporting

| file | what it does |
|---|---|
| `quality.py` | the `panel` command: builds the data, checks it, and writes the quality report |
| `jumps.py` | the `jumps` command: finds the jumps, runs every check, and writes the jump report, charts and check file |
| `outcomes.py` | the `outcomes` command: runs the outcome rules and every proof, and writes the report |
| `features.py` | the `features` command: builds the features, runs every leak check, and writes the report |
| `review_checks.py` | the `review-checks` command: answers to two outside reviews |
| `rule.py`, `rule_study.py` | the `rule` command: judges the simple rules, guards the one look at tune, scores one new jump |
| `model.py`, `model_study.py` | the `model` command: judges the models, freezes one, guards the one look at tune |
| `model_questions.py`, `model_second.py` | questions A to F and the shuffles; the comparison with the second implementation |
| `model_words.py`, `model_charts.py` | scores one new jump with reasons in words; the four charts |
| `outcome_results.py` | works out every planned result of Phase 4 |
| `outcome_charts.py` | the five charts |
| `added_later.py` | questions that came up after the first run. They never support a main claim |
| `word.py` | turns a phase record from Markdown into Word |

```powershell
uv run exitrisk panel
uv run exitrisk jumps
uv run exitrisk outcomes
uv run exitrisk features
uv run exitrisk review-checks
uv run exitrisk rule
uv run exitrisk model
uv run exitrisk word docs/phases/phase_02.md
```

`panel` never overwrites `reports/phase2_manual_check.csv`, and `jumps` never overwrites
`reports/phase3_manual_check.csv`, because they may hold the owner's notes. `outcomes` does the same for
`reports/phase4_manual_check.csv`. `jumps`, `outcomes`, `features`, `review-checks`, `rule` and `model` refuse to run if the code or the config is not committed.
