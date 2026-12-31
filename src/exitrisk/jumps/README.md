# jumps

Rules that find jumps. They have been tested on tiny made-up tables and **never run on real data**.

| file | what it does |
|---|---|
| `small.py` | which stocks count as small on a day |
| `market.py` | the market return to compare with |
| `detect.py` | the jump itself, and the wait before the next one |
| `limits.py` | days locked at the upper or lower price limit |
| `periods.py` | the train, tune and test periods, and the first possible jump day |

No command runs these yet. Try the tests: `uv run pytest tests/test_jump_rules.py`
