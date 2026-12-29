# Turn 6: comparison, own verdict and argument order

29 December 2026, from 00:33.

**Intent.** A visitor can put the two versions side by side and write down their own verdict. The owner can test whether
the order of the arguments changes a ruling.

**Specification.** [0.6](../specs/specification.md): CMP-1 to CMP-5, UI-6, section 5.8.

**Context.** Both versions hold real hearings since turn 5. This was marked "later" until then (D41).

**Plan.**
1. OpenCode builds the comparison, the own verdict and the order test, each test first.
2. Claude Code reads the code and uses the pages in a browser with two real hearings.
3. Faults go back to OpenCode as a second prompt.
4. Claude Code runs the order test with real models.

**Prompts.** [Run 1](prompts/turn-06.md), [run 2](prompts/turn-06b.md).

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, in the same sandbox and with the same limits.
Run 1: 00:33 to 00:53, 652 MB at most. Run 2: 00:56 to 00:59, 450 MB at most.

**Found in the browser after run 1, although all 453 tests passed.**
- Every evidence number on the comparison page was a bar as wide as the column, because a piece of the template had been copied and the copy lacked a part.
- A refused comparison was headed "The hearing could not start".
- The page said "Your verdict is kept" although nothing had been chosen.
- One button touched the text field above it.

**Verification.** Done by Claude Code.
- A hearing of version 2, then the same sheet in version 1 with the button, then the comparison through its link. Both were complete.
- The two addresses in reverse order still show version 1 on the left. The same run twice, an unknown run and the missing example are refused with a sentence.
- The own verdict survives a reload. HTML typed into it stays plain text. No request is sent.
- At 360 pixels nothing is cut off.
- [Argument order](trials/2026-12-29-argument-order.md): no sign of an effect for Judges A and B. Judge C wavers.
- All 4 faults were repaired by run 2. 457 tests pass.

**Not checked.** The deployed app, a screen reader, and the comparison of the saved example, which does not exist yet.
