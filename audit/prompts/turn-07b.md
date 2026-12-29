# Prompt for turn 7, second run: the hearing looks like the film

The visitor now comes out of the film into the hearing. Both must look like one place. Read `AGENTS.md`,
`src/tribunal/web/film/css/film.css` (the look to follow), `src/tribunal/web/templates/`, `static/style.css` and
`tests/test_web*.py`. Change only `static/style.css`, `static/film-page.css`, `base.html`, and the classes and small markup named below in the
other templates. Do not change any wording except where this prompt says so, any Python code, or anything in `film/`.

**The look**
- Colours: background `#0f0b08`, text `#fbf8ee`, secondary text `#bdb8ad`, hairlines `#3d3731`, stronger lines and button frames `#9d988e`, panels `#17120e`, raised panels `#211a14`, one warm light for marks and links `#e9b27c`. Replace the values of the variables in `:root`, and use the variables everywhere. Text keeps a contrast of at least 4.5 to 1.
- Type: `@font-face` for Cormorant Unicase 400 and 500 and Geist 300, 400 and 500 from `/assets/fonts/`, with `font-display: swap`. If they are missing, the fallbacks are Georgia and system-ui, and nothing breaks. Titles (h1, h2, h3, verdicts, names in seals, big buttons): Cormorant Unicase, capitals, letter spacing -0.03em, line height 0.95. Everything one reads (story, arguments, reasons, facts): Geist 400, 1.02rem, line height 1.6, never in capitals. Labels: Geist 300, 0.75rem, capitals.
- Shapes: no rounded corners except the round seals and small number marks. Sections are divided by space and one hairline, not by boxes in boxes. A `role` card has a hairline on top and no frame or fill; the three judges are divided by vertical hairlines on wide screens.
- Buttons: transparent with a 1px frame, Cormorant Unicase in capitals, padding 0.95rem 1.6rem; on hover filled with the text colour, dark letters. The secondary button is the same with a hairline frame.
- Movement: at most 300 ms, none for readers who ask for less.

**The film page**, in `static/film-page.css` only: the small text (`#bodies`, `#centers`, labels) is hard to read over bright parts of
the picture. Give it a soft dark `text-shadow` (two layers, no box behind it) and weight 400.

**The header** on all pages of the hearing: three parts in one row. Left "The film" to `/`, in the middle "The Tribunal" on two lines ("The" above "Tribunal") in Cormorant Unicase to `/hearing`, right "A finished hearing" to `/example`. It wraps nowhere at 360 pixels (the side links may be smaller there).

**`/hearing`**
- The opening fills the screen. Behind it lies `/assets/ruined-hall.webp`, the last picture of the film, covering the screen, darkened by a gradient of the background colour so that all text stays readable; without the picture the dark room of today remains. Keep the warm glow and at most 10 slow specks of dust.
- The question stands bottom left, very large (up to 5rem, 2.4rem on phones); its second sentence and the two buttons bottom right on wide screens, below it on phones.
- Then the form, before "How a hearing works", the story and the people: whoever comes from the film has just been told the story. The story's title gets the note "The same case, to read." The links from the story to the facts must still open the folded sheet.
- The two version cards: a hairline frame; the chosen one has the text colour as its frame, 2px, and the mark "Chosen".

**A run, the example and the comparison**
- The verdict is the largest thing in a judge's column: Cormorant Unicase, up to 2.6rem, no box around it, all three alike. "NOT JUSTIFIED" may stand on two lines, but no word is ever broken.
- The principle below it in Geist 300, 1.15rem, not in italics.
- Seals: a thin ring; working glows warm and slowly; done is filled with the text colour, dark letters; failed is crossed as today.
- Facts stay small buttons in one row.

**Must stay**: every id, `data-*` attribute, address, form field and criterion of `specs/specification.md`; the focus outline; the skip link; no sideways scrolling at 360 pixels; the policy without inline style. All three verdicts stay equal in size, colour and place.

**Tests**: change older tests only where they fix the old look or the old order of `/hearing`, and name each one in the
report. Add tests: the fonts come from this site; the header has its three links on every page of the hearing; the form
comes before the story; the reading text is not set in capitals (look at the rules of `.claim-text`, `.story p`, `.facts`).

At the end run `uv run ruff check .` and `uv run pytest -q`, and report what you built, which tests you changed and why,
and what you did not check.
