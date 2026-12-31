# evaluate

Rules for counting. They have **never been run on real data**.

| file | what it does |
|---|---|
| `rates.py` | rates with their counts, in the main version, with excluded jumps put back, and apart for cheap and early jumps |
| `comparison.py` | jumps against their matches; every jump counts once |
| `pattern.py` | how often a busy jump ended badly. An outcome, never a feature |
| `runs.py` | the 7 sensitivity runs, each changing one number |

Try the tests:
`uv run pytest tests/test_outcome_rules.py tests/test_comparison_rules.py tests/test_pattern_rules.py`
