# config

| file | what is inside |
|---|---|
| `definitions.yaml` | every number of the study rules. Version `1.0.0-rc3`, not locked until the owner approves it |
| `data.yaml` | the dataset version, file names and settings for data checks |

Changing `definitions.yaml` changes the study: log it in `docs/decisions.md` first. Both files are
checked when they are loaded, and an unknown or missing name is an error.
