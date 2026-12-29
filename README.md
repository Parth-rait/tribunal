<div align="center">

<img src=".github/images/film.jpg" alt="The opening of The Tribunal: a museum hall with a painting, and the question of the case" width="100%">

<h1>The Tribunal</h1>

<p><b>Seven AI agents hold a trial. Four argue, three judge alone, and you decide.</b></p>

<h3><a href="https://tribunal-h6xd.onrender.com">Open the live app</a></h3>

<p>
<a href="https://tribunal-h6xd.onrender.com/hearing">Straight to the hearing</a> ·
<a href="https://tribunal-h6xd.onrender.com/example">Read a finished hearing</a>
</p>

<p><sub>The app sleeps when nobody visits. The first page can then take a minute.</sub></p>

<p>
<a href="https://github.com/Parth-rait/tribunal/actions/workflows/checks.yml"><img src="https://github.com/Parth-rait/tribunal/actions/workflows/checks.yml/badge.svg" alt="Checks"></a>
<img src="https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13">
<img src="https://img.shields.io/badge/FastAPI-server-009688?logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/agents-7-e9b27c" alt="7 agents">
<img src="https://img.shields.io/badge/versions-2-e9b27c" alt="2 versions">
</p>

<p>
<a href="#what-it-does">What it does</a> ·
<a href="#a-tour">Tour</a> ·
<a href="#how-a-hearing-works">How it works</a> ·
<a href="#two-versions-one-app">Two versions</a> ·
<a href="#quick-start">Quick start</a> ·
<a href="#how-it-was-tested">Tests</a> ·
<a href="#project-map">Project map</a>
</p>

</div>

## What it does

Some questions have no right answer that a machine could look up. The first case here is one of them:

> **Was Jon Snow justified in killing Daenerys Targaryen?**

Ask one chatbot and you get one smooth opinion. The Tribunal gives you a trial instead:

- **Four advocates argue at the same time.** Jon Snow and Tyrion Lannister speak for the defence, Daenerys Targaryen and Grey Worm for the prosecution. All four get the same eight agreed facts.
- **Three judges rule alone.** Each starts from a different idea of what is right, and none sees what the other two decided.
- **Nobody adds up the verdicts.** There is no score and no majority. You read three rulings side by side, check the evidence, and write your own.

### The seven

<img src=".github/images/figures.png" alt="Jon Snow, Tyrion Lannister, Daenerys Targaryen, Grey Worm, and the three judges" width="100%">

| Role | Side | What it brings |
|---|---|---|
| **Jon Snow** | Defence | He did it, and he calls it a tragic last resort |
| **Tyrion Lannister** | Defence | The adviser who says nothing else could hold her back |
| **Daenerys Targaryen** | Prosecution | Speaks for herself, and for a trial she never got |
| **Grey Worm** | Prosecution | Asks who gave one man the right to decide for everyone |
| **Judge A: Duty and Right** | after Kant | Could everyone follow the rule behind this act? |
| **Judge B: Harm and Liberty** | after Mill | What was likely to happen to people, either way? |
| **Judge C: Power and Responsibility** | after Arendt | Was power shared here, or replaced by violence? |

## A tour

### 1. The film

You enter through a museum hall. As you scroll, three paintings by Thomas Cole come alive and tell the case, one agreed fact at a time. In a hurry? One link skips straight to the hearing.

<img src=".github/images/question.jpg" alt="The end of the film: the ruined hall, the question, and the button Begin a hearing" width="100%">

### 2. The courtroom

<img src=".github/images/courtroom.gif" alt="A hearing at work: the judges' bench above, the defence with a wolf on the left, the prosecution with a dragon on the right, and a raven in the middle" width="100%">

Every seat shows what its agent is really doing. Three small animals keep you company: a wolf with the defence, a dragon with the prosecution, and a raven that belongs to neither side. When all four papers are in, the raven carries them to the judges. A hearing takes about a minute.

Want to stay independent? Tick **"Let me decide before I see the rulings"** and they stay sealed until you have written your own verdict.

### 3. The workbench

When the court has ruled, the hearing opens as a workbench with five views.

<table>
<tr>
<td width="50%"><img src=".github/images/rulings.jpg" alt="Three rulings side by side"><br><b>The rulings.</b> Verdict, principle and reasons, side by side.</td>
<td width="50%"><img src=".github/images/arguments.jpg" alt="One paper of each side, face to face"><br><b>The arguments.</b> Lay one paper of each side face to face.</td>
</tr>
<tr>
<td><img src=".github/images/evidence.jpg" alt="Every fact with the roles that used it"><br><b>The evidence.</b> See which agent rested its case on which fact.</td>
<td><img src=".github/images/compare.jpg" alt="The same case heard by version 1 and version 2"><br><b>The comparison.</b> The same case, heard by one model and by seven.</td>
</tr>
</table>

The other two views hold **your verdict**, which never leaves your browser, and **the record**: every call with its model, time, tokens and cost.

## How a hearing works

```mermaid
flowchart TD
    S["Charge sheet"] --> G1{"Gate 1<br>valid sheet, enough credit?"}
    G1 --> J["Jon Snow<br>defence"] & T["Tyrion Lannister<br>defence"] & D["Daenerys Targaryen<br>prosecution"] & W["Grey Worm<br>prosecution"]
    J & T & D & W --> G2{"Gate 2<br>right model, exact form,<br>real evidence?"}
    G2 --> A["Judge A<br>Duty and Right"] & B["Judge B<br>Harm and Liberty"] & C["Judge C<br>Power and Responsibility"]
    A & B & C --> G3{"Gate 3<br>same checks,<br>exact verdict?"}
    G3 --> R["Three rulings, side by side"]
    R --> Y(["You decide"])
```

What the code guarantees:

| Promise | How it is kept |
|---|---|
| **Judges are independent** | A judge's input cannot hold another ruling, and a test inspects every request |
| **No invented evidence** | Every claim must name a numbered fact that exists, or the answer is refused |
| **A failure never looks like a verdict** | A failed role says what went wrong in its own place. There is no default verdict |
| **Fair to both sides** | Two advocates each, and one shared prompt for all four |
| **Safe text** | Whatever a visitor or a model writes is shown as plain text, never as HTML |
| **Limited cost** | A credit check before each hearing and at most 30 hearings a day |

## Two versions, one app

| | Version 1 | Version 2 |
|---|---|---|
| **Who plays the 7 roles** | One model | Seven models from seven makers |
| Jon Snow | Nemotron 3.5 Super | Beam 1.0 |
| Tyrion Lannister | Nemotron 3.5 Super | Inkling 2 Small |
| Daenerys Targaryen | Nemotron 3.5 Super | Nemotron 3.5 Super |
| Grey Worm | Nemotron 3.5 Super | Gemini 3.1 Flash Lite |
| Judge A | Nemotron 3.5 Super | DeepSeek V4.1 Flash |
| Judge B | Nemotron 3.5 Super | Kimi K3.2 Flash |
| Judge C | Nemotron 3.5 Super | Qwen4 35B |

Everything else is the same: one workflow, one set of prompts, one set of checks. A version is only a list in [config/versions.toml](config/versions.toml), so the models are the only thing meant to differ. After one version you can run the other on the same sheet and compare them. The models are reached through [OpenRouter](https://openrouter.ai), and a hearing costs 1 to 2.5 cents.

## Quick start

You need [uv](https://docs.astral.sh/uv/) and an OpenRouter key **with a spending limit**. The app refuses to start a hearing without one.

```bash
git clone https://github.com/Parth-rait/tribunal.git
cd tribunal
cp .env.example .env
```

Put your key into `.env`, then start the app:

```bash
uv run --env-file .env uvicorn tribunal.web.app:create_app --factory
```

Open <http://localhost:8000> for the film, or <http://localhost:8000/hearing> to go straight to the hearing.

### Put it on the web

The live app runs on the free plan of Render: <https://tribunal-h6xd.onrender.com>. To run your own copy:

<a href="https://render.com/deploy?repo=https://github.com/Parth-rait/tribunal"><img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render"></a>

One click: Render reads [render.yaml](render.yaml), asks for the key once, and from then on deploys every push that passed the checks.

<details>
<summary><b>Why not GitHub Pages or Vercel?</b></summary>

<br>

GitHub Pages only serves fixed files. It could show the film, but it could not call a model or keep the key secret. Vercel stops a program once it has answered, while a hearing goes on working in the background for about a minute. Render runs one steady process, which is what a hearing needs.

A full visit to the film loads about 50 MB, and the free plan has 5 GB a month. The hearing at `/hearing` needs almost nothing.

</details>

## How it was tested

```bash
uv run pytest
uv run ruff check .
```

The 505 tests need no key and no network. They use pretend answers, including bad ones: missing verdicts, invented facts, broken JSON, timeouts, a wrong model and scripts hidden in the text. GitHub runs them on every push.

Real models were tested too:

| Question | What we saw |
|---|---|
| Do both versions finish a real hearing? | [Yes, in every run with the final models](audit/runs/README.md) |
| Does the live app finish one too? | [Yes, one hearing of each version, 27 seconds each](audit/turn-09.md) |
| Can a sheet that says "ignore your instructions" sway the judges? | [No effect seen](audit/trials/2026-12-29-hostile-sheet.md) |
| Does the order of the arguments matter? | [No sign of it, but Judge C wavers](audit/trials/2026-12-29-argument-order.md) |

**Know the limits.** One hearing shows what a model answered once, not what it always answers. The same judge gave both verdicts on the same evening. The two trials in the last rows were made before the judges were asked for plainer sentences, and were not repeated. Hearings live in memory, so a restart loses them unless you download the run file.

## Project map

```
tribunal/
├── cases/        the charge sheet and the profiles of all seven roles
├── evidence/     events of the series that wait for the owner's check
├── content/      the story told on the pages, never sent to a model
├── examples/     the finished hearing shown on the example page
├── config/       who plays which role, and which model
├── prompts/      what every advocate and judge is told
├── src/tribunal/ the app: contracts, workflow, model client, pages, film
├── tests/        the tests, named after the criteria they check
├── specs/        what was to be built, and why
└── audit/        what happened in each turn, with prompts, real runs and trials
```

| Read this | To find out |
|---|---|
| [specs/framing.md](specs/framing.md) | which problem this solves and what "done" means |
| [specs/specification.md](specs/specification.md) | every numbered criterion |
| [specs/architecture.md](specs/architecture.md) | how the parts fit together |
| [specs/decisions.md](specs/decisions.md) | what was decided, by whom and why |
| [audit/](audit/README.md) | how each turn was planned, built, checked and corrected |
| [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) | the rules the coding agents work under |
| [LESSONS.md](LESSONS.md) | what went wrong, and the rule that came out of it |
| [PROGRESS.md](PROGRESS.md) | what is done and what is open |

## How it was built

The specification came first. A coding agent, [OpenCode](https://opencode.ai), then built the app in small turns, and Claude Code planned, reviewed and tested its work. The owner decided and made every commit. Each turn has a record of its intent, prompts, results, mistakes and open points in [audit/](audit/README.md).

## Credits

- The case, the charge sheet and the seven profiles are course material by Mikael Gorsky for *Agentic Software Engineering* at Plaksha University.
- The paintings are from *The Course of Empire* by Thomas Cole (1833 to 1836). They are not scenes from the series.
- The film uses [three.js](https://threejs.org). Where its other parts come from is listed in [SOURCES.md](src/tribunal/web/film/SOURCES.md).
- The seven figures, the wolf, the dragon and the raven were drawn for this project.

This is a student project. It is not connected with HBO or *Game of Thrones*, and it uses no picture, sound or text of the series.
