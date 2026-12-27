# Prompt for turn 3, second part: a whole run

Read `AGENTS.md`, `LESSONS.md`, `specs/specification.md`, `specs/architecture.md` and `src/`.

**Build**
0. `src/tribunal/model_client.py`: add to the record the HTTP status or the error code inside the answer, the `Retry-After` in seconds if given, and for a failed call the provider's own error text (`error.message`, and `error.metadata.raw` if it is text), at most 300 characters, without the key. A value that is not given is `None`. Add tests.
1. `src/tribunal/runs.py`: one run and its record, in memory (architecture, section 6).
   - A run holds: random ID that cannot be guessed, version number, state, snapshot (LOG-4), the 7 roles with state, checked answer or reason for failure, last change, and every attempt. An attempt is entered before it is sent (LOG-1).
   - `to_dict()` and `from_dict()`: the whole run as JSON and back, with nothing lost. The file never holds the key.
   - Cost and tokens of a run are sums over its attempts, and `None` if one of them is unknown.
   - A register keeps the last 20 runs, allows one working run at a time, and returns the same run when the same start token comes twice (LIM-3, LIM-4). Two starts at the same moment give one run.
2. `src/tribunal/workflow.py`
   - `start(...)`: checks the sheet, the case and the version, that no run is working, and that at least 49 free calls are left (LIM-1). Every refusal has its own error type and a sentence for the reader. Nothing is sent before all checks pass.
   - Running: 4 advocates at the same time; then, only if all 4 are done, 3 judges at the same time (ISO-3). Each role has 2 attempts with the same model and the same messages (FAIL-1), and none after `refused` (FAIL-2). `busy` does not use up an attempt: wait 5, 10, 20, 30 and 45 seconds, or longer if `Retry-After` asks for it, at most 60, plus up to 3 random seconds, and ask again, at most 5 times per role. After that the role fails as busy. Waiting never goes past the end of the run.
   - A malformed answer is an attempt with that outcome, and its first 2,000 characters are kept. The model is not told what was wrong, because the input must stay the same.
   - States as in FAIL-3, FAIL-4 and FAIL-6. The whole run stops after 10 minutes. A crash ends the run as `failed` and is logged without the key.
   - The workflow receives a role-to-model list. It never asks which version it runs.
   - Each attempt is also one line in the app's log, without any text from models or the key.
3. `tools/run_once.py`: for the owner. `uv run --env-file .env python tools/run_once.py --version 1 --out run.json`, with an optional `--sheet other.json`. It runs the same workflow as the app, prints the state of each role as it changes, writes the file, and ends with a table: role, model, outcome of each attempt, seconds, tokens. It never prints the key.
4. `tests/`: ISO-1 to ISO-5, FAIL-1 to FAIL-7, LOG-1, LOG-2, LOG-4, LIM-1, LIM-3, LIM-4, VER-1, VER-3. All with fake answers through `httpx.MockTransport`. For VER-3, record the complete HTTP requests of a version 1 run and a version 2 run with the same fake answers, remove the model name, and compare everything else, headers included. Waiting times and time limits are parameters, so that no test really waits.

**Do not build** pages. Do not edit `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or
`config/`. If one of them seems wrong, stop and say so. Do not use the real network or `.env`.

The computer has 8 GB of memory: run one command at a time, start no server or watcher that
keeps running, and do not run tests in parallel. Every model call counts against a daily
limit, so read several files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
built, which test covers which criterion, every assumption, and what you did not check. Do
not run git commands that change anything.
