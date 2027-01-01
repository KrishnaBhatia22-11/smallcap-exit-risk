# outcomes

Rules for what happened after a jump. Tested on tiny made-up tables, and run on the real jumps
of 2012 to 2021 since Phase 4. Jumps from 2022 on stay sealed.

**Everything worked out here knows the future.** The saved columns start with `future_`. None may ever become a
feature.

| file | what it does |
|---|---|
| `build.py` | makes the copy of the data that ends on 2021-12-31, and works out all outcomes from it |
| `history.py` | one history per stock, as if the data ended on that day |
| `windows.py` | the outcome of many jumps or matches, one row for each |
| `later.py` | the return after 60 days and the highest close |
| `path.py` | one stock's days after a jump |
| `entry.py` | the first day someone could buy |
| `crash.py` | did it crash within 60 trading days |
| `trapped.py` | could a holder not sell |
| `exit_gap.py` | how far the price fell before a sale was possible |
| `stopped.py` | did the stock stop trading |
| `weekly.py` | did it trade only about once a week |
| `exclusions.py` | which events keep a jump out of the main rates |
| `jump.py` | puts all of these together for one jump, and says if it belongs to the main trapped results |

Try the tests: `uv run pytest tests/test_outcome_rules.py tests/test_outcome_history.py`
