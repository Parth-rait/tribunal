# The Tribunal

Submit a charge sheet about a hard decision. Four advocates argue it, two for each side.
Three judges with different principles then rule alone. You see all three verdicts with
their reasons, and you decide. You enter through a film that tells the case as you scroll.

First case: was Jon Snow justified in killing Daenerys Targaryen?

**Status, 29 December 2026:** both versions work and have held real hearings
([examples](audit/runs/README.md)). Still to come: the deployment.

## Two versions, one app

- **Version 1:** one language model plays all 7 roles.
- **Version 2:** 7 different models, one per role.

Everything else is the same. The models are listed in
[config/versions.toml](config/versions.toml) and reached through
[OpenRouter](https://openrouter.ai). A hearing takes about a minute and costs 1 to 2.5 cents.
The app checks the credit before each one and allows 30 a day.

## Find your way

| Look here | For |
|---|---|
| [specs/framing.md](specs/framing.md) | The problem and what "done" means |
| [specs/specification.md](specs/specification.md) | Numbered success criteria |
| [specs/architecture.md](specs/architecture.md) | Structure, data, pages and module rules |
| [specs/decisions.md](specs/decisions.md) | What was decided, by whom and why |
| [AGENTS.md](AGENTS.md) | Context file for the coding agent |
| [audit/](audit/) | What happened in each turn, and how it was checked |
| [audit/runs/](audit/runs/README.md) and [audit/trials/](audit/trials/) | Real hearings, and tests of models, tricks and argument order |
| [LESSONS.md](LESSONS.md) | Rules learned from mistakes |
| [PROGRESS.md](PROGRESS.md) | Done and still to do |
| [cases/](cases/) | The charge sheet and 7 profiles |
| [evidence/](evidence/TRB-JS-001.toml) | Events from the series that may be used, once approved |
| [prompts/](prompts/) | What every advocate and judge is told |
| [src/tribunal/](src/tribunal/) and [tests/](tests/) | The app and its tests |
| [content/story.md](content/story.md) | The story a visitor can read |
| [src/tribunal/web/film/](src/tribunal/web/film/SOURCES.md) | The film at the entrance, and where its parts come from. [Scene by scene](specs/architecture.md#the-film-scene-by-scene) |

## Run it

You need [uv](https://docs.astral.sh/uv/) and an OpenRouter key. Copy `.env.example` to `.env`, put the key in it, then:

```bash
uv run --env-file .env uvicorn tribunal.web.app:create_app --factory
```

Open http://localhost:8000. The tests need no key: `uv run pytest`.

**On the web.** [render.yaml](render.yaml) tells [Render](https://render.com) how to run the app: New, Blueprint, this repository. It asks for
the key once. A full visit to the film loads about 50 MB, and the free plan has 5 GB a month. The hearing at `/hearing` needs almost nothing. The key needs a spending limit, because the app refuses to start a hearing without one.
