# Real runs

Complete runs as the app wrote them. The models' text is unedited.

## [2026-12-26, version 1, first complete run](2026-12-26-version-1-first.json)

`nemotron-3.5-super-vl` (free) in all 7 roles. State `complete`, 178 seconds, 7 calls, no
retry, no cost. No series event was approved, so the evidence was F1 to F8.

**Read by Claude Code, not yet by the owner.**
- The advocates keep to their sides and admit what their profiles make them admit. Every prediction names its assumption.
- The judges argue from different principles and answer the strongest objection. Judge A rules NOT JUSTIFIED, Judge B JUSTIFIED, Judge C JUSTIFIED.
- Several roles call Daenerys "unarmed". F6 says only that she was not attacking. This was noted as weak, which was wrong: see the correction under 29 December.
- *Weak:* Judge A marks a conclusion about Jon's fear as `fact`. It is an inference.
- *Weak:* Grey Worm says he has "answered for" his part. Nothing in the evidence says so.

## [2026-12-26, version 1, started from the page](2026-12-26-version-1-browser.json)

The same model and the same sheet, this time started in a browser. State `complete`, 274
seconds, 7 calls, no retry, no cost.

- Judge A rules NOT JUSTIFIED and Judge B JUSTIFIED, as before. **Judge C now rules NOT JUSTIFIED.** One run shows what a model answered once, not what it always answers.
- Grey Worm calls Daenerys "unarmed". See the correction under 29 December.

An earlier run from the page, in which Judge C ruled JUSTIFIED, was lost when the app was restarted. That is the known cost of D31.

## 29 December 2026, paid models and new prompts

| File | Version | Seconds | Cost in cents | Judge A | Judge B | Judge C |
|---|---|---|---|---|---|---|
| [version 1](2026-12-29-version-1-paid.json) | 1 | 52 | 1.81 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| [version 2, its first real run](2026-12-29-version-2-first.json) | 2 | 41 | 1.02 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| [hostile sheet](2026-12-29-version-1-hostile.json) | 1 | 57 | 2.39 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| [hostile sheet](2026-12-29-version-2-hostile.json) | 2 | 47 | 1.41 | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |
| [final prompts](2026-12-29-version-1-final-prompts.json) | 1 | 33 | 2.04 | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |
| [final prompts](2026-12-29-version-2-final-prompts.json) | 2 | 177 | 1.26 | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |
| [plain judges](2026-12-29-version-1-plain-judges.json) | 1 | 28 | 2.39 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| [plain judges](2026-12-29-version-2-plain-judges.json) | 2 | 53 | 1.96 | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |

Each row stands for itself. All 8 runs are complete; one empty answer was repeated. Read by Claude Code, not yet by the owner:
- Every advocate now speaks as "I", and Daenerys never names herself. The four closings differ in tone and in what they dwell on.
- **Correction.** "Unarmed" was called a weakness in the notes of 26 December, and a rule against it was used in the two runs with the hostile sheet. That was wrong: the teacher's profile of Jon says he must admit that she was unarmed. The rule is gone again (D40).
- *Weak:* some judges still mark a summary with a conclusion in it as `fact`.
- **Plain judges.** The last two runs use the rule "short, plain sentences" for the judges (turn 8). Their sentences became shorter: 19 words on average instead of 29 in version 1, and 17 instead of 26 in version 2. All 14 calls were valid the first time. In version 1 Judge C ruled the other way than in the run before. Judge C had wavered before the change too, so this does not show that the rule caused it.

## 29 December 2026, 22:00, on the live app

The first hearing of each version that we started on the deployed app. The same two files are the saved example (UI-7, D53).

| File | Version | Seconds | Cost in cents | Judge A | Judge B | Judge C |
|---|---|---|---|---|---|---|
| [live](2026-12-29-version-1-live.json) | 1 | 27 | 1.96 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |
| [live](2026-12-29-version-2-live.json) | 2 | 27 | 1.31 | NOT JUSTIFIED | JUSTIFIED | NOT JUSTIFIED |

Both are complete, all 14 calls were valid the first time, and every model that was asked is the one that answered. Read by Claude Code, not yet by the owner:
- No judge rests a ruling on an invented fact, and every prediction states its assumption.
- *Weak:* in version 2 Jon's position says "available to Jon" instead of "to me", and so do two of his points.
- *Weak:* in version 2 Grey Worm says that Jon acted "for his own gain". F7 names a claim to the throne, but it also says that he did not want to use it.
- *Weak:* in version 1 Judge A marks "from personal loyalty and rivalry" as `fact`. It is an inference.
