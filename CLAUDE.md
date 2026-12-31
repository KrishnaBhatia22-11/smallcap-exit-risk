# Rules for this project

Small-Cap Exit Risk, titled "Pump-and-Dump Risk Radar", is a historical study with a live demo. It is not a prediction service and
not investment advice. Explain choices in simple words.

## Permanent rules

- At the start of every session, read `docs/PROJECT_STATE.md`.
- One phase at a time. Never start the next phase without approval.
- Show a plan before large changes.
- Never use information from after the jump day in a feature. Stop labels and the
  pump-and-dump-like pattern use the future.
- Never say that a stock was manipulated.
- Never drop stocks that stopped trading without recording them.
- Never change locked definitions silently. The rules are locked as version 1.1.0, tag `definitions-v1.1.0`. A change
  needs a new version, a reason and the owner's approval.
- Never invent results. Write [X] for anything not measured.
- Never commit files from `data/`, secrets, API keys, email addresses, internship details or
  personal plans.
- Do not scrape NSE or BSE websites.
- Use only public data and code in this repo. No broker or employer tool, account, data or code.
- Use type hints, small functions and a test for every rule.
- Commands must work in Windows PowerShell.
- Run ruff, mypy and pytest before saying a task is finished.
- Log choices in `docs/decisions.md` with date, choice and reason.
- A phase is finished only when its phase records are committed.

## Phase records

Every phase ends with these, committed together:

1. `docs/phases/phase_NN.md`: goal and gate result, what was built, files and their purpose, how
   it works, decisions and rejected options, real results with sources, real check output,
   problems and fixes, limits, 5 interview questions with answers, commands, next step.
2. `docs/phases/phase_NN.docx`, made with `uv run exitrisk word docs/phases/phase_NN.md`.
3. `docs/PROJECT_STATE.md`, updated and under 300 lines.

Include failures and mistakes, not only successes.

## Report format at the end of a phase

1. What was built
2. Folder tree, two levels deep
3. Real output of ruff, mypy and pytest
4. Key numbers
5. Answers to the questions the phase asked
6. Problems found, worst first
7. Anything that did not match the instructions
8. Choices made and why
9. Questions for the owner
10. Exact commands to run it again

Then stop.

## Other rules agreed so far

- If something fails, show the exact error. Never replace it with fake data.
- Ask before adding any package.
- Commit locally. Push only when asked.
- Never add Claude or any AI tool as author or co-author in commits, tags or pull requests.
- Copy documents to the folder `Project Files` on the owner's Desktop, not to the old handoff folder.
  Find the Desktop in PowerShell with `[Environment]::GetFolderPath('Desktop')`. Never write that path
  in the repo. `1 Upload to new chat` holds the docs, phase `.md` files, data reports, the manual check
  file, `definitions.yaml`, `MASTER_CONTEXT.docx` and `LATEST_HANDOFF.md`. `3 Word copies` holds the
  phase `.docx` files and the problem statement. Never edit or replace the owner's `MASTER_CONTEXT.docx`, and delete nothing.
- Never overwrite `reports/phase2_manual_check.csv`. The owner closed this check. `reports/price_audit.md` says what
  we may claim about prices: the comparison was automatic, not by hand, and neither source is fully independent.
