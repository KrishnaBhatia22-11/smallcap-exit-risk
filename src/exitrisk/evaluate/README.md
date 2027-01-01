# evaluate

Rules for counting. Run on real data since Phase 4.

| file | what it does |
|---|---|
| `rates.py` | rates with their counts, in the main version, with excluded jumps put back, and apart for cheap and early jumps |
| `comparison.py` | jumps against their matches; every jump counts once |
| `pattern.py` | how often a busy jump ended badly. An outcome, never a feature |
| `paired.py` | each jump next to the average of its own matches |
| `resample.py` | 95% ranges, found by drawing whole quarters, or quarters and stocks, again and again |
| `ranking.py` | how many crashes are in the riskiest 20%, AUC and average precision |
| `drawn.py` | the same scores for thousands of draws at once, and ranges for the difference of two models |
| `stuck.py` | the worst loss during one run of blocked days |
| `fall_score.py` | a fall, divided by what is usual for the stock |
| `swings.py` | how jumpy a stock was before its rise |
| `waited.py` | jumps that had to wait out the 61 days |
| `labels.py` | the three answers for training, taken from the saved outcomes. They know the future |
| `runs.py` | the 7 sensitivity runs, each changing one number |

Try the tests:
`uv run pytest tests/test_outcome_rules.py tests/test_comparison_rules.py tests/test_pattern_rules.py tests/test_paired.py tests/test_ranges.py`
