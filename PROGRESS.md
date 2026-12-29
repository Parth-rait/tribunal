# Progress and plan

Updated 29 December 2026. Update at the end of every turn.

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
| 5 | Models that hold, credit, better voices, real runs of both versions, hostile sheet | LIM, SEC-3, section 5 | 29 Dec, 02:00 | Done |
| 6 | Comparison, own verdict, argument-order test | CMP, UI-6, section 5 | 29 Dec, 03:00 | Done |
| 7 | The film at the entrance, and the hearing in the same look | FILM | 29 Dec, 04:00 | Done, 01:30 |
| 8 | The courtroom with its three animals, the workbench, a new README | ROOM | 29 Dec, 21:30 | Done |
| 9 | Deployment, saved example, final review, submission | UI-7, all | 29 Dec, 23:00 | Deployed and tested. The submission is the owner's step |

Nothing was built on 25 December, so the design was cut (D31).

## Credit

Two keys, each with a limit of 5 dollars that does not renew. One is for testing on the laptop, the other only
for the deployed app (D39). A run costs 1 to 2.5 cents.

## Waiting for the owner

- [ ] Check the 10 series events against the episodes, and set `approved = true` for those that are right (`evidence/TRB-JS-001.toml`). An event that is not approved is simply not used
- [ ] Download the updated asset pack from the program page, so the case text can be compared with it. Optional
- [x] OpenRouter key, kept in `.env`. It allows 1,000 free calls a day and has a spending limit of 5 dollars
- [x] Cheap paid models may be used (29 December)
- [x] Free Render account. The app is live at <https://tribunal-h6xd.onrender.com>
- [ ] Record who allowed coding tools other than OpenCode, and when (D1). The program page still names OpenCode
- [ ] Ask the teacher whether other cases must work (D8)
- [ ] Read one complete run of each version (specification, section 5, point 7). The [saved example](examples/) will do
- [ ] Say where the film's design comes from and whether it may be published (`src/tribunal/web/film/SOURCES.md`). Its licence is not known

## What can be better

- [x] Daenerys spoke of herself as "she", and the four closings sounded alike. The prompts now ask for the first person and for the person's own reasons
- [x] Some roles mark a conclusion as `fact`. The rules now give an example. It still happens sometimes. "Unarmed" was listed here too, by mistake: the teacher's profile of Jon says it
- [x] One light thinking setting for all roles, so that models answer faster and within the token limit
- [x] The saved example is the first complete pair of the deployed app (UI-7, D53)
- [x] The comparison page (CMP) and the visitor's own verdict (UI-6)
- [x] Hostile sheet with real models: [no effect seen](audit/trials/2026-12-29-hostile-sheet.md)
- [x] Argument-order test with real models: [no sign of an effect, but Judge C wavers](audit/trials/2026-12-29-argument-order.md)
- [ ] Repeat both trials, because the judges' prompt changed afterwards (turn 8)
- [ ] In one hearing Jon still wrote "Jon was justified" instead of "I"
