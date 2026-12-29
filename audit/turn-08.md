# Turn 8: the courtroom, the workbench and the README

29 December 2026, from 20:39.

**Intent.** The owner asked for four things: a small mascot while the trial takes place, a page that feels alive and is easy to find one's way in,
outputs that read as easily as a good support page, and a README with pictures.

**Specification.** ROOM-1 to ROOM-10 in the [specification](../specs/specification.md), decisions D46 to D51.

**Plan.**
1. Claude Code draws three animals and seven figures as SVG and checks them as pictures.
2. OpenCode builds the courtroom and the workbench (run 1), then the light papers and the figures (run 2).
3. Claude Code tests with a replay of a saved real hearing at real speed, which costs nothing, and then with real hearings.
4. Claude Code writes the README and takes its pictures from the running app.

**Prompts.** [Run 1](prompts/turn-08.md), [run 2](prompts/turn-08b.md).

**Asked for and not done as asked.**
- *Pictures from a set on Behance.* Its page says that no use is allowed without the artist's permission. Own figures were drawn instead (D49).
- *Hosting on GitHub or Vercel.* Neither can run a hearing (D51). Render stays, and deploys from GitHub by itself.

**Prompt of the judges changed.** They are asked for short, plain sentences, in both versions alike. Checked with one real hearing of each version, see [the runs](runs/README.md). The tests of
[argument order](trials/2026-12-29-argument-order.md) and the [hostile sheet](trials/2026-12-29-hostile-sheet.md) were made before this change and were not repeated.

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, in the same sandbox and with the same limits.
Both runs were stopped by the limit of 25 minutes, never with more than 620 MB of memory in run 2. Run 1 left 7 of its own tests failing.
Run 2 settled them and left 2 failing. The task was too large for one run: the earlier ones took 2 to 7 minutes.

**Finished by Claude Code, not by OpenCode** (as D38 allows, because of the deadline).
- The files of the three animals and seven figures (`_mascots.html`, `_figures.html`), as planned.
- The last part of `style.css`: spacing, one line for all three verdicts, the courtroom in one screen, smaller seats on a phone.
- `test_web_turn08b.py`: ROOM-9, ROOM-10, and FILM-1, FILM-7, SEC-3 and SEC-6, which no test had named.

**Found, although most tests passed.**
- On the example page the papers had lost the plain names of their roles. The test of turn 6 was right and the page was wrong. Repaired in `_macros.html`.
- The test for unique names on a page also counted `data-role-id`. The test was wrong. Repaired.
- A test expected the table of calls for a hearing without calls. The test was wrong: it now has a call.
- "FAILED" was struck through beside its step, which reads like the opposite. Repaired.
- The example's "Run date" showed only a time, because the script shortens times to the visitor's clock. It now shows the date too (UI-7).
- The film's labels still had long dashes. Repaired.

**Verification.** Done by Claude Code, in Chrome.
- A saved real hearing of each version, played again through the real app: 1440, 1024, 768, 390 and 360 pixels wide. Nothing runs over the edge, and the console is empty.
- The five views open by click, by address and with the back button. Without JavaScript all five are on the page. With reduced motion nothing moves.
- "Let me decide before I see the rulings" hides rulings and evidence, also after a reload, and opens them once a verdict is kept.
- A hearing with a broken advocate and one with a broken judge: no ruling is invented, and the empty place says why.
- One real hearing of each version with the new judge prompt, both complete at the first try ([runs](runs/README.md)).
- 505 tests pass, ruff and the check for secrets are clean.

**Older tests changed.** The words "This assumes" (was "Assumption"), "For the defence" on a paper, the raven's line in place of "is speaking now",
the record as a view of its own (it was folded), the order of the views, two font sizes, the dashes in the film's labels, and the test for a missing example, which now looks into an empty folder.

**Saved example.** The first pair made with the final prompts, from the laptop, until the deployed app has made one (D52).

**Not checked.** A real phone, Safari and Firefox, a screen reader.

**Open.** In one hearing Jon's paper began "Jon was justified" although the prompt asks for the first person.
