# tests

All tests use tiny made-up tables. They need no internet and no downloaded data.

| file | what it tests |
|---|---|
| `test_config.py` | the rule numbers, and that none is typed into the code |
| `test_clean_rules.py` | identity, calendar, price breaks, action dates |
| `test_jump_rules.py` | small stocks, market return, limits, jumps, periods |
| `test_outcome_rules.py` | entry, crash, trapped, exit gap, exclusions, rates |
| `test_comparison_rules.py` | who may be compared with a jump, and the averages |
| `test_pattern_rules.py` | heavy activity and the pump-and-dump-like pattern |
| `test_panel.py` | the whole clean dataset, built from a fake download |
| `test_download.py`, `test_profile.py`, `test_word.py` | the Phase 0 tools and the Word files |

```powershell
uv run pytest
uv run pytest tests/test_panel.py
```
