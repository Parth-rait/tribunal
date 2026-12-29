# Second trial of the free models, 27 December 2026, 21:14 to 21:18

**Question.** Do more free models work on another evening, when they are asked to think less?

**Method.** As in the [first trial](2026-12-26-free-models.md): the real case and prompts, two tries as an advocate and
two as a judge, 170 seconds, checked by the app's own contract. New: `reasoning.effort` was `low` for every model.
A busy model was asked again up to 4 times. Cost: 0.

| Model (all free) | Valid of 4, 26 Dec | Valid of 4, 27 Dec | What went wrong on 27 Dec |
|---|---|---|---|
| nemotron-3-nano-omni | 4 | 4 | |
| particle-1 | 3 | 3 | busy |
| intellect-4 | 1 | 2 | 4 points instead of 3; once thought until the token limit |
| nemotron-3.5-super-vl (**version 1**) | 4 | **1** | too slow 3 times |
| nemotron-3.5-lightning | 1 | 1 | too slow |
| gemma-4-26b | not tried | 1 | busy |
| gemma-4-31b | not tried | 0 | busy; once put the JSON in a code fence |
| glm-5.3 | not tried | 0 | always busy |
| flint-v1.1 | 0 | 0 | too slow |
| nemotron-3-ultra | not tried | 0 | error 404 |

**Result.** Free models cannot carry version 2: one failed advocate ends a hearing, and only one free model never failed.
The model of version 1 worked in every real run on 26 December and was too slow in 3 of 4 calls a day later. A free
model that works tonight may not work when the teacher opens the app.

**Limits of this trial.** 4 calls per model on one evening. All ran at the same time, which may have slowed the 3
Nemotron models that share one company.
