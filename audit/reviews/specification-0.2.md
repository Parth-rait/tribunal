# Review of specification 0.2

24 December 2026. The owner supplied a written review, adopted it, and asked for the
corrections before any code. The reviewer had seen the specification and architecture, but
not the case, the settings or the decisions. Its verdict was "revise before approval".

Each finding was checked before it was accepted. Answers are in specification 0.3.

## Blocking findings

| # | Finding | Result | Where |
|---|---|---|---|
| 1 | Nothing proves that the versions differ only in models | Accepted. Each run saves everything it depended on, and a test compares complete requests | VER-3, LOG-4 |
| 2 | VER-5 contradicts VER-6 | Accepted. VER-5 is now about assigning models | VER-5 |
| 3 | Any two runs could be compared | Accepted | CMP-1 to CMP-5 |
| 4 | Two visitors could take the last run | Accepted | LIM-1, LIM-3, LIM-4 |
| 5 | Stalled and interrupted runs | Accepted, with a separate `interrupted` state | FAIL-6, FAIL-7, LOG-1 |
| 6 | OpenRouter may switch the company behind a model | Confirmed in its documentation. Allowed and recorded | VER-7, D17 |
| 7 | The worst case is 14 calls for a run and 28 for a pair | Accepted. The worst case is reserved, and unused calls are given back | LIM-1, LIM-2 |
| 8 | No standard for deciding | Partly. The teacher's sheet has one, which the reviewer could not see. It is now written out, and nothing was added to it | Section 2 |
| 9 | Profiles could be taken for evidence | Accepted | Section 2, `prompts/rules.md` |

## Changed or declined

| Suggestion | What was done instead, and why |
|---|---|
| Accept only references to agreed facts | Events from the series also count, because the teacher's evidence rules allow them (OUT-5) |
| Reject any reported model name that differs | A date or `:free` ending is ignored. OpenRouter's list uses dated names for the same model (VER-6) |
| Move the allowed verdicts out of Input | Kept. The teacher's sheet has that field (IN-3) |
| Require a login | Declined. The user must be able to submit a sheet. There is no credit to steal, and run addresses cannot be guessed (SEC-3, SEC-4) |
| Database migrations | Declined for now. There is no old data (D24) |

The smaller findings on field lists, limits, exact form, attempts, permanent faults, startup
checks and acceptance tests were accepted.

## Found while checking, not in the review

- The planned SQLite file would have been erased each time the free host slept (D12).
- Models differed in whether they accept a JSON setting, a hidden difference between versions (D18).
- With 50 free calls a day, the app could be out of runs when it is assessed. A saved example can always be read (UI-7).
- A single verdict may be luck. The steadiness check measures that (section 5).

**Still open from the review:** the case text has not been compared with the updated asset pack.
