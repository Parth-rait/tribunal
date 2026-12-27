# Turn 3: the engine

26 December 2026.

## Part a: the input of a role, and one call to a model

**Intent.** Build what each role is told, and one honest attempt at calling one model.

**Specification.** [0.5](../specs/specification.md): ISO-1, 2, 4, 5, SEC-2, VER-6, 7, LOG-2, 3, FAIL-2.

**Prompt.** [turn-03a.md](prompts/turn-03a.md), started with "Read audit/prompts/turn-03a.md and
carry it out exactly. Do not run git commands that change anything."

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, 22:43 to 22:52, in the same
sandbox and with the same limits as turn 2. It started from the saved result of turn 2, which
the owner had not yet committed (D34).

**Verification.** Done by Claude Code. 300 tests pass and `ruff` is clean. The code was read in full.
Two gaps go into the prompt of part b: a refused call does not say why, and the waiting time a
busy provider asks for is lost.

**Not verified in this part.** The tests use fake answers. The first real calls follow in part b.

## Between the parts: the first real calls

The free models chosen on 24 December were tried with the real case and mostly failed. The
[trial](trials/2026-12-26-free-models.md) led to D35, D36 and D37: a busy provider does not use up an
attempt, version 1 got another model, and the limits per call grew.

## Part b: a whole run

**Prompt.** [turn-03b.md](prompts/turn-03b.md), started in the same words as part a.

**Execution.** The same tool, model, sandbox and limits, 22:55 to 23:12, from the saved result of part a.

**Verification.** Done by Claude Code. 369 tests pass and `ruff` is clean. The workflow was read in
full, and so was the test for VER-3: it records the complete requests of both versions and
compares everything except the model name, headers included.

**Assumptions of the agent, accepted.** 5 repeats after a busy call mean at most 6 busy calls. The
last of them ends the role, so a role makes at most 7 calls. A crash leaves the calls it cut off marked `sent`.
