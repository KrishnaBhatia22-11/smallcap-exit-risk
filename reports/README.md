# reports

Made by commands, unless the table says otherwise. Do not edit them by hand, except the manual checks.

| file | made by |
|---|---|
| `data_manifest.json` | `download`: every file with its checksum |
| `data_coverage.json` | `coverage`: first and last date of each file type |
| `phase0_data_profile.md` | `profile`: a close look at 2024 |
| `phase2_data_quality.md` | `panel`: size, checks and problems of the clean dataset |
| `phase2_manual_check.csv` | `panel`: 20 random rows. **The owner fills in the `my_` columns by hand** |
| `phase2_price_check_web.md` | written by hand: 10 of the 20 rows, compared with public price pages |
| `price_audit.md` | written by hand: the automatic comparison of all prices with two other sources |
| `phase3_jumps.md` | `jumps`: can we trust the list of jumps? |
| `phase3_charts/` | `jumps`: ten train charts, each ending on the jump day |
| `phase3_manual_check.csv` | `jumps`: the same ten jumps. **The owner fills in the `my_` columns by hand** |
| `phase3_first_runs.json` | `jumps`: commit and time of the first run of each rules version |
| `phase4_outcomes.md` | `outcomes`: what happened after the jumps of 2012 to 2021 |
| `phase4_results.json`, `phase4_added_later.json` | `outcomes`: every number behind it, and the numbers of later questions |
| `phase4_charts/`, `phase4_cases/` | `outcomes`: five charts, and 20 single jumps drawn by lot |
| `phase4_manual_check.csv` | `outcomes`: the same 20 jumps. **The owner fills in the `my_` columns by hand** |
| `phase4_first_run.json`, `phase4_first_run/` | commit and time of the first run, and its report, unchanged |
| `phase5_features.md`, `phase5_features.json` | `features`: what was known on the jump day, the leak checks, and every number behind it |
| `phase5_first_run.json`, `phase5_first_run/` | commit and time of the first run, and its report, unchanged |
| `phase5b_checks.md`, `phase5b_checks.json` | `review-checks`: answers to two outside reviews |
| `phase5b_first_run.json`, `phase5b_first_results.json` | commit and time of the first run, and its numbers, unchanged |
| `phase6_rule.md`, `phase6_rule.json` | `rule`: the simple rules, the choice, and the one look at tune |
| `phase6_first_run.json` | commit and time of the first run |
| `phase6_tune_look.json` | the record of the one look at tune. **Never delete or change it** |
| `phase7_models.md`, `phase7_models.json`, `phase7_charts/` | `model`: machine learning against the share price, and the one look at tune |
| `phase7_first_run.json` | commit and time of the first run |
| `phase7_tune_look.json` | the record of that look. **Never delete or change it** |
| `phase3_rules_1.0.0/`, `phase3_rules_1.1.0-rc1/` | the runs with the older rules, kept as they were |
