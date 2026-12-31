# clean

Turns the source files into one clean table. The columns are explained in `docs/panel_schema.md`.

| file | what it does |
|---|---|
| `identity.py` | gives each stock one `stock_id` through renames and new ISINs, and lists doubtful links |
| `security.py` | tells companies, funds, rights entitlements and DVRs apart |
| `calendar.py` | leaves out sessions without a company, numbers the trading days and adds marked no-trade rows |
| `sessions.py` | marks weekend and short sessions; removes nothing |
| `corporate.py` | matches actions to stocks and checks if the prices were adjusted |
| `actions.py` | finds the day an action reaches the price, and days with an unknown price limit |
| `breaks.py` | flags price steps that no adjustment explains |
| `doubtful.py` | reads the list of doubtful days, refuses a changed list, and finds the stock of each day |
| `build_mark.py` | a checksum of the rules in the event files, so that old events are never used with new rules |
| `stops.py` | labels how each history ends. It uses the future, so it is never a feature |
| `build.py` | runs all of this one year at a time and writes the files |
| `verify.py` | compares the result with the source and picks rows for the manual check |
| `memory.py` | measures the most memory used |

```powershell
uv run exitrisk panel
```

Study numbers come from `config/definitions.yaml` and check settings from `config/data.yaml`. A test
fails if a number is typed into this code.
