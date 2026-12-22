# The Tribunal

Submit a charge sheet about a hard decision. Four advocates argue it, two for each side.
Three judges with different principles then rule alone. You see all three verdicts with
their reasons, and you decide.

First case: was Jon Snow justified in killing Daenerys Targaryen?

**Status, 22 December 2026:** specified. No code yet; build turn 1 is next.

## Seven roles, seven models

Each role runs on its own language model through [OpenRouter](https://openrouter.ai), with
a separate backup. The list is in [config/roles.toml](config/roles.toml).

## Find your way

| Look here | For |
|---|---|
| [specs/framing.md](specs/framing.md) | The problem and what "done" means |
| [specs/specification.md](specs/specification.md) | Numbered success criteria and architecture |
| [specs/decisions.md](specs/decisions.md) | What was decided, by whom and why |
| [AGENTS.md](AGENTS.md) | Context file for the coding agent |
| [audit/](audit/) | What happened in each turn, and how it was checked |
| [LESSONS.md](LESSONS.md) | Rules learned from mistakes |
| [PROGRESS.md](PROGRESS.md) | Done and still to do |
| [cases/](cases/) | The charge sheet and 7 profiles |
