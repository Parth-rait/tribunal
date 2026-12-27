# Turn 4: the pages

26 December 2026.

**Intent.** Let a visitor read the story, start a hearing in either version, watch it, and read 3 separate rulings.

**Specification.** [0.5](../specs/specification.md): UI, VER-4, SEC-1, SEC-4, FAIL-4, 5, 7, LIM-4, 6.

## Run 1

**Prompt.** [turn-04.md](prompts/turn-04.md), started with "Read audit/prompts/turn-04.md and carry it out
exactly. Do not run git commands that change anything."

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, 23:12 to 23:30, in the same
sandbox and with the same limits as before. It used 591 MB at most.

**Verification.** Done by Claude Code. 395 tests pass and `ruff` is clean. The app was started and used in a real
browser, with a real version 1 hearing on a free model.
- It works: the hearing starts, all 7 roles are shown from the first second, answers appear as they come.
- Misuse: a second start is refused with a sentence, a body above 100 KB is refused, script text in a sheet is shown as text, and tricks with paths give 404.
- The browser showed 3 faults that no test had found: the refresh closes a fact that the reader has opened, another website can start a run, and the log line for each attempt never appears under uvicorn.
- Reading the templates showed 2 more: a sentence about free calls below refusals that have other causes, and the story told twice.
- The pages are plain, and the way to begin is hidden at the end of a long page.

All of this is in the [prompt for run 2](prompts/turn-04b.md).
