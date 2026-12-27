# Trial of the free models, 26 December 2026, 22:53 to 23:04

**Question.** Can 7 different free models play the 7 roles?

**First try.** The 4 advocates of version 2, real case, real prompts: 3 models were busy at once,
and Flint gave no answer in 120 seconds. No judge was called.

**Who answers at all.** Every free text model on OpenRouter got one tiny question, 4 times in a
few minutes (twice for those without a JSON setting). Always: `flint-v1.1`, `lfm-3-1.7b`,
`nemotron-3.5-super-vl`, `nemotron-3.5-lightning`, `nemotron-3-nano-omni`. 3 of 4: `particle-1`.
2 of 4: `intellect-4`. Never: `glm-5.3`, both `gemma-4` models, `nemotron-3-ultra`.

**Who can do the work.** 7 candidates, each twice as an advocate and twice as a judge, up to
12,000 tokens and 170 seconds, checked by the app's own contract:

| Model (all free) | Valid answers of 4 | What went wrong |
|---|---|---|
| nemotron-3.5-super-vl | 4 | |
| nemotron-3-nano-omni | 4 | |
| particle-1 | 3 | busy 5 times in a row |
| intellect-4 | 1 | thinks until the token limit, then says nothing |
| nemotron-3.5-lightning | 1 | too slow |
| lfm-3-1.7b | 1 | thinks until the token limit |
| flint-v1.1 | 0 | too slow |

**Result.** 3 free models are dependable enough. Version 2 needs 7, so it cannot run on free
models now. Version 1 needs one, so it could. Valid answers took 23 to 103 seconds and up to
7,577 tokens, so the limits of 6,000 tokens and 120 seconds were too tight.

**Limits of this trial.** One evening, few calls. The judges received made-up arguments. Validity
says that the form is right, not that the reasoning is good.
