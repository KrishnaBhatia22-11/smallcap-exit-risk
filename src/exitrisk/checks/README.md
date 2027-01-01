# checks

Checks that try to prove the jump list and the features wrong. They use train and tune only, and nothing after a jump day.

| file | what it does |
|---|---|
| `second_method.py` | finds the jumps again from the text of the rules. It imports nothing from the project |
| `agreement.py` | compares our list with the second one |
| `future.py` | cuts the data after a day, works everything out again and looks for changed answers |
| `limits.py` | tests the worked-out price limits against fake ones |
| `false_jumps.py` | marks doubtful jumps, such as one-day rises and cheap shares |
| `evidence.py` | counts by year, month, stock and price group; quality of the comparison stocks |
| `old_rules.py` | works out versions 1.0.0 and 1.1.0-rc1 again, only to compare them with the current rules |
| `affected.py` | counts the jumps with a doubtful day or a demerger in their 30 days |
| `after_first_run.py` | questions that came up after the first run, kept apart from the planned checks |
| `charts.py` | ten train charts for the owner. Each ends on the jump day |
| `feature_future.py` | cuts off the future, fills it with nonsense, makes up a later split, and looks for changed features |
| `second_features.py` | works out every feature again from the plan. It imports nothing from the project |
| `feature_facts.py` | ranges, missing and extreme values, near-copies, and train against tune |
| `provenance.py` | which commit made an output, and which one made the first run |

They run with `uv run exitrisk jumps` and `uv run exitrisk features`.
Tests: `uv run pytest tests/test_jump_checks.py tests/test_old_rules.py tests/test_feature_checks.py`
