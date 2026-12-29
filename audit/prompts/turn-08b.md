# Prompt for turn 8, second run: figures, and papers that read easily

Read ROOM-1 to ROOM-10 in `specs/specification.md`. Work only in `src/tribunal/web/` (not `web/film/`, `film.html`,
`film-page.css`) and `tests/`. `_mascots.html` and `_figures.html` are finished: use them, change nothing in them.
Still valid: no inline style or script, no `style=`, no outside address, no em dash in visible text.

## 0. First: finish the last run

The run before this one stopped at its time limit. The pages work, but 7 tests in `tests/test_web_turn08.py` fail. Run `uv run pytest -q tests/test_web_turn08.py` and settle each, code or test, by the prompt `turn-08.md`:
- In the raven's sentences and in the evidence rows the roles come in this order: defence, prosecution, judges (Jon Snow, Tyrion Lannister, Daenerys Targaryen, Grey Worm, Judge A, B, C). The code follows the order of the settings, which mixes the sides. Fix the code.
- The views of a run page have exactly the ids `rulings`, `arguments`, `evidence`, `your-verdict`, `record`. Inner elements that already use such an id get another one.
Do this quickly, then go on.

## 1. Figures

`_figures.html` has the macro `figure(role_id, initials)`. Import it where it is needed. The figure replaces the letters inside every `.seal-mark` and `.seal-person` (courtroom, start page, record,
evidence view, comparison page). It fills the circle (`border-radius: 50%; overflow: hidden`). Sizes: 5.5rem in the courtroom, 4rem on the start page and in the head of a paper, 2.5rem in the
evidence view and the comparison. States: waiting = dimmed; working = a warm ring that glows, and the `.figure-head` nods a little; done = full colour with a thin light ring; failed or not run = grey, with the line across it as now.
In the evidence view: used = full colour, not used = grey and dimmed. `.figure-eyes` blinks now and then (scaleY, `transform-box: fill-box`), not under reduced motion.
Every head of an advocate's or a judge's paper shows the figure, the name and one line below:
- advocates: "For the defence" or "For the prosecution"
- judges: a line from a small fixed table in `views.py`, by role id; an unknown id gets none:
  - judge-a: "After Kant. Asks: could everyone follow the rule behind this act?"
  - judge-b: "After Mill. Asks: what was likely to happen to people, either way?"
  - judge-c: "After Arendt. Asks: was power shared here, or replaced by violence?"

  The same line stands under each judge in "The people" on the start page.

## 2. Papers that read easily (ROOM-10)

Every card (`.role-advocate`, `.role-judge`, the evidence rows, your verdict) becomes a sheet of light paper on the dark page. Do it by giving the colour variables new values inside these
elements, so that everything in them follows: background `#fbf8ee`, `--text: #1d1915`, `--muted: #655d53`, `--border-soft: #ddd5c4`, `--border: #8a8175`, `--accent: #8a4b1c`, `--focus: #8a4b1c`, `--surface: #f3eddd`,
`--surface-raised: #ece4d0`, `--bg: #fbf8ee` (check that buttons inside stay readable: dark fill, light letters). Radius 18px, padding 2rem (1.25rem on a phone), no frame, no line between the columns, 1.25rem gap. Text contrast at least 4.5 to 1.

Reading text: Geist 1.0625rem, line height 1.6, at most 62 characters wide, 1.25rem between reasons. Air between the parts (2rem). Headings inside a paper are plain sentences in Geist 500, 1.0625rem, no capitals, no letter spacing, in the text colour:

- judge: name, line, then the verdict (largest thing), the principle as the opening paragraph (1.2rem), "Why" with numbered reasons, then folded: "The best argument against this ruling" with the objection and "The judge's answer", and "What could change this ruling" with the doubt. The summary of the fold: "The best argument against it, and the doubt".
- advocate: name, line, the position as the opening paragraph, "Three reasons" numbered, "Last words" with the closing, then folded "The best point against me", "My answer", "What I am not sure about". The summary: "The best point against me, and my doubt".

Every reason and every point: the first sentence in the text colour with weight 500, the rest of the same text after it in normal weight. Split in `views.py` into `lead` and `rest` at the first `.`, `!` or `?` that is followed by a space and a capital letter; no split if there is
none or if the first part has fewer than 20 characters. `lead + rest` must be the original text, character for character (a test). `text` stays for the comparison and evidence views.
Below it, small and quiet: the evidence numbers as before, and the labels as short words in small print, not in capitals ("inference", "prediction", "based only on the series"); the assumption of a prediction as "This assumes: ...".

The state line ("State: done. Last changed ...") moves to the end of the paper in small muted print. It must stay on the page (UI-3). While a role works its card shows figure, name, line and state only, compact, on the dark ground (no light paper before there is something to read).

The three rulings stay side by side from 1000px on; below that they stand below each other in full width, because three narrow columns are hard to read. The page is up to 76rem wide on the rulings view.

The views' headings are centred with one short sentence below, muted:
- The judges: "Three rulings. Each judge decided alone."
- The advocates: "Choose one from each side and read them face to face."
- The evidence: its sentence as before
- Your verdict: "You have heard everyone. What do you say?"
- The record: "Every call that was made in this hearing."
4rem above a heading, 2.5rem below the sentence. The five links of the workbench are quiet: normal letters, no capitals, 0.95rem, the chosen one underlined in the accent colour.

The start page's "How a hearing works" and "The people" get the same air: figures large and centred with the name below, three steps as three light papers.

## 3. Less clutter

- On the run page the question is small: the first sentence at most 2rem, centred, the rest of the question below it muted at 1rem, the version once ("Version 1: one model"), not twice. At 1440 by 900 the whole courtroom with the animals must be visible without scrolling.
- The rail of phases is centred: four words with a small round mark before each (filled = done, glowing = now, empty = next), the state word only for screen readers, except "failed", which is written out.
- In the courtroom the state stands once below the name as one quiet word ("waiting", "writing" for a working advocate, "thinking" for a working judge, "done", "failed", "not run"). The word of the data stays in `data-role-state` and, for screen readers, as "State: working".
- The speech of the raven stands in a light speech bubble (paper colours, radius 18px, a small point towards the raven, made with a pseudo-element). The small captions of the wolf and the dragon stay; the raven needs none on a finished page.
- "Let me decide before I see the rulings" is one line with its sentence below, centred, without a frame inside a frame.
- On a finished run that is complete, "Run state: complete" and "This run is complete." become one small muted line at the end of the rulings view. For an incomplete or failed run the notice stays at the top and clearly visible.
- Evidence view: every fact is one paper. Fact number and text left (up to 34rem), the figures right in three labelled groups with 2.5rem figures that use the whole remaining width. "What they said with it" opens inside the same paper; there every role is one line of name, then its sentences.
- "What they said with it" and all other folds have a pointer, a clear triangle and at least 44px of height to click.

## 4. Tests

`tests/test_web_turn08b.py`: ROOM-9 (a figure for each of the 7 roles, the three judge lines, an unknown id falls back to letters), ROOM-10 (split keeps the text; headings; nothing cut), and the older tests that this prompt changes. Never weaken a test; list each change.

At the end run `uv run ruff check .` and `uv run pytest -q`, fix what fails, and report briefly.
