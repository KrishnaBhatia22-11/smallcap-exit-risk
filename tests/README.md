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
| `test_outcome_rules.py` | entry, crash, trapped, exit gap, exclusions, rates |
| `test_comparison_rules.py` | who may be compared with a jump, and the averages |
| `test_pattern_rules.py` | heavy activity and the pump-and-dump-like pattern |
| `test_panel.py` | the whole clean dataset, built from a fake download |
| `test_download.py`, `test_profile.py`, `test_word.py` | the Phase 0 tools and the Word files |

```powershell
uv run pytest
uv run pytest tests/test_panel.py
```
