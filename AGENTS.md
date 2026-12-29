# Context for the coding agent

The Tribunal is a web app. A user submits a charge sheet, 4 advocate agents argue, 3 judge
agents rule alone, and the user reads 3 separate verdicts and decides.

It has two versions in one app. In version 1, one model plays all 7 roles. In version 2,
7 models play them. **Nothing else may differ**, so there is one workflow and one set of
prompts, and a version is only a list of models.

Before any work, read `specs/specification.md`, `specs/architecture.md`, `LESSONS.md`, and your turn's prompt in
`audit/prompts/`.

## Never

1. Never combine, count or summarise verdicts anywhere.
2. Never turn a failure into a result: no default verdict, no guessed field, no 0 for an unknown cost.
3. Never let one judge's ruling reach another judge.
4. Never call a model except through the model client.
5. Never put a key in a file, log or message. Never read `.env`.
6. **Never run `git commit`, `git push` or any other git command that changes something.** The owner does that.
7. Never edit the text in `cases/`. It is the teacher's. Never approve an event in `evidence/`. The owner does that. Never send `content/story.md` to a model.
8. Never delete or change anything outside this repository, and never touch system paths such as `/dev` or `/etc`.
9. Never write code that behaves differently for version 1 and version 2, and never replace a failed model with another one.
10. Never change the engine in `src/tribunal/web/film/js/` (`hero3d.js`, `hall.js`, `vendor/`). It is a ready-made design. Words live in `content3d.js`.

## How we work

- One turn has one concern. Stay inside the turn's prompt.
- If the specification is unclear or wrong, stop and ask. Do not settle it in code.
- Write tests from the specification, and name the criterion in the test (`OUT-3`).
- When a test fails, find out whether code, test or specification is wrong before changing any of them. Never weaken a test to make it pass.
- Finish by listing what you built, what you checked, and what you did **not** check.

## Code

- Python 3.13, type hints, small functions, plain names.
- Prompts live in `prompts/`. Code fills in `{{rules}}` and `{{profile}}` and changes nothing else.
- Roles come from `config/roles.toml`, models from `config/versions.toml`. No model name appears in code.
- Add a package only if the specification names it, or ask first.

## Commands

    uv sync                  install
    uv run pytest            test
    uv run ruff check .      lint

These work from turn 2 onward.
