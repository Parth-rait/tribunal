# Prompt for turn 6, second run: four faults found in a browser

The comparison, the own verdict and the order test of the first run work. They were then used in a real
browser with two real hearings. Read `AGENTS.md`, `src/tribunal/web/templates/`, `src/tribunal/web/app.py`,
`src/tribunal/web/static/` and `tests/test_web_turn06.py`. For each fault, first write a test that fails
where a test can show it. Change nothing else.

1. On the comparison page every evidence number is a bar as wide as the column. The macro `compare_claim` is a second copy of `claim` without the element `evidence-row`. Delete `compare_claim` and use `claim` on the comparison page too.
2. When two hearings cannot be compared, the page says "The hearing could not start" in its heading and its title. Nobody tried to start one. Let `refused.html` take a heading, and use "These hearings cannot be compared" for every refusal of a comparison. All other refusals keep their heading.
3. "Keep it in this browser" says that the verdict is kept although neither JUSTIFIED nor NOT JUSTIFIED is chosen. Keep nothing then, and show "Choose JUSTIFIED or NOT JUSTIFIED first." in the error line. The error goes away when a verdict is kept or removed.
4. "Keep it in this browser" touches the text field above it, and "Remove it" stands alone below. Put both buttons in one row with a gap above, wrapping at 360 pixels, and the status line below them. The error line gets `role="alert"` and the status line `role="status"`.

At the end run `uv run ruff check .` and `uv run pytest -q`, and report: what you changed, which tests you
changed and why, and what you did not check.
