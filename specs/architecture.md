# Architecture

29 December 2026. Serves [specification.md](specification.md) version 0.8.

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
   GATE 1  sheet valid? case known? no other run working? enough credit?
          |     create the run with its snapshot, in memory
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
| The credit runs out | OpenRouter is asked before each run | At most 30 runs a day; the saved example needs no call |
| A run hangs | Time limit per call | Time limit per run |

## 4. System

```
 browser <-> FastAPI on Render, one copy, runs in memory <-> OpenRouter
```

| Part | Limits, read 24 to 29 Dec 2026 | What it means for the design |
|---|---|---|
| Render web service | Sleeps after 15 minutes without visitors, wakes in about a minute, then has forgotten all runs | A run is limited to 10 minutes. The page asks for its state every 3 seconds, which keeps the app awake. Runs that matter are downloaded into this repository |
| OpenRouter, the only part that costs money | A course key with a limit of 5 dollars that does not renew | Cheap models, a few cents a run. The credit is checked before each run, and 30 runs a day are the most |
| GitHub Actions | Free for public repositories | The same checks run on every push |

There is no database (D31).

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
  model_client.py       all calls to OpenRouter; one attempt; asks how much credit is left
  runs.py               a run and its record, in memory; one run at a time
  workflow.py           order, retries, time limits, states
  settings.py           checks the environment and all config when the app starts
  compare.py            whether two runs may be compared
  web/                  pages, templates, styles
  web/film/             the film at the entrance: a ready-made engine and our words (SOURCES.md)
tools/                  for the owner: model trial, argument-order test, export of a run
tests/                  one file per module, plus whole-run tests
```

| Module | Must not |
|---|---|
| prompts | receive a model name, a version or a judge's ruling |
| model_client | retry, or choose a model |
| workflow | ask which version it is running |
| runs | decide anything about retries or verdicts |
| web | call a model, or work out whether a run is finished |

**The app refuses to start** if a role, profile, prompt or model is missing, if VER-1 or VER-2
does not hold, or if a setting is missing. A broken setup is found by us and not by a visitor.

## 6. A run

One object in memory holds everything: a random ID, version, state, snapshot, the 7 outputs
with their last change, and every attempt. It turns into one JSON file, which is also the
form of the saved example, so a page is built from a run or from a file in the same way.
A run's cost is added up from its attempts, and is unknown if one of them is unknown. Of a
malformed answer, the first 2,000 characters are kept in the file but not shown on the page.

**Run:** `arguing` → `judging` → `complete`, `incomplete` or `failed`.
**Role:** `waiting` → `working` → `done` or `failed`; `not run` if its turn never came.
**Attempt:** `sent` → `ok`, `timeout`, `network`, `busy`, `refused`, `wrong model`, `empty` or `malformed`.

The app keeps the last 20 runs.

## 7. Pages

| Address | Purpose |
|---|---|
| `GET /` | The film at the entrance. Its files come from `/assets`, `/css` and `/js` |
| `GET /hearing` | Sheet, version, start, story |
| `POST /runs` | Gate 1, then to the run's page |
| `GET /runs/{id}` | Progress, then the protocol |
| `GET /runs/{id}/status` | The changing part, fetched every 3 seconds while a run works |
| `GET /runs/{id}.json` | The whole run as a file |
| `POST /runs/{id}/other` | The same saved sheet in the other version |
| `GET /compare/{id}/{id}` | Two runs side by side, if they may be compared |
| `GET /example`, `GET /example/compare` | The saved example, from files |
| `GET /health` | For the host |

### The hearing's page

| While it works | When it is finished |
|---|---|
| A rail with 4 phases, and a clock from the real start | The same rail, and how long the court sat |
| The courtroom: judges above, defence left, prosecution right, a raven in the middle | The raven says what comes next |
| Every seat, animal and sentence comes from the states of the roles (`build_run_page`) | 5 views: rulings, arguments, evidence, your verdict, record |

The server sends the whole page. The script only replaces what changed, counts the clock and shows one view at a time.
Without the script everything is there, one part below the other. The animals are drawings in
`web/templates/_mascots.html`, their movement is in `style.css`.

### The film, scene by scene

One page that is scrolled through. The left side is the design's, the right side is our case. "Fact" means an agreed
fact of the charge sheet, and the label on screen names it (FILM-5).

| On screen | What it tells | Fact |
|---|---|---|
| Counter and frame | The case number. A link past the film | |
| The hall, *The Consummation of Empire* on the wall | "The Tribunal": a queen is dead | |
| The marble harbour at noon | She had freed people | 8 |
| The conqueror in red | Her claim, her armies, her dragon | 1 |
| The sky turns dark | The bells ring to signal surrender | 2 |
| *Destruction*: the same city burns | She kept attacking | 2 |
| The defender without a head | What Jon saw | 3 |
| Under water, then mist | She called it a liberation | 4 |
| *Desolation*: one column under the moon | He asked for mercy | 5 |
| The whole of the last painting | The throne room | 6, 7 |
| The hall in ruins | "Was Jon Snow justified?" and "Begin a hearing" | |

The card and the 3 small pictures open the painting together with the facts of that chapter, word for word.
