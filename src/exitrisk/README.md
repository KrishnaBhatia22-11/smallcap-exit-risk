# exitrisk

The Python package.

| part | what it does | state |
|---|---|---|
| `cli.py` | the commands: `download`, `coverage`, `profile`, `panel`, `jumps`, `outcomes`, `features`, `word` | works |
| `config.py` | loads `config/definitions.yaml` and refuses wrong or missing values | works |
| `ingest/` | gets the source files and checks them | works |
| `clean/` | builds the clean dataset | works |
| `jumps/` | rules that find jumps and their comparison stocks | works, run on real data |
| `checks/` | tries to prove the jump list wrong | works, run on real data |
| `outcomes/` | rules for what happened after a jump | works, run on real data up to 2021 |
| `evaluate/` | rules for counting rates, and how sure we can be | works, run on real data up to 2021 |
| `proofs/` | tries to prove the outcome results wrong | works, run on real data up to 2021 |
| `reporting/` | writes the reports and Word files | works |
| `features/` | what was known on the jump day | works, run on real data up to 2021 |
| `models/` | the guarded door to features and labels. **No model yet** | works |

The data moves in this order: ingest, clean, jumps, outcomes, evaluate, features. See all commands with
`uv run exitrisk --help`.
