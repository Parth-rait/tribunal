# Prompt for turn 7, third run: faults seen in the browser

Read `AGENTS.md`, `static/style.css`, `static/film-page.css`, `base.html`, `film.html` and `start.html`. Change only these
files and the tests. Nothing in `src/tribunal/web/film/`, no Python code of the app, no wording except where named.

1. **The name in the header stands one letter per line**, on every page of the hearing. `width: min-content` meets the
   inherited rule that words may break anywhere. Write the name as "The", `<br>`, "Tribunal", and drop `min-content`.
   It must also never break inside a word.
2. **"Responsibility" breaks inside the word** in the row of seals at 360 pixels. No name, title or verdict may break
   inside a word at 360 pixels: give these `overflow-wrap: normal`, and make the names in the seals smaller there. Long
   typed text (reasons, arguments, the sheet) may still break anywhere.
3. **"Begin a hearing" at the end of the film is too faint** over the painting. Make it a filled button: background
   `var(--paper)`, letters `var(--ink)`, a little larger. On hover the colours swap. "Watch again" gets the background
   `rgb(15 11 8 / 0.72)` and the colour `var(--paper)`.
4. The link past the film in the first screen is too dim: full `var(--paper)`, always underlined.
5. **The titles of the sections are timid** next to the film. `h2` becomes `clamp(1.9rem, 4.5vw, 3.4rem)`, with 5rem of
   space above a section on wide screens and 3rem on phones; `h1` on the pages of a run becomes `clamp(2rem, 5vw, 3.6rem)`.
   The headings inside the comparison keep their size. In the row of seals the group labels keep theirs.
6. The sentence under the question on the page of a run has the tight letter spacing of a title. It is reading text: normal
   spacing, 1.1rem.
7. The two version cards say "Version 1" twice. Remove `span.version-number` and its rules.
8. The pages of a run, the example and the comparison begin on plain black. Put `/assets/ruined-hall.webp` behind their
   first 70vh too, much darker than on `/hearing` (at least 82% of the background colour over it), fading out to the
   background colour at the bottom. It lies behind the text, does not scroll sideways and is not announced.
9. The names "Defence" and "Prosecution" stand under each advocate's name although the column is already headed so. Hide
   the second one from the eye only on wide screens, where the two columns stand side by side.

Tests: the name in the header has the break; the rules for titles, names and verdicts do not allow breaks inside words;
no `version-number` is left. Change older tests only where they fix what is changed here, and name them.

At the end run `uv run ruff check .` and `uv run pytest -q`, and report what you built, which tests you changed and why,
and what you did not check.
