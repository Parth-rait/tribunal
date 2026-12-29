# Prompt for turn 7, fourth run: three small things

Change only `static/film-page.css`, `static/style.css`, and tests if one needs it.

1. In the film, the caption on the white card (`.card__cap`) got the dark text shadow too and looks smudged. It gets none.
   The texts in the overlay get none either.
2. The note without WebGL (`.no-gl`) spreads its sentence and its link over the whole height. Put them together in the
   middle, with a gap of 16px.
3. On the pages of the hearing the main button looks like the secondary one. The main buttons ("Begin a hearing" in the
   opening, "Start the hearing", "Keep it in this browser", "Run the same sheet in version ...") are filled like the one
   at the end of the film: background the text colour, letters the background colour, the reverse on hover. Secondary
   buttons stay as they are. The focus outline stays visible on both.

At the end run `uv run ruff check .` and `uv run pytest -q`, and report briefly.
