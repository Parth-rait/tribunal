# Prompt for turn 2, second run: finish and correct

The first run stopped at the free usage limit, before it ran any test. Its code was then
tested by hand. Read `AGENTS.md`, `audit/prompts/turn-02.md`, sections 3 to 5 of
`specs/specification.md`, and decisions D28 to D30 in `specs/decisions.md`. Then read `src/`
and `tests/`. Do not rewrite what works.

For each fault, first write a test that fails, then correct the code.

**Faults in the code**
1. `contracts.py`: an answer without the `assumption` field is accepted. The field must always be there, as text or `null` (OUT-4).
2. `contracts.py`: 100,000 nested brackets crash with `RecursionError`, for answers and for sheets. Refuse them with the usual error.
3. `contracts.py`: a sheet given as text that holds half a character pair (`"\ud800"`) crashes with `UnicodeEncodeError`. Refuse it with `SheetError`.
4. `contracts.py`: refuse the character U+0000 in any text of a sheet or an answer (D28).
5. `contracts.py`: the limit of 4,000 characters is applied to answers. It belongs to the sheet only (IN-4, D29).
6. `versions.py`: `x:nitro`, `x:thinking` and `X:free` count as models other than `x`. Any ending after a colon is a variant, and capitals make no difference (VER-2). Refuse a name with spaces around it.
7. `versions.py`: a name starting with `openrouter/` is an automatic router. Refuse it in both versions (VER-6).
8. `versions.py`: `attempts = 9`, `attempts = 0`, `temperature = nan` and `temperature = -4` are accepted. Attempts must be 2 (FAIL-1), the temperature a finite number from 0 to 2, and the other numbers above 0 (D30).
9. `evidence.py`: a misspelt `[[events]]` is read as "no events". Refuse unknown sections, and unknown fields of an event.

**Faults in the tests**
10. `test_evidence_event_with_non_boolean_approved_is_an_error` writes `approved = true` without quotes, so it tests nothing.
11. `test_iso_5_advocates_are_in_alternating_order` compares lists of different lengths with `strict=True`.
12. `test_roles_wrong_prosecution_count_is_refused`: 3 defence and 1 prosecution is wrong on both sides. Let the error name both counts.

**Not built yet**
13. Step 8 of the first prompt: `.githooks/pre-commit` and `.github/workflows/checks.yml`. Do not switch the hook on: the owner does that. The workflow installs with `uv sync --locked`, needs no secret, and may only read the repository.
14. The 3 errors of `uv run ruff check .`.

The computer has 8 GB of memory: run one command at a time, start no server or watcher, and
do not run tests in parallel. Every model call counts against a daily limit, so read several
files at once where you can.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Then report what you
changed, every assumption, and what you did not check. Do not run git commands that change anything.
