# Audit trail

Each turn has a record: intent, specification, context, plan, execution, verification and
commits. It also says what was not checked. The exact prompt given to the coding agent is
kept in `prompts/`.

| Turn | Intent | Criteria | Prompt | Record |
|---|---|---|---|---|
| 0 | Frame and specify | defines them | conversation, no saved prompt | [turn-00.md](turn-00.md) |
| 1 | Contracts, roles and models | IN, MOD, OUT | [turn-01](prompts/turn-01.md) | after the run |

To find a turn's commits: `git log --grep "Turn 0"`.
