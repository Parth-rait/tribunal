# Prompt for turn 4: the pages

Read `AGENTS.md`, `LESSONS.md`, `specs/specification.md` (sections 3, 6 and 7),
`specs/architecture.md` (sections 6 and 7), `content/story.md` and `src/`.

**Build** the web app in `src/tribunal/web/`, with `fastapi`, `uvicorn`, `jinja2` and
`python-multipart` as new runtime packages. Pages are made on the server. Plain CSS and one
small JavaScript file, no framework, no build step, nothing loaded from another site.

1. **Addresses** as in section 7 of the architecture, without the ones marked *(later)*. The app is created by a function that receives settings and client, so that tests can pass fakes. The command is `uv run --env-file .env uvicorn tribunal.web.app:create_app --factory`.
2. **Start page:** the question first, then the story from `content/story.md`, the sheet with its facts numbered and foldable, editable as JSON, then the choice of version with one sentence each, and the start button. The start token is in the form. A refused sheet comes back with the message and with what the visitor typed. The page says that anyone with the address can read a run, that private information does not belong here, and that the site may need a minute to wake (SEC-4).
3. **Run page, working:** all 7 roles from the first moment, each with its state and when it last changed. It asks for its state every 3 seconds and works again after a reload (FAIL-7, UI-3). Without JavaScript it reloads by itself.
4. **Run page, finished:** first the 3 judges side by side with equal weight, then the 4 advocates in pairs of sides, then the record: models, companies, seconds, tokens, cost, with "unknown" where nothing is known, and the file to download. Each evidence number opens the text of that fact (UI-5). A kind that is not `fact` is labelled, and a prediction shows its assumption.
5. **Failures:** a failed role says in plain words what happened, in its own place, and looks different from a verdict (UI-4). Every reason why a run cannot start is a `StartRefused` with a sentence: show that sentence unchanged, with a link to the example (LIM-6). A run the app no longer knows gets a page that says so.
6. **After the rulings:** a button that runs the same saved sheet in the other version.
7. `GET /example` reads `examples/version-1.json` and `examples/version-2.json` and shows them with the same templates as a run. If they do not exist yet, it says so.
8. **Nowhere** a count, a majority, a summary or a comparison of verdicts, also not in a title, a colour scale or an `aria-label` (FAIL-5, CMP-5).

**Look.** A hearing after the fire: ash, stone and one ember accent. Dark, calm, much space, a
serif face for the voices and a plain face for labels, from fonts every computer has. The two
verdicts have the same weight and neither is green or red. Defence and prosecution differ by
label and position, not by "good" and "bad" colours. It must work on a phone 360 pixels wide
(judges one below the other), with the keyboard alone, with visible focus, with a contrast of at
least 4.5 to 1, and without movement for people who ask for less.

**Safety.** All text from visitors and models is escaped by the templates. Never `|safe` on it,
never `innerHTML`. Set a content security policy that allows only this site, without
`unsafe-inline`. Refuse a request body above 100 KB before reading it whole.

Names and sides come from the roles in the settings, models and everything else from the run itself,
so that a saved file is shown as it was. A run needs one app process: say so in a comment beside the command.

**Tests:** UI-1 to UI-5, UI-7, UI-8, VER-4, SEC-1, SEC-4, FAIL-4, FAIL-5, FAIL-7, LIM-4, LIM-6, with fake
clients. Include an argument that contains `<script>`, and a run in each end state.

**Do not edit** `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or `config/`. If one of
them seems wrong, stop and say so. Do not use the real network or `.env`.

The computer has 8 GB of memory: run one command at a time, start no server or watcher that
keeps running, and do not run tests in parallel. Every model call counts against a daily
limit, so read several files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
built, which test covers which criterion, every assumption, and what you did not check. Do
not run git commands that change anything.
