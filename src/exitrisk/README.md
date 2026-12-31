# exitrisk

The Python package.

| part | what it does | state |
|---|---|---|
| `cli.py` | the commands: `download`, `coverage`, `profile`, `panel`, `word` | works |
| `config.py` | loads `config/definitions.yaml` and refuses wrong or missing values | works |
| `ingest/` | gets the source files and checks them | works |
| `clean/` | builds the clean dataset | works |
| `jumps/` | rules that find jumps | tested, never run on real data |
| `outcomes/` | rules for what happened after a jump | tested, never run on real data |
| `evaluate/` | rules for counting rates | tested, never run on real data |
| `reporting/` | writes the reports and Word files | works |
| `features/`, `models/` | empty | later phases |

The data moves in this order: ingest, clean, jumps, outcomes, evaluate. See all commands with
`uv run exitrisk --help`.
