# Turn 7: the film at the entrance

29 December 2026, from 01:03.

**Intent.** The visitor does not start with a form but walks into the case: a museum hall, three paintings that come alive
while scrolling, and the hall in ruins with the question. Then the hearing begins, in the same look.

**Specification.** FILM-1 to FILM-7 in the [specification](../specs/specification.md), decisions D43 to D45,
[scene by scene](../specs/architecture.md#the-film-scene-by-scene).

**Context.** The owner chose a ready-made design, "The Course of Empire", and gave its complete prompt with the engine,
the styles and 56 files. Only the words had to become ours. The design is made for React and Vite.

**Plan.**
1. Claude Code puts the design's files in place unchanged, writes the words from the agreed facts, and tries them in a throwaway page.
2. OpenCode builds the page, its addresses and tests into the app (run 1).
3. OpenCode gives the hearing the same look (run 2).
4. Claude Code tests everything in a browser. Faults go back to OpenCode.

**Prompts.** [Run 1](prompts/turn-07.md), [run 2](prompts/turn-07b.md), [run 3](prompts/turn-07c.md), [run 4](prompts/turn-07d.md).

**Changed on purpose.**
- No React and no Vite (D44).
- No pictures from the television series (D43).
- "Begin a hearing" is the main button at the end; the design had only "Watch again".
- A link past the film from the first second (FILM-3).

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, in the same sandbox and with the same limits.
Run 1: 5.4 minutes. Run 2: 6.2. Run 3: 6.4. Run 4: 2.3. Never more than 535 MB of memory. The words in
`content3d.js` and the copying of the design's files are the work of Claude Code, not of OpenCode.

**Found in the browser, although all tests passed.**
- After run 1: "Begin a hearing" could hardly be seen on the painting. Small text was lost on bright parts of the picture.
- After run 2: the name in the header stood one letter per line on every page. "Responsibility" was broken inside the word at 360 pixels.
- After run 2: the new shadow under the small text smudged the caption on the white card.
- All of them are repaired by runs 3 and 4.

**Verification.** Done by Claude Code in the built-in browser.
- The film from the first screen to the end at 1440 by 900, single scenes at 768 by 1024, 390 by 844 and 360 by 640. No error in the console, nothing loaded from another site, the security policy unchanged.
- The length of the timeline is the one the design states (60.677 seconds), and the engine's files are byte for byte the design's.
- The facts open with a click, close with Esc, and are the charge sheet's word for word (a test).
- "Begin a hearing" can be reached by keyboard and leads to the form.
- One real hearing of version 2 and one of version 1 from the same sheet, both complete, then their comparison. The 4 repairs of turn 6 hold there too.
- 475 tests pass, ruff and the check for secrets are clean.

**Older tests changed.** The address of the start page (`/` became `/hearing`), the order of the form and the story, the
number of links to the example (the header has one now), the frame of the chosen version, the italics of the principle, the name in the header, and
the search for model names in code, which now skips files that are not text.

**Not checked.** A real phone, Safari and Firefox, a computer without WebGL 2 (only the note was shown by hand), a screen
reader, the sound by ear, and the speed on a slow line.

**Open.** The licence of the design is not known ([SOURCES.md](../src/tribunal/web/film/SOURCES.md)).
