# Turn 9: deployment and the live test

29 December 2026, from 21:45.

**Intent.** Put the app on the web for free, check it there as a visitor would, and save its first pair of hearings.

**Specification.** UI-7 in the [specification](../specs/specification.md), decisions D39, D51 and D53.

**Plan.** Render reads `render.yaml` from this repository. Then one real hearing of each version, started on the live page and not chosen afterwards.

**Prompt.** None. No code was written in this turn.

**Execution.**
- Claude Code filled in the form at Render in the owner's browser. The owner pasted the key and started the deployment. The key is only in Render's settings.
- Render built commit `ce10ce7` in about a minute, on the free plan. The app is at <https://tribunal-h6xd.onrender.com>.

**Verification.** Done by Claude Code, in Chrome, on the live address.
- The film, the hearing, the saved example, its comparison and `/health` answer. An unknown address gives 404. The pages carry their security headers.
- The film was entered and scrolled. No file was missing.
- One real hearing of each version, 27 seconds each, both complete, 7 calls each, none repeated, 3.27 cents together ([the runs](runs/README.md)).
- "Run the other version" and the comparison page work with real hearings.
- At 390 and 360 pixels wide nothing runs over the edge of either hearing or the comparison. No error in the browser's console.
- The run files name the deployed commit and contain no key.

**Saved example.** This first pair replaces the one from the laptop (UI-7, D53).

**Not checked.** A real phone, Safari and Firefox, a screen reader, many visitors at the same time, and how long the app takes to wake up.

**Open.** The owner's points in [PROGRESS.md](../PROGRESS.md). The tests of argument order and of the hostile sheet were not repeated after the judges' prompt changed in turn 8.
