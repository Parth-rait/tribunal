# Progress and plan

Updated 24 December 2026. Update at the end of every turn.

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
| 2 | Contracts, evidence, roles, versions, cases, automatic checks | IN, VER-1, 2, 5, OUT, SEC-5 | 24 Dec | Prompt ready |
| 3 | Store, snapshot, model client, call limits; then the model trial | LOG, LIM, VER-6, 7, FAIL-2 | 25 Dec | |
| 4 | Prompt builder, workflow, comparison rules; first real run of each version | ISO, FAIL, VER-3, CMP | 26 Dec | |
| 5 | Pages, told as a story | UI, VER-4, SEC | 27 Dec | |
| 6 | Deployment, saved example, argument-order test | UI-7, section 5 | 28 Dec | |
| 7 | Final review, both versions checked on the deployed app, submission | all | 29 Dec, morning | |

## Free calls

50 a day for everything together, renewed at 05:30 India time. Tests with fake answers use none.

| Day | Use | Calls, at best to at worst |
|---|---|---|
| 25 Dec | Model trial | 8 to 16 |
| 26 Dec | One run of each version | 14 to 28 |
| 27 Dec | Pages, built on fake answers | 0 |
| 28 Dec | First pair on the deployed app | 14 to 28 |
| 29 Dec, morning | Argument-order test for both versions | 12 to 24 |

## Waiting for the owner

- [ ] Check the 10 series events against the episodes, and set `approved = true` for those that are right (`evidence/TRB-JS-001.toml`). Needed by turn 4
- [ ] Download the updated asset pack from the program page, so the case text can be compared with it. **Needed before turn 4**
- [ ] Free OpenRouter account and key, without credit, kept in `.env`. Needed on 25 Dec for the model trial
- [ ] Free Render and Neon accounts. Needed by turn 6
- [ ] Choose an access code and send it to the teacher with the submission. Needed by turn 6
- [ ] Record who allowed coding tools other than OpenCode, and when (D1). The program page still names OpenCode
- [ ] Ask the teacher whether other cases must work (D8)
