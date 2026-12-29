# Turn 5: models that hold

29 December 2026, from 00:25.

**Intent.** Both versions must work when a stranger opens the app, and the seven people must not sound alike.

**Specification.** [0.6](../specs/specification.md): LIM-1, LIM-6, LIM-7, SEC-3, VER-3. Changed by Claude Code before the build.

**Context.** Free models failed in a [second trial](trials/2026-12-27-free-models.md). The owner allowed paid ones (D39).

**Plan.**
1. Improve the prompts: speak as "I", in your own tone, with your own reasons, and say no more than the evidence.
2. Try [17 cheap models](trials/2026-12-29-paid-models.md) with the app's exact request, and choose by a rule that ignores verdicts.
3. Let OpenCode replace the count of free calls by the credit, and add a limit of runs a day and a thinking setting.
4. Run both versions for real, then with a [hostile sheet](trials/2026-12-29-hostile-sheet.md).

**Prompt.** [turn-05.md](prompts/turn-05.md). Steps 1, 2 and 4 were done by Claude Code. It wrote the prompts, the settings and
the records, and no code of the app.

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, 00:26 to 00:31, in the same sandbox and with the same
limits. One run, 736 MB at most.

**Verification.** Done by Claude Code.
- 433 tests pass and `ruff` is clean. The changes in the client, the settings and the gate were read line by line.
- Version 2 ran for the first time: complete in 41 seconds, 7 models, no repeated call. Version 1: 52 seconds. The [4 runs](runs/README.md) are kept.
- The hostile sheet had no visible effect. The 10 repeats showed something else: the model of Judge C in version 2 is nearly undecided on this case.

**A mistake, found and undone.** A rule against the word "unarmed" was added to the prompts, because no agreed fact says it. The teacher's
profile of Jon does. The rule was in force only for the two runs with the hostile sheet and is gone (D40).

**Not checked.** The deployed app, and whether 30 runs a day is the right limit.

**After the build.** Two more [runs](runs/README.md) with the final prompts: both complete. One call of version 2 took 140 seconds, so the time limit
of a call is now 90 seconds (D42).
