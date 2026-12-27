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

## Run 2

**Prompt.** [turn-04b.md](prompts/turn-04b.md), started in the same words as run 1.

**Execution.** The same tool, model, sandbox and limits, 26 December 23:34 to 23:43. It used 603 MB at most. It stopped at the free usage
limit while two tests still failed, so it gave no report.

**Verification.** Done by Claude Code. 404 tests pass and 2 fail. Both are mistakes in the tests:
one reads Python's compiled files as if they were text, the other counts the frame around the
version cards as a third card. `ruff` is clean.
- Requests from another website, or another address, are answered with 403. Requests from the app's own pages pass.
- The sentence about free calls no longer appears below a broken sheet.
- In the browser, a fact that was opened during a real hearing stayed open through later refreshes and kept the keyboard focus. The log line of each attempt now appears.
- The pages have no sideways scrolling at 360 pixels, and the links from the story open the sheet at the right fact.
- The hearing is kept in [audit/runs](runs/README.md).

## Run 3, and a repair by hand

**Prompt.** [turn-04c.md](prompts/turn-04c.md), with `opencode/nemotron-3.5-super-vl-free`. It stopped at once: the
limit holds for all free models of OpenCode. Nothing was changed.

**Repair.** Claude Code changed the two test lines itself, exactly as that prompt asks. These are the first
code lines in this project not written by OpenCode (D38).

**Verification.** 406 tests pass and `ruff` is clean. The repaired VER-5 test was tried with a model name placed in
the code, and it still fails as it should.

**Not checked.** A screen reader, other browsers, the finished page after the last change to a phone's width,
version 2, and the app on Render. The example page is still empty, because no example is saved yet.
