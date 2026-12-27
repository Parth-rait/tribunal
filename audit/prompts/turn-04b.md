# Prompt for turn 4, second run: faults found in a browser, and the look

The pages of the first run work. They were then used in a real browser with a real run. Read
`AGENTS.md`, `audit/prompts/turn-04.md`, `src/tribunal/web/`, `content/story.md` and
`tests/test_web*.py`. For each fault, first write a test that fails where a test can show it.

**Faults**
1. While a run works, the page replaces everything every 3 seconds. A fact that the reader opened closes again, and the keyboard focus is lost. Replace only the cards whose state changed (compare `data-role-state`), and leave the others untouched, with their open facts and focus. When the run ends, show the finished page with a full reload, once.
2. Any other website can make a visitor's browser start a run here. Refuse `POST` requests whose `Sec-Fetch-Site` is neither `same-origin` nor `none`, and, if that header is missing, whose `Origin` is given and names another host than `Host`. A request with neither header is allowed. Answer 403 with a sentence.
3. The one line per attempt (LOG-1) never appears when the app runs under uvicorn, because nobody sets up the logger `tribunal`. Let `create_app` give it one handler to standard error at level INFO, only if it has none, without touching the root logger.
4. "Free calls return at 05:30" is added below refusals that have nothing to do with free calls, such as a broken sheet or another working run. Remove these additions. The sentence of the workflow is enough.
5. The finished run page tells the story at its end, although the reader just read it. Remove it there. For an edited sheet, keep the note that the story does not belong to it. The example page tells the story once, folded.
6. Times are shown as UTC with a date. Show the server's text as it is, and let the script turn each `<time>` into the reader's own time, hours and minutes, with the full date as title.

**The look.** The pages are correct but plain, and nobody sees how to begin. Keep the colours,
the fonts and all rules of the first prompt (no inline style, no other site, contrast, 360
pixels, keyboard, less movement). Change this:

*Start page*
- An opening that fills the first screen: the line "The Tribunal, case TRB-JS-001" in small letters; the first sentence of the question very large; the rest of the question below it, smaller; then two links that look like buttons: "Begin a hearing" (to the form on the same page) and "Read a finished hearing" (to `/example`). Behind it, made with CSS only: a dark room, a low ember glow from below, and at most 12 small embers that rise slowly. For readers who ask for less movement, the embers stand still.
- Then three short steps side by side: "Four argue", "Three judge alone", "You decide", with one sentence each. The last says that the app never combines the rulings.
- Then the story as a narrow column in the middle, with generous lines and numbered chapters. Each `[F8]` in it becomes a small link to that fact in the sheet, and opens the sheet if it is folded.
- Then the people: the 4 advocates under their sides and the 3 judges, each a small seal with the initials and the name. Names and sides come from the settings.
- Then the form, called "Begin a hearing": the two versions as two large cards side by side, the whole card clickable, the chosen one clearly marked with more than colour; version 1 chosen at the start; then the button. The JSON of the sheet is folded under "Change the charge sheet", and is open when a sheet was refused.

*Run page*
- The first sentence of the question large, the rest smaller. Below it one row with the 7 seals: a seal is dim while waiting, glows slowly while working, is lit when done, and has a crossed line when failed or not run. The state is also there as text. No seal shows a verdict.
- While working, one sentence says who is speaking now and how long a hearing usually takes: "about 3 minutes, at most 10".
- Judges: the verdict in large capitals at the top of each column, all three in the same colour and size, the principle below it in italics, then the rest.
- Evidence numbers stand in one row as small buttons. Opening one shows its text below the row. Use `<details>` or a button with `aria-expanded`; it must also work without JavaScript.
- Advocates and reasons keep readable line lengths, at most about 70 characters.
- The record is folded, except when the run failed or is incomplete.

Do not edit `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or `config/`. No network and
no `.env`. Never weaken a test: if one describes a look that this prompt changes, change it and
say which.

The computer has 8 GB of memory: run one command at a time, start no server or watcher that
keeps running, and do not run tests in parallel. Every model call counts against a daily
limit, so read several files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
changed, every assumption, and what you did not check. Do not run git commands that change anything.
