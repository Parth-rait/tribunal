# Audit trail

Each turn has a record: intent, specification, context, plan, execution, verification and
commits. It also says what was not checked. The exact prompt given to the coding agent is
kept in `prompts/`.

| Turn | Intent | Criteria | Prompt | Record |
|---|---|---|---|---|
| 0 | Frame and specify | defines them | conversation, no saved prompt | [turn-00.md](turn-00.md) |
| 1 | Two versions, architecture, review of the specification, prompts, story | adds VER, CMP, LIM, SEC; revises the rest | conversation, no saved prompt | [turn-01.md](turn-01.md), reviews of [0.2](reviews/specification-0.2.md) , [0.3](reviews/specification-0.3.md) and [0.4](reviews/specification-0.4.md) |
| 2 | Contracts, roles, versions and cases | IN, VER-1, 2 and 5, OUT, SEC-5 | [run 1](prompts/turn-02.md), [run 2](prompts/turn-02-fix.md) | [turn-02.md](turn-02.md) |
| 3 | The engine: inputs, model calls, workflow | ISO, FAIL, LOG, LIM, VER-3, 6, 7 | [part a](prompts/turn-03a.md), [part b](prompts/turn-03b.md) | [turn-03.md](turn-03.md) |
| 4 | The pages | UI, VER-4, SEC, LIM-4, 6 | [run 1](prompts/turn-04.md), [run 2](prompts/turn-04b.md), [run 3](prompts/turn-04c.md) | [turn-04.md](turn-04.md) |
| 5 | Models that hold, credit, better voices | LIM-1, 6, 7, SEC-3, VER | [prompt](prompts/turn-05.md) | [turn-05.md](turn-05.md) |
| 6 | Comparison, own verdict, argument-order test | CMP, UI-6, section 5.8 | [run 1](prompts/turn-06.md), [run 2](prompts/turn-06b.md) | [turn-06.md](turn-06.md) |
| 7 | The film at the entrance, the hearing in the same look | FILM | [run 1](prompts/turn-07.md), [run 2](prompts/turn-07b.md), [run 3](prompts/turn-07c.md), [run 4](prompts/turn-07d.md) | [turn-07.md](turn-07.md) |
| 8 | The courtroom, the workbench, plain judges, the README | ROOM | [run 1](prompts/turn-08.md), [run 2](prompts/turn-08b.md) | [turn-08.md](turn-08.md) |
| 9 | Deployment, the live test, the saved example | UI-7 | no code was written, so no prompt | [turn-09.md](turn-09.md) |

To find a turn's commits: `git log --grep "Turn 0"`.
