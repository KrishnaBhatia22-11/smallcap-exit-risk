# features

What was known about a stock up to and including the jump day. Nothing from after that day may be used,
and a test fails if this code imports an outcome.

| file | what it does |
|---|---|
| `activity.py` | how much trading rose, how often the stock was upper-locked, and whether that is heavy |

It has never been run on real data. More features come in a later phase.
Try the tests: `uv run pytest tests/test_pattern_rules.py`
