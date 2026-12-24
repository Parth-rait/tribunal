# Turn 1: two versions, reviewed before building

24 December 2026.

**Intent.** Take in the teacher's new requirement (version 1 with one model in all 7 roles,
version 2 with 7 models, everything else the same, one repository, one app; new deadline 29
December, 23:55) and settle the design before any code.

**Specification.** 0.1 became 0.2 and 0.3, which were reviewed and never committed. The result
is 0.4, also reviewed: [specification](../specs/specification.md), with an [architecture](../specs/architecture.md).

**Context.** The teacher's email and the course's program page. The owner's
reviews of [0.2](reviews/specification-0.2.md), [0.3](reviews/specification-0.3.md) and
[0.4](reviews/specification-0.4.md). Public pages of OpenRouter, Render and Neon, and episode summaries on Wikipedia.
The updated asset pack was **not** read: it is a download that has not been made yet.

**Plan.** Find what the requirement breaks, specify, review, correct, and only then write the
prompt for the first build.

**Execution.** Drafted by Claude Code (Claude Opus 5.6), directed by the owner, who adopted
the review, asked for free hosting and models, for robust judges with double checks, and for
a story. The build prompt from turn 0 was never run and is replaced by
[turn 2's](prompts/turn-02.md).

**Verification**
- All 7 models are on OpenRouter's public list, are free, and accept `response_format` and `temperature`. No model is used twice in version 2.
- Every claim in the second review was compared with the agreed facts, the episode summaries or the provider's data. The results are in its record.
- Every role has a profile and a model. No other settings, specification or prompt file assigns one.
- The story was compared with the agreed facts line by line, and wording that went beyond them was removed. It cites all 8.
- Links between documents work, and every criterion mentioned exists.

**Not verified**
- The owner approved the direction of 0.4 with 7 conditions, and has not approved any series event. The events come from summaries, not from watching the episodes.
- The case text has not been compared with the updated asset pack.
- No model has been called. Whether these free models keep to the form and argue well is unknown.
- Nothing has been deployed. The free plans were read about, not tried.
