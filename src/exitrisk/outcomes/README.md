# outcomes

Rules for what happened after a jump. They have been tested on tiny made-up tables and **never run on
real data**.

| file | what it does |
|---|---|
| `path.py` | one stock's days after a jump |
| `entry.py` | the first day someone could buy |
| `crash.py` | did it crash within 60 trading days |
| `trapped.py` | could a holder not sell |
| `exit_gap.py` | how far the price fell before a sale was possible |
| `stopped.py` | did the stock stop trading |
| `weekly.py` | did it trade only about once a week |
| `exclusions.py` | which events keep a jump out of the main rates |
| `jump.py` | puts all of these together for one jump, and says if it belongs to the main trapped results |

Try the tests: `uv run pytest tests/test_outcome_rules.py`
