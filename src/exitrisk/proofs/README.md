# proofs

Checks that try to prove the outcome results of Phase 4 wrong. They look at days after a jump, so they are kept apart from
`checks`, which must never do that. Train and tune only.

| file | what it does |
|---|---|
| `second_outcomes.py` | works out every window again from the text of the rules. It imports nothing from the project |
| `outcome_agreement.py` | compares each of our answers with the second one |
| `fake_jumps.py` | treats ordinary stocks as jumps. The comparison should then find no difference |
| `range_check.py` | tries our 95% ranges on made-up data whose truth is known |
| `feature_alarm.py` | Phase 5: does one feature alone separate crashes too well? Train only. It never chooses a feature |
| `feature_raw.py` | Phase 5: cuts the raw download, builds the whole dataset again and compares the features |
| `second_review.py` | Phase 5B: works the answers to the reviews out again, without project code apart from `second_outcomes.py` |
| `second_rule.py` | Phase 6: works the rules out again from the plan. It imports nothing from the project |
| `second_model.py` | Phase 7: trains the logistic regression with own code and works out all scores and ranges. It imports nothing from the project, scikit-learn or LightGBM |
| `cases.py` | draws 20 jumps with everything that followed, for a check by eye |

They run with `uv run exitrisk outcomes`, the two of Phase 5 with `uv run exitrisk features`.
Tests: `uv run pytest tests/test_outcome_results.py tests/test_ranges.py tests/test_outcome_command.py tests/test_feature_raw.py`
