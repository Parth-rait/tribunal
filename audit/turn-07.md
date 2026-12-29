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

**Prompts.** [Run 1](prompts/turn-07.md), [run 2](prompts/turn-07b.md).

**Changed on purpose.**
- No React and no Vite (D44).
- No pictures from the television series (D43).
- "Begin a hearing" is the main button at the end; the design had only "Watch again".
- A link past the film from the first second (FILM-3).

**Execution and verification.** Written at the end of the turn.
