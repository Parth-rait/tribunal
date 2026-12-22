# Turn 0: frame and specify

22 December 2026.

**Intent.** Settle what is being built and how it will be judged, before any code.

**Specification.** Written in this turn: [framing](../specs/framing.md),
[specification](../specs/specification.md), [decisions](../specs/decisions.md).

**Context.** The owner's project brief, compiled from the course pages and slides. The
public repository `IshanJawale/tribunal`, by another student: the owner pointed to it as
an example. Its documents were read and the case text was taken from it (see
[cases/README.md](../cases/README.md)). Its source code and tests were not opened. The
specification here was written separately. Some choices match because both follow the same
course rules.

**Plan.** Framing, criteria with IDs, architecture, context file, then the prompt for the
first build turn.

**Execution.** Drafted by Claude Code (Claude Opus 5.5 and 5.6), directed by the owner. The
owner decided that every role gets its own model.

**Verification**
- All 14 model names were found in OpenRouter's public list on 22 December 2026.
- A script confirmed that no model is used twice, that every profile file exists, and that the sheet has 8 facts, 6 open questions and both allowed verdicts.

**Not verified**
- The owner has not yet approved the specification.
- The case text has not been compared with the teacher's original document.
- No model has been called, so quality, speed and daily limits are unknown.
