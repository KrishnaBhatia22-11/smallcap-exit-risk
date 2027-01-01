# tests

All tests use tiny made-up tables. They need no internet and no downloaded data.

| file | what it tests |
|---|---|
| `test_config.py` | the rule numbers, and that none is typed into the code |
| `test_clean_rules.py` | identity, calendar, price breaks, action dates |
| `test_jump_rules.py` | small stocks, market return, limits, jumps, periods |
| `test_jump_build.py` | the jump files, the problems in the 30 days, and the guard on test-period prices |
| `test_jump_checks.py` | the checks that try to prove the list wrong |
| `test_old_rules.py` | the comparison of the old and the new rules |
| `test_after_first_run.py` | the questions added after the first run |
| `test_jump_command.py` | the whole `jumps` command and its report, with every warning sign |
| `test_features.py` | every feature on tables worked out by hand, and the function for one new jump |
| `test_feature_checks.py` | the guard, the labels, the leak checks, the second implementation and the alarm |
| `test_feature_raw.py` | rebuilds everything from a cut download, and finds a planted look-ahead |
| `test_review_checks.py`, `test_review_command.py` | the answers to the two reviews: loss while stuck, fall score, ranges, charts, and the command |
| `test_rule.py`, `test_rule_command.py` | the simple rules, their scores, walking forward, the freeze and the one look at tune |
| `test_model.py`, `test_model_command.py` | the models: preparation, settings, walking forward, ranges, percentages, reasons, the freeze and the one look at tune |
| `test_feature_command.py` | the `features` command, its gate and its report |
| `test_outcome_rules.py` | entry, crash, trapped, exit gap, exclusions, rates |
| `test_comparison_rules.py` | who may be compared with a jump, and the averages |
| `test_pattern_rules.py` | heavy activity and the pump-and-dump-like pattern |
| `test_panel.py` | the whole clean dataset, built from a fake download |
| `test_download.py`, `test_profile.py`, `test_word.py` | the Phase 0 tools and the Word files |

```powershell
uv run pytest
uv run pytest tests/test_panel.py
```
