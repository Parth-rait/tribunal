# Context for the coding agent

The Tribunal is a web app. A user submits a charge sheet, 4 advocate agents argue, 3 judge
agents rule alone, and the user reads 3 separate verdicts and decides. Each of the 7 roles
runs on a different language model.

Before any work, read `specs/specification.md`, `LESSONS.md`, and your turn's prompt in
`audit/prompts/`.

## Never

1. Never combine, count or summarise verdicts anywhere.
2. Never turn a failure into a result: no default verdict, no guessed field, no 0 for an unknown cost.
3. Never let one judge's ruling reach another judge.
4. Never call a model except through the model client.
5. Never put a key in a file, log or message. Never read `.env`.
6. **Never run `git commit`, `git push` or any other git command that changes something.** The owner does that.
7. Never edit the text in `cases/`. It is the teacher's.

## How we work

- One turn has one concern. Stay inside the turn's prompt.
- If the specification is unclear or wrong, stop and ask. Do not settle it in code.
- Write tests from the specification, and name the criterion in the test (`OUT-3`).
- When a test fails, find out whether code, test or specification is wrong before changing any of them. Never weaken a test to make it pass.
- Finish by listing what you built, what you checked, and what you did **not** check.

## Code

- Python 3.13, type hints, small functions, plain names.
- Models and roles come from `config/roles.toml`. No model name appears in code.
- Add a package only if the specification names it, or ask first.

## Commands

    uv sync                  install
    uv run pytest            test
    uv run ruff check .      lint

These work from build turn 1 onward.
