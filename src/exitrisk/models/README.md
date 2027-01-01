# models

The simple rule of Phase 6 and the two models of Phase 7.

| file | what it does |
|---|---|
| `inputs.py` | the door to features and labels. It refuses a label, a date or an unknown column as an input, files that changed after the checks, and the sealed years |
| `rule.py` | the simple rules, their rounding, and how they learn from older jumps |
| `walk_forward.py` | learns on earlier years and tests on the next one, with ranges and shuffled endings |
| `prepare.py` | logarithms, cut-off ends, missing values and common size, learned from the learning years only |
| `learners.py` | trains a logistic regression or a small LightGBM with one setting |
| `model.py` | chooses a setting inside the learning years, walks through the test years, and holds a trained model |
| `calibration.py` | are the percentages right? The four conditions of the plan |

Try the tests: `uv run pytest tests/test_feature_checks.py tests/test_rule.py tests/test_model.py`
