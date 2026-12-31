# config

| file | what is inside |
|---|---|
| `definitions.yaml` | every number of the study rules. Version `1.0.0`, **locked** on 2026-12-31 |
| `data.yaml` | the dataset version, file names and settings for data checks |

The rules are locked. A change to `definitions.yaml` needs a new version, a reason in `docs/decisions.md` and the
owner's approval. Both files are
checked when they are loaded, and an unknown or missing name is an error.
