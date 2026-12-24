# Architecture

24 December 2026. Serves [specification.md](specification.md) version 0.4.

## 1. The main idea

There is **one** Tribunal, not two programs. A version is a list saying which model plays
which role. The workflow receives that list and does not know which version it is running.

```
 config/versions.toml            config/roles.toml, cases/, evidence/, prompts/
   which model plays whom           who takes part, what they are told
            |                                    |
            v                                    v
     role -> model list  ------>  ONE workflow, ONE set of prompts
```

## 2. One run

```
 user: charge sheet + version
          |
   GATE 1  sheet valid? case known? no other run working? 14 calls left?
          |     one transaction: reserve the calls, save the run and its snapshot
          |
    +-----+----------+-----------+-----------+
 Jon Snow       Daenerys      Tyrion      Grey Worm      4 calls at the same time
    +-----+----------+-----------+-----------+
          |
   GATE 2  each answer: right model? exact form? evidence exists?
          |     all 4 passed, or the run stops here
          |
    +-----+-----+-----------+
 Judge A     Judge B     Judge C                         3 calls at the same time
    +-----+-----+-----------+
          |
   GATE 3  the same checks, plus an exact verdict
          |
   3 separate rulings, side by side ----> the user decides
```

## 3. Checks and balances

No single part is trusted alone.

| Risk | First check | Second check |
|---|---|---|
| A bad answer passes as a verdict | Contract in code | The page can only show an output marked `done` |
| A role invents evidence | Only numbered evidence counts, and the numbers must exist | The reader sees each fact beside the claim; the owner reads samples |
| One side is favoured | 2 advocates each, one prompt for all | Argument-order test |
| A judge follows another judge | Its input function cannot accept a ruling | A test inspects every request |
| The versions differ in more than models | One workflow | A test compares complete requests |
| Another model answers | One model per request | The reported name is compared |
| The free quota runs out | The app reserves calls | OpenRouter is asked what is left; the last runs need a code |
| A run hangs | Time limit per call | Time limit per run, and a sign of life every 15 seconds |

## 4. System, all on free plans

```
 browser <-> FastAPI on Render <-> OpenRouter (free models)
                    |
              Postgres on Neon
```

| Part | Free plan, read 24 Dec 2026 | What it means for the design |
|---|---|---|
| Render web service | Sleeps after 15 minutes without visitors, wakes in about a minute, **loses local files** | No SQLite file on the host. A run is limited to 10 minutes, less than the 15 |
| Neon Postgres | 1 GB per project, no monthly cost, sleeps when idle | Runs and the daily count survive restarts. The store checks a connection before using it, and connects again |
| Render deploys | The new copy starts before the old one stops | A starting copy must not touch a run that still gives signs of life |
| OpenRouter free models | 50 calls a day and 20 a minute below 10 credits bought | 3 worst-case runs a day, usually about 6. One run at a time. A saved example |
| GitHub Actions | Free for public repositories | The same checks run on every push |

Render's own free database is not used, because it expires after 30 days.

## 5. Files

```
config/roles.toml       who takes part
config/versions.toml    which model plays whom; shared call settings
prompts/                rules for all, form for advocates, form for judges
cases/TRB-JS-001/       the teacher's charge sheet and 7 profiles
evidence/               approved events from the series
examples/               the saved example, as files
content/story.md        the story a visitor reads; never sent to a model
src/tribunal/
  contracts.py          exact form of a sheet, an argument and a ruling
  roles.py              loads roles and profiles
  versions.py           loads versions; gives a role -> model list
  cases.py              the list of cases; checks a sheet
  prompts.py            builds the input for one advocate or one judge
  evidence.py           loads approved events; numbers all evidence
  snapshot.py           everything a run depended on, with a fingerprint per part
  store.py              all database work, including reserving calls
  model_client.py       all calls to OpenRouter; one attempt, logged
  workflow.py           order, retries, time limits, states
  compare.py            decides whether two runs may be compared
  settings.py           checks the environment and all config when the app starts
  web/                  pages, templates, styles
tools/                  for the owner: model trial, argument-order test, export of a run
tests/                  one file per module, plus whole-run tests
```

| Module | Must not |
|---|---|
| prompts | receive a model name, a version or a judge's ruling |
| model_client | retry, or choose a model |
| workflow | ask which version it is running |
| store | decide anything about retries or verdicts |
| web | call a model, or work out whether a run is finished |

**The app refuses to start** if a role, profile, prompt or model is missing, if VER-1 or VER-2
does not hold, or if a setting is missing. A broken setup is found by us and not by a visitor.

## 6. Data

| Table | Holds |
|---|---|
| `runs` | random ID, version, state, start token (LIM-4), snapshot and fingerprints, start, last sign of life, end |
| `outputs` | run, role, state, checked answer or reason for failure, last change |
| `calls` | run, role, attempt, model asked for, model and company reported, request ID, tokens, cost, start, end, outcome |
| `days` | UTC date, calls reserved, calls used |

`runs` and `outputs` are the protocol. `calls` is the budget, and a run's cost is always added
up from it. Of a malformed answer, the first 2,000 characters are kept for the owner and never
shown on a page.

**Run:** `arguing` → `judging` → `complete` or `incomplete`; `failed` or `interrupted` from either.
**Role:** `waiting` → `working` → `done` or `failed`; `not run` if its turn never came.
**Call:** `sent` → `ok`, `timeout`, `network`, `busy`, `refused`, `wrong model`, `empty` or `malformed`.

Every change of state is one transaction that also checks the old state, so a copy of the app
that lost a run cannot write to it later. A run without a sign of life for 60 seconds becomes
`interrupted` when anyone opens a page or starts a run. Its calls marked `sent` count as used,
because the provider may have counted them. A crash inside the workflow is caught and ends the
run at once.

**Backup.** The runs that matter as evidence are exported as files into this repository, so
losing the database would not lose them.

Database code uses SQLAlchemy Core: Postgres when deployed, SQLite for quick local tests. On
GitHub the store's tests also run on Postgres, because the two lock differently.

## 7. Pages

| Address | Purpose |
|---|---|
| `GET /` | Story, sheet, version, start |
| `POST /runs` | Gate 1, then to the run's page |
| `GET /runs/{id}` | Progress, then the protocol |
| `GET /runs/{id}/status` | The changing part, fetched every 3 seconds while a run works |
| `POST /runs/{id}/other` | The same saved sheet in the other version |
| `GET /compare/{id}/{id}` | Two runs, if they may be compared |
| `GET /example` | The saved example, from files |
| `GET /health` | For the host |
