# Run log

Times are local (India). Newest at the bottom. This log covers the run where the owner was away and
approved Phase 1 and Phase 2 in advance.

## Phase 0 data problems 1 and 2, repeated for the owner

1. **Some price breaks are not adjusted.** KAUSHALYA goes from 9.85 to 965.50 with no recorded action
   and no factor change. In 2024, seven company rows open 1.5 times above or below the last close
   even after adjustment. Two have a rights issue on that day (BALKRISHNA, NAGREEKEXP). Five have no
   matching action (KAUSHALYA, KEEPLEARN, SHEKHAWATI, TIL, UEL). They could look like false jumps or
   false crashes.
2. **Late jumps have no full outcome.** Prices end on 2026-10-30. A full 60-day window is only
   certain for a jump up to 2026-07-28, and impossible after 2026-08-03.

## Log

| time | what was done | what failed or was found |
|---|---|---|
| 2026-12-31 15:57 | Read all project files. Checked the handoff folder. Git is clean at d412627 | START_HERE.md and HANDOFF.md are not in the handoff folder, so they cannot be corrected |
| 2026-12-31 16:04 | Phase 1: wrote config, loader and 131 rule test cases first (all failed: no code), then the rule functions. 165 tests pass | Real bug found by rereading: days with an unknown market return were removed before counting, so the 61-day wait was wrong. A failing test was added first, then the fix. One test helper forgot to adjust its prices; the helper was fixed, not the rule |
| 2026-12-31 16:14 | Phase 1 self-review: fresh subagent as hostile reviewer, plus my own check that changed every config number by a little | My check: 7 numbers could change without a test noticing. Reviewer: 2 high, 5 medium and 6 low findings, listed in phase_01.md |
| 2026-12-31 16:23 | Phase 1 gate passed: 199 tests, ruff, format and mypy clean. All review findings fixed or recorded | The first weekly rule (2 weeks) was wrong and was changed to 3; see open decision 1 |
