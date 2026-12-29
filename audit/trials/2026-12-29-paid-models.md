# Trial of cheap paid models, 29 December 2026, 00:26 to 00:31

**Question.** Which 7 models, each from a different maker, keep to the form dependably and fast enough?

**Why paid.** Free models failed in [two](2026-12-26-free-models.md) [trials](2026-12-27-free-models.md). The course gave the owner a key
with 5 dollars for this work, and the owner allowed its use (D39).

**Method.** Exactly the app's request: real case, new prompts, JSON mode, light thinking, 12,000 tokens. The
advocate was Daenerys or Grey Worm, because they are the hardest to voice. The judges read the 4 real arguments of the
[run from the browser](../runs/2026-12-26-version-1-browser.json). Every answer went through the app's own contract. A trial stops by itself at a
set cost. Cost of both rounds: **0.18 dollars**.

**Round 1.** 17 models, one advocate and one judge each. **Round 2.** 9 models, 4 of each.

| Model | As advocate | As judge | Seconds | Cents a call |
|---|---|---|---|---|
| gemini-3.1-flash-lite | 5 of 5 | 5 of 5 | 4 to 10 | 0.26 |
| nemotron-3.5-super-vl | 5 of 5 | 5 of 5 | 5 to 18 | 0.31 |
| beam-1.0-501b | 5 of 5 | 5 of 5 | 4 to 12 | 0.27 |
| qwen4-35b | 4 of 5 | 5 of 5 | 2 to 17 | 0.04 |
| deepseek-v4.1-flash | 4 of 5 | 5 of 5 | 9 to 59 | 0.19 |
| inkling-2-small | 4 of 5 | 5 of 5 | 3 to 7 | 0.19 |
| kimi-k3.2-flash | 3 of 5 | 5 of 5 | 4 to 7 | 0.13 |
| gemma-4-31b | 3 of 5 | 5 of 5 | 3 to 19 | 0.09 |
| glm-5.3-flash | 1 of 5 | 5 of 5 | 1 to 16 | 0.06 |

Only in round 1:
- Failed at least once: `muse-ember-1.1`, `solar-pro4`, `hy4.1-flash`, `mimo-v2.6-flash`, `minimax-m3.1-flash`.
- Valid twice, but left out: `gpt-oss-120b` spoke as Jon while playing Daenerys, `mistral-small` called itself "Daenerys", `qwen3.8-flash` needed up to 96 seconds.

**Rule for the choice.** The 7 with the most valid answers, one per maker. `gemma` and `kimi` are equal, but Google already has
`gemini`. The most dependable advocates play advocates, because one failed advocate ends a run. No verdict was used to choose a model.

**What failed.** Most often a closing above 120 words. The prompt now asks for about 70 instead of 90.

**What the new prompts changed.** Before, Daenerys spoke of herself as "she". Now 13 of the 16 models whose first answer as her could be read
never do.

**Limits of this trial.** 2 to 10 calls per model on one night. The judges mostly read the same 4 arguments. Valid means the right form,
not a good reason.
