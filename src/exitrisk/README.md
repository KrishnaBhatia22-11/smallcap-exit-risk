# exitrisk

The Python package.

| part | what it does | state |
|---|---|---|
| `cli.py` | the commands: `download`, `coverage`, `profile`, `panel`, `jumps`, `word` | works |
| `config.py` | loads `config/definitions.yaml` and refuses wrong or missing values | works |
| `ingest/` | gets the source files and checks them | works |
| `clean/` | builds the clean dataset | works |
| `jumps/` | rules that find jumps and their comparison stocks | works, run on real data |
| `checks/` | tries to prove the jump list wrong | works, run on real data |
| `outcomes/` | rules for what happened after a jump | tested, never run on real data |
| `evaluate/` | rules for counting rates | tested, never run on real data |
| `reporting/` | writes the reports and Word files | works |
| `features/` | heavy activity, known on the jump day | works, run on real data |
| `models/` | empty | later phase |

The data moves in this order: ingest, clean, jumps, outcomes, evaluate. See all commands with
`uv run exitrisk --help`.
