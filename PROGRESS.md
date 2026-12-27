# Progress and plan

Updated 26 December 2026. Update at the end of every turn.

**Final deadline: Tuesday 29 December 2026, 23:55 (India time).** The checkpoint was due on
22 December at 12:00. Its specification, context file and case data were committed that day
at 14:00, without a build turn.

## Turns

Each turn: the owner commits, the coding agent runs its prompt, the result is reviewed and
tested, the turn record is written, the owner commits. No turn starts on failing tests.

| Turn | Result | Criteria | Target | State |
|---|---|---|---|---|
| 0 | Framing, specification, context file, case data | | 22 Dec | Done |
| 1 | Two versions, architecture, 2 reviews, prompts, story, evidence list | | 24 Dec | Done |
| 2 | Contracts, evidence, roles, versions, cases, automatic checks | IN, VER-1, 2, 5, OUT, SEC-5 | 26 Dec | Done |
| 3 | The engine: prompts, model client, runs, workflow, trial tool | ISO, FAIL, LOG, LIM, VER-3, 6, 7 | 26 Dec | Done. Version 1 runs for real, version 2 not yet |
| 4 | The pages, told as a story | UI, VER-4, SEC | 27 Dec | Done, 26 Dec |
| 5 | Model trial, first real runs, deployment | section 5 | 28 Dec, noon | |
| 6 | Saved example, argument-order test, hostile sheet; then what is marked *(later)* | UI-7, CMP | 28 Dec | |
| 7 | Final review of the deployed app, submission | all | 29 Dec, morning | |

Nothing was built on 25 December, so the design was cut (D31).

## Free calls

1,000 a day with the key the owner supplied on 26 December, renewed at 05:30 India time. The plan was made for 50,
and still fits. Tests with fake answers use none.

| Day | Use | Calls, at best to at worst |
|---|---|---|
| 26 Dec | Model trial, and 3 runs of version 1 | done |
| 28 Dec | One run of each version on the deployed app, saved as the example | 14 to 28 |
| 29 Dec, morning | Argument-order test for both versions | 12 to 24 |

## Waiting for the owner

- [ ] Check the 10 series events against the episodes, and set `approved = true` for those that are right (`evidence/TRB-JS-001.toml`). An event that is not approved is simply not used
- [ ] Download the updated asset pack from the program page, so the case text can be compared with it. **Needed before the first real run**
- [x] OpenRouter key, kept in `.env`. It allows 1,000 free calls a day and has a spending limit of 5 dollars
- [ ] **Say whether cheap paid models may be used (D37). Version 2 waits for this**
- [ ] Free Render account. Needed by turn 5
- [ ] Record who allowed coding tools other than OpenCode, and when (D1). The program page still names OpenCode
- [ ] Ask the teacher whether other cases must work (D8)
