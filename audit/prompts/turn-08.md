# Prompt for turn 8: the courtroom and the workbench

Read `AGENTS.md`, `LESSONS.md`, and in `specs/specification.md` the sections "Pages", "Failures", "Safety" and above all
**ROOM-1 to ROOM-8**. Then build exactly this. Work only in `src/tribunal/web/` and `tests/`. Do not touch `web/film/`,
`film.html`, `film-page.css` or the workflow. `templates/_mascots.html` is finished: use it, change nothing in it.

The content security policy forbids inline styles and inline scripts, also `style="..."` attributes and
setting `element.style` from the script: use classes and `data-` attributes only. No new package, no outside address.
Write no em dash (U+2014) in any visible text; replace the ones in `example.html`.

## 1. Data (`views.py`, `build_run_page`)

Add, computed only from the run:

- `phases`: 4 dicts `{id, label, state}` with labels "Sheet read", "Four argue", "Three rule alone", "You decide" and ids
  `sheet`, `argue`, `rule`, `decide`. State is one of `waiting`, `working`, `done`, `failed`. The sheet is always done.
  "Four argue" is done only if all 4 advocates are done, failed if one is failed, else working. "Three rule alone" is done only if
  all 3 judges are done, failed if one is failed or not run, working if one is working, else waiting. "You decide" is working when the run is complete
  or incomplete, else waiting.
- `mascots`: for `wolf` (defence) and `dragon` (prosecution) a state from the two roles of that side, by one shared
  function: `failed` if one failed or did not run, `done` if both are done, `working` if one is working, else `waiting`. For `raven`:
  `waiting` while the advocates argue, `flying` while the run is judging, `done` when complete, `failed` when incomplete or failed.
- `raven_says`: one or two short sentences from the real states, no numbers of verdicts:
  - arguing, nobody finished: "All four are writing. I wait for their papers."
  - arguing, some finished: "Jon Snow has handed in a paper. Tyrion Lannister and Grey Worm are still writing."
    (names from data, "has"/"have" and "is"/"are" correct, commas and "and" for lists)
  - judging, nobody finished: "I have carried all four papers to the bench. Each judge reads them alone."
  - judging, some finished: "Judge A has ruled. Judge B and Judge C are still thinking." (the part of the name before the colon)
  - complete: "All three have ruled, each alone. Now it is your turn."
  - incomplete: "Not every seat could finish. What is missing is marked in its place."
  - failed: "This hearing could not be finished. Each place says what happened."
- `evidence_rows`: every agreed fact of the snapshot in order, then every approved event of the snapshot. Each row:
  `number`, `text`, `uses`: one entry for each of the 7 roles in their order, `{role_id, name, initials, kind: "advocate"|"judge", used: bool, claims: (texts)}`.
  A role used a fact if one of its points (or reasons) names it in its evidence. Only roles that are done have claims. No totals anywhere.

Keep the old keys. Unknown or broken stored values must not crash the page.

## 2. The working page (`_changing.html`, first part)

The section `class="seals"` with its groups and seals stays as it is in structure (tests and the script use it) but becomes the
**courtroom**. Order on the page:

1. A rail of the 4 phases: `<ol class="phases" aria-label="Where the hearing is">`, each `<li class="phase phase-STATE" data-role-id="phase-ID" data-role-state="STATE">` with label and a small word for
   the state ("done", "now", "next", "failed"). Beside it the clock: `<p class="clock">Time in court <span data-clock data-started="ISO">0:00</span></p>`.
   Without a start time leave the clock out. The clock is not a live region.
2. The courtroom, a box with a hairline border and a warm glow from below, as a grid:
   judges' group on top in the middle over the whole width; below it left the defence with the wolf, in the middle the raven with its speech, right the
   prosecution with the dragon. The animals stand under or beside the seats of their side, about 84px wide, the raven 104px.
   Each animal sits in `<div class="keeper keeper-wolf keeper-STATE" data-role-id="mascot-wolf" data-role-state="STATE">` with a visible small caption that says who it is:
   "The wolf keeps the defence", "The dragon keeps the prosecution", "The raven carries the papers". The speech is
   `<p class="raven-says" role="status" data-live="raven">`. Remove the old "speaking" sentence as a paragraph, but keep its text ("... A hearing is usually about a minute, at most 10.") as `note` with `data-live="speaking"`.
   Every seat links to the paper of its role: `<a class="seal-link" href="#paper-ROLEID">` around mark and name.
   When the role is working, the seat shows three small moving dots (`<span class="quill" aria-hidden="true"><i></i><i></i><i></i></span>`).
3. A choice, only with JavaScript (`hidden` until the script shows it): a checkbox "Let me decide before I see the rulings" with one sentence:
   "The rulings stay covered until you have written your own verdict." (`data-decide-first`)
4. The papers of the advocates and judges as now, `id="paper-ROLEID"` on every card. A card without an answer is one compact line, not a tall empty box.

Keep the sentence about asking every 3 seconds, as a small note at the end.

## 3. The finished page: the workbench (ROOM-4 to ROOM-7)

1. The phases rail (no clock; instead "Time in court 1:04" if start and end are known), then a strip `class="raven-strip"` with the raven and what it says.
2. `<nav class="views" aria-label="Parts of this hearing">` with 5 links: "The rulings" `#rulings`, "The arguments" `#arguments`, "The evidence" `#evidence`,
   "Your verdict" `#your-verdict`, "The record" `#record`. It sticks to the top while scrolling, with the page colour behind it. On a phone it
   scrolls sideways inside itself and never widens the page.
3. Five `<section class="view" id="..." data-view>` in that order. With JavaScript only one is shown at a time (`hidden` on the others) and its link has
   `aria-current="true"`; the address part after # chooses it, back and forward work, a link to something inside a view (`#paper-jon-snow`) opens that view first and then scrolls there.
   Default: the rulings. Choosing a view moves the focus to its heading (`tabindex="-1"`), but not on first load. Without JavaScript everything is visible and the links are plain jumps.
   - **Rulings**: the heading "The judges" and the notice about the run's state as now, 3 judge cards side by side. In a card: name, verdict, main principle, reasons; then "Strongest objection" and "Doubt" folded in one
     `<details class="more">` with the summary "The strongest objection, and the doubt". Below: the "other version" form and the compare link as now, then a link "Next: the arguments".
   - **Arguments**: the heading "The advocates". Two columns, defence left, prosecution right. Above each column two buttons with the names of its two advocates (`data-pick="ROLEID"`, `aria-pressed`), shown only by the script; with the script one paper per column
     is visible, first the first of each side. A link to a hidden paper picks it. In a card: position, points and closing are visible; "Strongest point against" and "Doubt" folded in `details.more` ("The strongest point against, and the doubt"). On a phone the columns stand below each other. Then a link "Next: the evidence".
   - **Evidence**: heading "The evidence", one sentence: "Which facts did each role rest its case on? A lit seal means that the role used the fact." Then for every row: number and text of the fact, the 7 seals (small, lit = used, dim = not used, the
     advocates of each side and the judges in three groups with their labels), and `<details>` "What they said with it" with name and claims, only if somebody used it; otherwise the words "Nobody used this fact.".
     Each seal has a text for screen readers: "Jon Snow: used" / "not used". On wide screens the fact stands left and the seals right.
   - **Your verdict**: as now. Then a link "Next: the record".
   - **Record**: "Who took part" with the `section class="seals"` as it is now, then the calls table and the download as now, no longer folded.
     Put a wide table in its own box that scrolls sideways.
   A failed run shows the same views, without "Your verdict" if it is not shown today. Its default view is the rulings too.
4. **Decide first**: the choice from the working page is kept in `sessionStorage` under the run's path. If it is on and the run is complete or incomplete, and no verdict is kept yet for this page, the rulings view and the evidence view show, instead of
   their content, a cover: the raven, "The rulings are sealed until you have decided.", a button "Write my verdict" (goes to that view) and a button "Break the seal now". `body` or the region gets a class, the covered content gets `hidden`. The first view is then the arguments. Keeping a verdict or breaking the seal uncovers everything, forgets the choice and
   opens the rulings. If storage does not work, nothing is covered. If the script fails, nothing is covered.
   The own verdict is still never compared with the judges'.

**The example page** uses `_changing.html` twice. Every id must be unique there: give the partial a prefix (`v1-`, `v2-`) when `page.is_example`. There, no tabs: all views stand below each other, without the sticky links, the other-version form or "Next" links. Its record stays where it is today.

## 4. Movement (`style.css`)

Styles for the classes in `_mascots.html`. Use `transform` and `opacity` only, `transform-box: fill-box` and a sensible `transform-origin`:

- `.mascot-asleep` is hidden unless the keeper is `waiting`; then `.mascot-awake` is hidden and the animal breathes slowly.
- `working`: the tail wags slowly, the head looks a little left and right, the dragon's smoke rises (hidden otherwise). Same tempo for both.
- `done`: awake and still, with a warm glow behind it. `failed`: grey (`filter: grayscale(1)`), dimmed, asleep.
- Raven: `.mascot-wing-far`, `.mascot-wing-near` and `.mascot-scroll` are visible only when `flying`, `.mascot-wing-folded` only when not flying. `waiting`: awake, tilts its head now and then. `flying`: the wings beat, the body moves up and down, the whole bird drifts a little left and right in its column. It never covers text.
- A paper that has just been handed in appears softly once. The verdicts of a finished hearing appear one after the other within half a second.
- `prefers-reduced-motion`: nothing moves (the rule at the end of the file does this; keep it last) and everything is visible.

Use only the colour variables that exist. Verdict words keep one colour for both verdicts. At 360, 390, 768 and 1440 px nothing overflows sideways.
On a phone the courtroom is one column: judges, raven, defence with wolf, prosecution with dragon; the seats of a group stand beside each other.

## 5. The start page

Beside the button "Start the hearing" a small raven (state `done`) with the sentence "I carry the papers. Two sides, three judges, and then it is up to you."
In "The people" the wolf stands with the defence and the dragon with the prosecution, both `done`.

## 6. Tests (`tests/test_web_turn08.py`)

One or more for each criterion, named after it (`ROOM-1` in the docstring): phases and mascot states for every kind of run, wolf and dragon by the same rule, the raven's sentences,
the evidence rows (a used fact, an unused fact, a failed role, no number of uses), 5 views in order and all visible without a script (no `hidden` in the HTML), unique ids on the run page and on the example page with both files, the raven and texts from
the sheet are escaped, no `style=` attribute, no em dash in any template, the status fragment carries phases and mascots. Change an older test only where this prompt changes the page, never weaken one, and list each change in your report.

At the end run `uv run ruff check .` and `uv run pytest -q`, fix what fails, and report briefly: what you built, which old tests you changed and why, what you did not check.
