# config

| file | what is inside |
|---|---|
| `definitions.yaml` | every number of the study rules. Version `1.1.0-rc1`, **not locked yet**. Version `1.0.0` has the tag `definitions-v1` |
| `data.yaml` | the dataset version, file names, settings for checks, and the guesses and warning signs of Phase 3 |

A change to `definitions.yaml` needs a new version, a reason in `docs/decisions.md` and the owner's approval. Both
files are checked when they are loaded, and an unknown or missing name is an error.
