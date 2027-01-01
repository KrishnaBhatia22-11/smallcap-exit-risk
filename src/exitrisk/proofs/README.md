# proofs

Checks that try to prove the outcome results of Phase 4 wrong. They look at days after a jump, so they are kept apart from
`checks`, which must never do that. Train and tune only.

| file | what it does |
|---|---|
| `second_outcomes.py` | works out every window again from the text of the rules. It imports nothing from the project |
| `outcome_agreement.py` | compares each of our answers with the second one |
| `fake_jumps.py` | treats ordinary stocks as jumps. The comparison should then find no difference |
| `range_check.py` | tries our 95% ranges on made-up data whose truth is known |
| `cases.py` | draws 20 jumps with everything that followed, for a check by eye |

They run with `uv run exitrisk outcomes`.
Tests: `uv run pytest tests/test_outcome_results.py tests/test_ranges.py tests/test_outcome_command.py`
