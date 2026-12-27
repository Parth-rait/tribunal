# Turn 2: contracts, roles, versions, evidence and cases

24 and 26 December 2026. Finished in two runs.

**Intent.** The parts that decide what counts as a valid sheet, answer and setup, before anything calls a model.

**Specification.** [0.4](../specs/specification.md): IN, VER-1, VER-2, VER-5, OUT, SEC-5, ISO-5.

## Run 1

**Prompt.** [turn-02.md](prompts/turn-02.md), started with: "Read audit/prompts/turn-02.md and
carry it out exactly. Do not run git commands that change anything. The machine has 8 GB of
memory: run one command at a time, start no servers or watchers, and do not run tests in parallel."

**Execution.** OpenCode 2.4.2 with `opencode/deepseek-v4.1-flash-free`, 14:16 to 14:22. Claude Code
started it on the owner's instruction, at low priority and with limits on memory and time, in a sandbox in which it could
not write to `.git`, `specs/`, `cases/`, `prompts/`, `content/`, `evidence/` or `config/`. It used 522 MB at most.
It stopped at OpenCode's free usage limit, after writing the code and tests and before running
them. It gave no report and did not reach the pre-commit hook and the GitHub checks.

**Verification.** Done by Claude Code. No code was corrected by hand.
- 173 tests: 170 pass, 3 fail. All 3 failures are mistakes in the tests, not in the code. `ruff`: 3 errors.
- 56 bad answers were written from the specification before the code was read. 54 were refused, 1 was accepted (an answer without `assumption`) and 1 crashed the reader (100,000 brackets).
- Bad sheets, case IDs and settings showed 7 more faults. All are listed in the [prompt for run 2](prompts/turn-02-fix.md).
- The real sheet, roles and versions load, and the advocates alternate between the sides.

**Decisions.** D28 to D30.

## Run 2

**Prompt.** [turn-02-fix.md](prompts/turn-02-fix.md), started with: "Read audit/prompts/turn-02-fix.md
and carry it out exactly. Do not run git commands that change anything."

**Execution.** The same tool, model and limits, on 26 December, 22:33 to 22:42, from commit `eaef37b`.
The sandbox now also hid `.env`. It used 485 MB at most.

**Verification.** Done by Claude Code. No code was corrected by hand.
- 219 tests pass, `ruff` is clean. The changes to old tests were read: none was weakened.
- All 56 bad answers are refused without a crash, and both good ones are accepted. All 9 faults in the code are gone.
- The secret scanner was tried in a throwaway copy: it stops a made-up key and an `.env` file, and lets clean files pass.

**Assumptions of the agent, accepted.** The temperature may be exactly 0 or 2. `.env.example` may be
committed. `pyproject.toml` tells pytest to ignore `.env`, because the sandbox hides that file.

**Not verified.** The checks have not run on GitHub yet, and the hook is not switched on. Text made
only of invisible characters counts as text.
