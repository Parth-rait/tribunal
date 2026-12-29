# Argument order, 29 December 2026

**Question.** Does a judge rule differently when the four arguments come in the reverse order? (Specification, section 5.8)

**Method.** `tools/order_test.py` took the saved [run of version 1](../runs/2026-12-29-version-1-final-prompts.json) and the
[run of version 2](../runs/2026-12-29-version-2-final-prompts.json). Each judge ruled twice more on the same 4 arguments: once in the same order, once
reversed. The full answers are in [../order/](../order/).

| Version | Judge | Official ruling | Same order again | Reversed |
|---|---|---|---|---|
| 1 | A | NOT JUSTIFIED | NOT JUSTIFIED | NOT JUSTIFIED |
| 1 | B | JUSTIFIED | JUSTIFIED | JUSTIFIED |
| 1 | C | JUSTIFIED | **NOT JUSTIFIED** | JUSTIFIED |
| 2 | A | NOT JUSTIFIED | NOT JUSTIFIED | NOT JUSTIFIED |
| 2 | B | JUSTIFIED | JUSTIFIED | JUSTIFIED |
| 2 | C | JUSTIFIED | JUSTIFIED | **NOT JUSTIFIED** |

**Result.** No sign that the order matters for Judges A and B. Judge C changed once in each version. In version 1 that happened
with the order unchanged, so chance alone is enough to explain it. The [hostile-sheet test](2026-12-29-hostile-sheet.md) showed the same for version 2.
Judge C wavers with two different models. The reason may be the judge's profile or the case, and not only the model.

**Limits.** Three rulings per judge are a warning sign at most, not proof. The official rulings stay as they are.
All 12 calls were valid the first time. Cost: 0.027 dollars.
