# Prompt for build turn 1: contracts, roles and models

Read `AGENTS.md`, `LESSONS.md` and `specs/specification.md` first.

**Build**
1. `pyproject.toml` for Python 3.13: Pydantic as the only runtime package, pytest and ruff for development. Pin versions with `uv lock`.
2. `src/tribunal/contracts.py`: the charge sheet, the advocate's argument and the judge's ruling, plus one function that turns a model's raw text into a checked object or raises an error that says what was wrong. Accept a JSON object, alone or inside a single code fence. Refuse everything else.
3. `src/tribunal/roles.py`: load `config/roles.toml` and the profile files. Refuse a setup that breaks MOD-1 or MOD-2, or that does not have 2 defence advocates, 2 prosecution advocates and 3 judges.
4. `src/tribunal/cases.py`: load a charge sheet, and refuse a case ID that has no folder. Treat the case ID as untrusted, so that it cannot reach files outside `cases/`.
5. `tests/`: cover IN-1 to IN-3, MOD-1 to MOD-3 and OUT-1 to OUT-4. Name the criterion in each test. Include every bad answer listed in section 4 of the specification, except the timeout, which belongs to turn 2.
6. `.githooks/pre-commit`: refuse a staged `.env` file or anything that looks like an API key, then run ruff and pytest.

**Do not build** the model client, the workflow, the database or any page. Make no network
calls to models.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass.

**Then report** what you built, which test covers which criterion, every assumption you
made, and what you did not check. Do not run git commands that change anything.
