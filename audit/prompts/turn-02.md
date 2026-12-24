# Prompt for turn 2: contracts, roles, versions and cases

Read `AGENTS.md`, `LESSONS.md`, `specs/specification.md` and `specs/architecture.md` first.

**Build**
1. `pyproject.toml` for Python 3.13: Pydantic as the only runtime package, pytest and ruff for development. Lock versions with `uv lock`.
2. `src/tribunal/contracts.py`: the charge sheet with its limits (IN-1, IN-3, IN-4), the advocate's argument and the judge's ruling exactly as in section 4 of the specification, plus one function that turns a model's raw text into a checked object or raises an error that says what was wrong. It is given the evidence numbers that were in the input, so that it can refuse any other (OUT-5). Python's JSON reader keeps the last of two equal fields without a warning: refuse repeated fields (OUT-4).
3. `src/tribunal/roles.py`: load `config/roles.toml` and the profiles. Refuse a setup without exactly 2 defence advocates, 2 prosecution advocates and 3 judges, or with an empty profile. Keep the advocates' order alternating between the sides (ISO-5).
4. `src/tribunal/versions.py`: load `config/versions.toml`. For a version, return a complete role-to-model list and the shared call settings. Refuse version 1 if it names models per role, and version 2 if a role is missing, unknown or shares a model with another (VER-2 explains variants).
5. `src/tribunal/evidence.py`: number the agreed facts F1, F2 and so on, and load the events of `evidence/TRB-JS-001.toml` that have `approved = true`. An event without the field, or with a number used twice, is an error. No approved event at all is allowed.
6. `src/tribunal/cases.py`: hold a fixed list of the available cases, load a sheet, and refuse any other case ID. A case ID never becomes part of a path (SEC-5).
7. `tests/`: cover IN-1 to IN-4, VER-1, VER-2, VER-5 and OUT-1 to OUT-6. Name the criterion in each test. Include every bad answer in section 5 of the specification, except the timeout, the wrong model and the display of HTML, which belong to later turns.
8. `.githooks/pre-commit`: refuse a staged `.env` file or anything that looks like an API key, then run ruff and pytest. `.github/workflows/checks.yml`: the same checks on every push.

**Do not build** the prompt builder, model client, store, workflow or any page. Do not call
any model from the code you write. Do not edit `specs/`, `cases/`, `prompts/`, `content/`,
`evidence/` or `config/`. If one of them seems wrong, stop and say so.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass.

**Then report** what you built, which test covers which criterion, every assumption you
made, and what you did not check. Do not run git commands that change anything.
