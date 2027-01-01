# features

What was known about a stock up to and including the jump day. Nothing from after that day may be used,
and a test fails if this code imports an outcome.

| file | what it does |
|---|---|
| `catalog.py` | the 20 features of the plan, and the sets for the crash and the trapped model |
| `build.py` | works out the features: for the whole list, or for one new jump with `features_for_jump` |
| `activity.py` | how much trading rose, how often the stock was upper-locked, and whether that is heavy |

The plan, with every formula, is `docs/feature_plan_phase5.md`. Run it with `uv run exitrisk features`.
Try the tests: `uv run pytest tests/test_features.py tests/test_pattern_rules.py`
