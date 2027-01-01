# models

The simple rule of Phase 6. No machine learning model yet.

| file | what it does |
|---|---|
| `inputs.py` | the door to features and labels. It refuses a label, a date or an unknown column as an input, files that changed after the checks, and the sealed years |
| `rule.py` | the simple rules, their rounding, and how they learn from older jumps |
| `walk_forward.py` | learns on earlier years and tests on the next one, with ranges and shuffled endings |

Try the tests: `uv run pytest tests/test_feature_checks.py tests/test_rule.py`
