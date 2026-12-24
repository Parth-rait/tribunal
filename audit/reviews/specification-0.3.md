# Review of specification 0.3

24 December 2026. The owner supplied a second written review and asked for every point to be
checked, for a search for further flaws, and for corrections. The reviewer had not seen the
settings, roles, profiles, sheet or architecture. Answers are in specification 0.4.

## The review's points

| Point | Checked against | Result |
|---|---|---|
| Grey Worm "acting on her authority" is too strong | Agreed fact F3 says exactly this. In the summary of S8E6, Grey Worm tells Jon that he acts on Daenerys's orders | **Declined** (D26). The reviewer's extra lines are not in the agreed facts. The exchange is proposed as S6 and S9 |
| Make the last conversation more precise | F5 says "As Jon understood her answer, she refused" | **Declined.** The caution is the teacher's. The new wording was marked [F5], but F5 does not say it |
| "Cost her much" is the narrator's judgment | F8 says she "lost much in that war, both personally and militarily" | **Partly.** It was a paraphrase of F8. The story now uses F8's own words |
| Say that the voices are simulated | | Accepted |
| Neutral wording after her speech | | Accepted |
| No hindsight | It was in the rules | Strengthened, and repeated at the end of the judge's prompt |
| A list of approved series events | | Accepted, with 2 additions: Jon must have known the event, and the list must be balanced (D25) |
| Separate facts, inferences and predictions | | Accepted (OUT-6) |
| Judge profiles must not push towards a verdict | All 3 profiles were read | Each asks 5 questions and names no expected verdict. The text is the teacher's |
| Call it an argument-order test, and never replace a ruling | | Accepted. The repeat in the **same** order stays, because without it order and chance look alike |
| The order test costs up to 40 calls a pair | 10 calls a version, 20 for two, 40 with retries: correct | The review sets this against "six", which counted single visitor runs. The test is an owner's tool, planned for a separate day |
| Use Postgres on Neon, no SQLite on the host | Already so in 0.3 | No change |
| Caddy and DuckDNS are not needed | Never planned | No change |
| Saved example as a file | | Accepted (UI-7) |
| Database backups | | Accepted as exported files for the runs that matter |
| Access code for starting runs | A code for everyone would stop a user from submitting a sheet | **Partly.** Only the day's last runs need it (LIM-5) |
| Require strict schema support | OpenRouter's list: only 4 of the 7 models have it | **Declined** (D18). Our own check decides in every case |
| Test each model for real | | Accepted, as a trial before the workflow is built |
| Set a policy for switching companies | Each of the 7 has exactly one company | Recorded (D17) |
| Never run `rm -f /dev/null` | It **was** run once, by mistake, during turn 1 | Correct. The system refused it, and the device was checked afterwards. New rule in `AGENTS.md` |
| Do not approve before tests pass on the deployed app | Tests are written from the approved specification | **Separated.** Approval of the design comes first, acceptance of the app last |

## Flaws found while checking, in neither review

| Flaw in 0.3 | Proof | Correction |
|---|---|---|
| An answer with **two** verdicts would pass as one | Python's JSON reader kept only the last one | Repeated fields are refused (OUT-4) |
| A deploy could kill a healthy run | Render's documentation: the new copy starts before the old one stops | Sign of life instead of clean-up at startup (FAIL-6) |
| The app could promise calls that are gone | Local tests use the same daily allowance | Ask OpenRouter what is left (LIM-2) |
| A sheet could contain a false end marker | It was plain text between markers | Send it as JSON (SEC-2) |
| An edited sheet would show a story that does not match | The story cites the course's facts | UI-8 |
| No free substitute if a model fails the trial | Only one other free language model accepts the setting, and it is very small | Plan B in D18 |
| One model was often unavailable | `intellect-4`: 87% over a day | It stays with a judge, where a failure does least harm (D27) |

## Still open

- The owner has not checked or approved any series event. Until then only F1 to F8 are used.
- The case text has not been compared with the updated asset pack.
- No model has been called, and there is no code or test result yet.
