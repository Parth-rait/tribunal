# Prompt for turn 6: compare, your own verdict, and the argument-order test

Read `AGENTS.md`, `specs/specification.md` (CMP-1 to CMP-5, UI-6, UI-7, SEC-1, SEC-4, ISO-5, FAIL-5 and
section 5, number 8), `LESSONS.md`, `src/tribunal/web/`, `src/tribunal/prompts.py`, `runs.py`, `workflow.py`,
`tools/run_once.py`, `tests/web_helpers.py` and `tests/test_web_turn04b.py`. Write the tests first.

**1. Comparison page**, `GET /compare/{id}/{id}`
- It takes one run of version 1 and one of version 2, in either order, and always shows version 1 on the left. Two runs of one version are refused with a sentence. A run that still works is refused with a sentence and a link to it. An unknown run gives the page "no longer knows this run" with 404.
- One pure function outside `web/` decides whether two runs may be compared (CMP-2). It looks only at the two snapshots: sheet, approved events, profiles, prompts and call settings. If they differ, the page names every part that differs, in plain words, and shows no rulings.
- The page shows, for each judge, one row with two columns: verdict, principle and reasons of version 1, and the same of version 2. Below that the advocates in the same way. Each column names its version, and each role the model that played it. A failed or missing role says so in its place, and a run that is `failed` or `incomplete` is marked at the top of its column (CMP-4).
- It says nothing about agreement, change, difference, count or winner (CMP-5). One fixed sentence stands at the top: "One pair of hearings shows two answers. It does not prove that the models caused the difference, because one model can also answer differently twice."
- On a phone the two columns stand below each other, and each still names its version.

**2. How a reader gets there.** `POST /runs/{id}/other` now redirects to `/runs/{new}?with={old}`. The page of a finished run
shows "Compare the two hearings" only if `with` names a run that the app knows and that may be compared. Never look
for a partner by yourself: that would show a stranger's address (SEC-4). The example page links to `GET /example/compare`,
which compares the two saved files with the same function and the same template, if both exist.

**3. Your own verdict** (UI-6), on the page of a finished run, on the comparison and on the example page, after the rulings and before the record
- Heading "Your verdict". Two choices, JUSTIFIED and NOT JUSTIFIED, none chosen at the start, a text field "Your reason" with at most 2,000 characters, and a button "Keep it in this browser". Then a line says that it is kept, and a button removes it.
- It lives in `localStorage` under the address of the page and is sent nowhere: no `<form>` with an action, no `fetch`. A sentence says so. It is never compared with the judges. If the browser refuses storage, a sentence says that it could not be kept. Without JavaScript the section says that it needs it.
- Text goes into the page with `textContent` or `value` only.

**4. Argument-order test**, `tools/order_test.py --run <run file> --out <file>`
- It reads the file of a complete run. For each of the 3 judges it makes 2 new calls with the 4 saved arguments: once in the order of the run, once reversed. The input comes from the snapshot in the file, never from today's prompts or profiles, with the model and settings of the snapshot.
- `prompts.py` may get one optional parameter for the order. The app itself never uses it, and a test shows that the app's requests are unchanged.
- At most 3 calls at a time. An answer that is not valid is tried once more, like in the app. A judge without a valid answer is written down as failed. Before it starts, it checks the credit with the app's minimum.
- The output file keeps, for each judge, the official verdict from the run and the full answer of both new calls, with cost and time. The screen shows one line per judge: official, same order, reversed. It prints no count and no conclusion.

**5. Small things**
- A hearing now usually takes less than a minute. The sentence for a working run says "usually about a minute, at most 10".
- The row of seals shows Jon Snow and Tyrion Lannister together, then Daenerys Targaryen and Grey Worm, then the judges, with small labels "Defence", "Prosecution" and "Judges". Sides come from the settings.
- The cost in the record is shown in dollars with 4 decimals, such as `$0.0181`. Unknown stays "unknown".

Keep the look and all rules of `turn-04b.md`: no inline style or script, no other site, contrast,
360 pixels, keyboard, less movement. Do not edit `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or
`config/`. No network and no `.env`. Never weaken a test. List every test that you changed, and why.

The computer has 8 GB of memory: run one command at a time, start no server or watcher, and do not run tests in
parallel. Every model call counts against a daily limit, so read several files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
built, every assumption, and what you did not check. Do not run git commands that change anything.
