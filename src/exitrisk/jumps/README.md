# jumps

Rules that find jumps and the stocks to compare them with. They have been tested on tiny made-up tables and **never run on real data**.

| file | what it does |
|---|---|
| `small.py` | which stocks count as small on a day |
| `market.py` | the market return to compare with |
| `detect.py` | the jump itself, and the wait before the next one |
| `comparison.py` | up to 5 similar stocks that did not jump, for each jump |
| `limits.py` | days locked at the upper or lower price limit |
| `periods.py` | the train, tune and test periods, and the first possible jump day |

No command runs these yet. Try the tests: `uv run pytest tests/test_jump_rules.py tests/test_comparison_rules.py`
