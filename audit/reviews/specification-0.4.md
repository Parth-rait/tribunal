# Review of specification 0.4

24 December 2026. The owner supplied a third written review: direction approved, with 7
conditions. The reviewer had not seen the files. Each condition was compared with them.

| # | Condition | Already in 0.4? | Result |
|---|---|---|---|
| 1 | Two copies of the app must not work on one run | Mostly. Every change of state checks the old state (architecture, section 6) | Added to FAIL-6: only the starting copy works on a run, runs are never resumed, clean shutdown. No job queue or leases: nothing waits to be claimed |
| 2 | Reserve calls, do not only check them | Yes: LIM-1, LIM-2, LIM-5 | No change |
| 3 | Plan B never during a run | Yes in FAIL-1 and LOG-4 | Said outright in D18 |
| 4 | Real trials of all 7 models | Yes: section 5, planned for 25 December | D27 now says that the trial decides. Results need a key and code, so they cannot come before the build |
| 5 | Refuse repeated JSON fields at every level | Yes: OUT-4 | "At any level" added. Shown by tests in turn 2 |
| 6 | Source, timing and Jon's knowledge for each event | Episode, approval and Jon's knowledge were there. The file says that all happened before the killing | A source link added to each event |
| 7 | Order test kept apart and budgeted | Yes: section 5 and the call plan in `PROGRESS.md` | No change. It uses 12 calls a pair, not 6, because it also repeats the same order |

**Not followed:** keeping the work uncommitted. The course asks for a commit before every
agent run, and uncommitted files are why three reviews had to guess at their contents.

**The design is now frozen.** Further changes come from tests and real runs.
