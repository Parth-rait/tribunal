# Prompt for turn 4, third run: two mistakes in tests

Run 2 stopped before these were repaired. Read `tests/test_versions.py` (the test for VER-5) and
`tests/test_web_turn04b.py` (the test of the start page). Change only these two files.

1. `test_ver_5_no_model_name_is_in_code` reads every file below `src` and `tests`, including Python's compiled files in `__pycache__`, and fails on them. Leave out folders named `__pycache__`. Read everything else as before.
2. `test_turn04b_look_start_page_opening_steps_story_people_form` counts `class="version-card`, which also matches the frame `class="version-cards"`. Count the two cards themselves, whether chosen or not.

Do not weaken anything else. No network, no `.env`, one command at a time.

**Finished when** `uv run pytest` and `uv run ruff check .` both pass. Report what you changed. Do
not run git commands that change anything.
