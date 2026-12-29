# Prompt for turn 5: credit instead of free calls, and a thinking setting

Free models were not dependable ([second trial](../trials/2026-12-27-free-models.md)), so the app now uses
cheap paid ones. Read `AGENTS.md`, sections 3 and 7 of `specs/specification.md` (version 0.6), `LESSONS.md`,
`src/tribunal/versions.py`, `model_client.py`, `workflow.py`, `runs.py`, `web/app.py`, `web/views.py` and their
tests. Write the tests first.

**Build**
1. **A thinking setting.** `[call]` in `config/versions.toml` gets one more required field, `reasoning_effort`, with the value `low`, `medium` or `high`. Anything else, or nothing, stops the app at start. Every request sends it as `"reasoning": {"effort": <value>}`. It is the same for all roles and both versions, and VER-3 must cover it. The run file keeps it with the other call settings. The owner has already added the field to the config file.
2. **Credit (LIM-1).** Replace `free_calls_left` in the model client with `credit_left`, which returns the dollars left on the key as a float, or `None`. It asks `GET {base}/key`. The answer looks like `{"data": {"limit": 5, "limit_remaining": 4.6, "usage": 0.4}}`. A missing or `null` `limit_remaining`, a truth value, text, a value that is not finite, a wrong status or any error gives `None`. A negative number gives 0.0. The key appears nowhere.
3. **Gate 1.** Replace the check of free calls. The minimum is 0.25 dollars, one named constant, and can be passed to `Workflow` for tests. With `None`, no run starts: "The app could not check how much credit is left, so no run was started. Please try again in a few minutes, or read the saved example." Below the minimum: "The credit for new hearings is used up, so no run was started. You can still read the saved example." Never show the amount. Rename the two classes of refusal to match.
4. **Runs of a day (LIM-7).** At most 30 runs start in any 24 hours, one named constant that can be passed for tests. Count only runs that really started, with the clock that the workflow already receives. A repeated start token returns the old run and does not count. Over the limit: "The 30 hearings of the last 24 hours are used up. Please come back later, or read the saved example." The number comes from the constant.
5. Remove every text and comment about free calls and 05:30 from `src/`.
6. A refusal links to the saved example only once.

Change the tests that describe free calls to describe credit. Never weaken a test. List every
test that you changed, and why.

Do not edit `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or `config/`. No network and
no `.env`. The computer has 8 GB of memory: run one command at a time, start no server or watcher, and do not run tests in
parallel. Every model call counts against a daily limit, so read several files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
built, every assumption, and what you did not check. Do not run git commands that change anything.
