# config

| file | what is inside |
|---|---|
| `definitions.yaml` | every number of the study rules. Version `1.1.0`, **locked**, tag `definitions-v1.1.0`. The older version `1.0.0` has the tag `definitions-v1` |
| `doubtful_days_v1.csv` | 134 days on which a price check found a likely error on our side. Each counts as a price break. The rules hold its checksum |
| `rule_v1.json` | **the frozen simple rule** and the rough card for trapped. Made on train only, tag `rule-v1`. Never to be changed |
| `data.yaml` | the dataset version, file names, settings for checks, the guesses and warning signs of Phase 3, and the settings and guesses of Phases 4, 5, 5B, 6 and 7 |
| `model_v1.json` | the frozen model of Phase 7, tag `model-v1`. **Never change it** |

A change to `definitions.yaml` needs a new version, a reason in `docs/decisions.md` and the owner's approval. Both
files are checked when they are loaded, and an unknown or missing name is an error.
