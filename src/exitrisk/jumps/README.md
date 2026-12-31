# jumps

Rules that find jumps and the stocks to compare them with. They run on real data since Phase 3. Nothing here may
use a day after the jump day.

| file | what it does |
|---|---|
| `small.py` | which stocks count as small on a day |
| `market.py` | the market's 30-day return: the middle 30-day return of the small stocks |
| `detect.py` | the own and the excess return, the jump itself, and the wait before the next one |
| `marks.py` | the two marks of rule 26: seen late, and heavy only through locked days at a very low price |
| `comparison.py` | up to 5 similar stocks that did not jump, for each jump |
| `limits.py` | days locked at the upper or lower price limit |
| `periods.py` | the train, tune and test periods, the first possible jump day, and the group for trapped results: `main`, `cheap` or `earlier` |
| `problems.py` | events inside the 30 days before a jump, such as a price break or a rights issue |
| `build.py` | puts all of it together and writes the jump files. It refuses test-period prices |
| `seal.py` | writes and guards the sealed file of the test period |

`uv run exitrisk jumps` runs all of this together with the checks. The columns of the files are in
`docs/panel_schema.md`. Tests: `uv run pytest tests/test_jump_rules.py tests/test_jump_build.py tests/test_marks.py tests/test_comparison_rules.py`
