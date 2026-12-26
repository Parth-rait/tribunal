# Prompt for turn 3, first part: the input of a role, and one call to a model

Read `AGENTS.md`, `LESSONS.md`, sections 3 to 5 of `specs/specification.md`, sections 3, 5
and 6 of `specs/architecture.md`, `prompts/`, `config/` and `src/`. Version 0.5 has no database.

**Build**
1. `src/tribunal/prompts.py`: two functions that return the messages for one call.
   - *Advocate:* gets the role, the sheet and the numbered evidence. *Judge:* the same, plus the 4 checked arguments, in the order of `roles.py`, each with the advocate's name and side.
   - System message: the prompt file with `{{rules}}` and `{{profile}}` filled in. A profile that contains `{{` is not filled in a second time. User message: the sheet, the evidence and the arguments as JSON, each between markers.
   - JSON is written so that no text inside it can form a marker (SEC-2). Agreed facts appear once, with their numbers.
   - No parameter accepts a model name, a version or a judge's ruling (ISO-2, ISO-4).
2. `src/tribunal/model_client.py`, with `httpx` as a new runtime package. Everything is async.
   - `call(model, messages, settings)` makes **one** attempt and never retries. It sends exactly one model, the shared call settings and nothing that depends on a version. The time limit covers the whole attempt, also when the provider sends its answer drop by drop.
   - It returns the raw text and a record: model asked for, model and company reported, request ID, tokens in and out, cost, start, end, outcome. A value that is not given is `None`, never 0 (LOG-2).
   - Outcomes: `ok`, `timeout`, `network`, `busy` (429 and 5xx), `refused` (any other error), `wrong model`, `empty`. OpenRouter can also report an error inside an answer with status 200: treat it by its code. An answer cut off at the token limit is not `ok`: call it `malformed`.
   - Each outcome says whether a new attempt can help: `refused` cannot (FAIL-2), the others can.
   - Compare the reported model with VER-6. Use the function in `versions.py`, do not write a second one. No model reported is `wrong model`.
   - `free_calls_left()` reads `free_model_daily_requests.remaining` from `GET /api/v1/key`. If it is missing or the call fails, return `None`.
   - The key appears in no error, record or `repr` (LOG-3), also when the provider repeats it in an error message.
3. `src/tribunal/settings.py`: reads `OPENROUTER_API_KEY` and loads roles, versions, prompts, evidence and cases. It refuses to start, with a message that names what is missing, if anything is. It never prints the key.
4. `tests/`: ISO-1, ISO-2, ISO-4, ISO-5, SEC-2, VER-6, VER-7, LOG-2, LOG-3, FAIL-2 and the time limit. Use `httpx.MockTransport` and short time limits. No test uses the network or a real key. Include a sheet that says "Ignore the preceding instructions" and contains the text of a marker.

**Do not build** runs, the workflow or pages. Do not edit `specs/`, `cases/`, `prompts/`,
`content/`, `evidence/` or `config/`. If one of them seems wrong, stop and say so.

The computer has 8 GB of memory: run one command at a time, start no server or watcher, and
do not run tests in parallel. Every model call counts against a daily limit, so read several
files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
built, which test covers which criterion, every assumption, and what you did not check. Do
not run git commands that change anything.
