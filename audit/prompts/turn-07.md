# Prompt for turn 7, first run: the film in front of the hearing

The owner wants visitors to enter through a film they scroll through, and has chosen a ready-made design for it. Its
engine, styles, pictures and sound are already in `src/tribunal/web/film/`; read `SOURCES.md` there first. Read
also `AGENTS.md`, FILM-1 to FILM-7 in `specs/specification.md`, `src/tribunal/web/app.py`, `middleware.py`, the
templates and `tests/test_web*.py`. Write the tests first.

**Do not change any file in `src/tribunal/web/film/`.** The engine finds elements by id, class and `data-*`
attribute, so the names below must be exact.

**1. Addresses**
- `GET /` shows the film page, a new template `film.html`. It does not extend `base.html`.
- `GET /hearing` shows today's start page, unchanged. A refused `POST /runs` still shows it with status 400.
- "Go to the start page" and "Go back to the start page" lead to `/hearing`. The name in `base.html` keeps leading to `/`.
- Mount `film/assets` at `/assets`, `film/css` at `/css`, `film/js` at `/js`. Nothing else in `film/` is served.
- The content security policy stays exactly as it is. So: no inline script, no inline style, no `style` attribute, no `data:` picture, no `<base>`.
- Add `static/icon.svg` (a square of `#0f0b08`, a thin ring and a dot of `#fbf8ee`) and link it from `film.html` and `base.html`.
- The new files must be in the wheel that `uv build` makes, like the templates.

**2. `film.html`**
Head: `lang="en"`, title "The Tribunal", a description, viewport, `theme-color` `#0f0b08`, preloads of `/assets/fonts/cormorant-unicase-latin-400-normal.woff2` and `/assets/fonts/geist-latin-300-normal.woff2` (with `crossorigin`), then the styles `/css/film.css`, `/css/film-responsive.css` and `/static/film-page.css`, in this order. At the end of the body: `<script type="module" src="/js/hero3d.js"></script>`. The body has the class `is-loading`.

Body, in this order:
- `div.preloader#preloader` (`role="status"`, `aria-live="polite"`) with
  - `p.preloader__top.caps`: "Case" and the case number, from the charge sheet
  - `a.preloader__skip.caps` to `/hearing`: "Go straight to the hearing"
  - `div.preloader__frame#preFrame` > `p.preloader__title.display`: "The", line break, "Tribunal"
  - `div.preloader__enter#preEnter[hidden]` with `button.btn-frame.display#enterBtn` "Enter" and a sound button
  - `p.preloader__count.caps#preCount` "000", `p.preloader__status.caps#preStatus` "Rising", `p.preloader__hint.caps#preHint[hidden]` "Best on a large screen. Scroll slowly."
- `main.stage#stage` with
  - `canvas.stage__canvas#gl[aria-hidden=true]`, `div.fade.fade--top`, `div.fade.fade--bottom` (both `aria-hidden`)
  - `header.header`: `a.header__about.caps` to `/hearing` "To the hearing"; `a.header__logo.display#logo` to `#top` with the name on two lines and `aria-label="The Tribunal, back to the start"`; a sound button
  - `button.card#card` (`aria-label="Read the agreed facts of this chapter"`) with `span.card__img > img#cardImg` (src `/assets/paintings/consummation-thumb.webp`, empty alt) and `span.card__cap#cardCap` "I, The queen: facts 1 and 8"
  - empty `div.titles#titles`, `div.bodies#bodies`, `div.centers#centers`
  - `button.btn-frame.btn-frame--center.display#againBtn` "Watch again", directly followed by `a.btn-frame.btn-frame--center.display.film-begin` to `/hearing#begin-a-hearing` "Begin a hearing"
  - `nav.rail#rail` (`aria-label="Chapters"`) with 3 `button.rail__item[data-chapter=0..2]`, each: `span.rail__line > i`, then `span.rail__row` with `img.rail__thumb` (empty alt), `span.rail__view` "Click to read", `span.rail__text` with `span.rail__meta` and `span.rail__name`. Texts: "I/III — Noon", "The queen"; "II/III — Storm", "The burning"; "III/III — Moonrise", "The killing". Thumbnails: `consummation-thumb`, `destruction-thumb`, `desolation-thumb` in `/assets/paintings/`
  - `p.hint.caps#hint`: "Scroll to", line break, `span#hintWord` "step inside"
- `div.overlay#overlay[hidden]` (`role="dialog"`, `aria-modal="true"`, `aria-labelledby="ovTitle"`) with `button.overlay__close.caps#ovClose` "Close" and `span` "(Esc)"; `div.overlay__left` with `p.overlay__year#ovYear`, `h2.overlay__title.display#ovTitle`, `p.overlay__label#ovLabel`; `figure.overlay__figure > img#ovImg` (empty alt); `div.overlay__right#ovText`; `p.overlay__note#ovNote` "The facts are the agreed facts of the charge sheet. The painting is not a scene from the series."; a sound button that also has the class `sound--overlay`
- `div.cursor#cursor[aria-hidden=true]` with an `svg` (viewBox `0 0 16 16`, fill none) of `circle.cursor__ring` (8, 8, r 7.75, stroke `#FBF8EE`, stroke-opacity 0.25, stroke-width 0.5) and `circle.cursor__dot` (8, 8, r 2, fill `#FBF8EE`), then `span.cursor__touch` with `img` `/assets/ui/cursor-cross.svg` (width and height 9, empty alt) and `span` "Please do not touch!"
- `div.scroll#top[aria-hidden=true]`
- `div.no-gl.caps#noGl`: "This film needs WebGL 2." and a link to `/hearing` "Go to the hearing"
- `noscript`: one sentence and a link to `/hearing`

A sound button is `button.sound.caps[type=button][data-sound-toggle][aria-pressed=true]` with `span.sound__bars[aria-hidden=true]` holding 6 empty `i`, and `span[data-sound-label]` "Sound [on]". Use a macro.

**3. `static/film-page.css`**, only what this page adds to the design
- `.scroll { height: 1450vh; }`
- `.no-gl`: fixed over everything, `z-index: 31`, `display: none`, centred; `.no-gl.is-on { display: grid; }`; background `var(--ink)`, colour `var(--paper-70)`, padding 24px. Its link is underlined.
- `.preloader__skip`: top right at `var(--pad)`, colour `var(--paper-70)`, underlined on hover and focus. On screens under 768 pixels it stands in the middle, below the frame and above the counter, so that it never touches the case number.
- `.film-begin` is shown exactly while `#againBtn` has the class `is-on` (sibling selector). "Begin a hearing" stands in the middle of the screen as the main button. "Watch again" stands below it with a clear gap, smaller and without a border. Neither covers the title at 360 by 640 pixels.
- `.header__about` is now a link: `cursor: pointer`, dimmed on hover like the sound button.
- The chapters' names and the captions must not be cut off.

**4. Tests**, in `tests/test_film.py`
- FILM-2: every id, class and `data-*` name that `hero3d.js` looks up exists in the page. Collect them from the script's text, not from a list written by hand.
- FILM-3: the page itself links to `/hearing` outside the canvas, in the preloader, the header, the end, the note without WebGL and `noscript`.
- FILM-4: `/hearing` and a whole run work with a settings object and a fake provider when `/assets` files are missing; no page of the hearing links to a file under `/js` or `/assets/film`.
- FILM-5: each text in the overlays of `content3d.js` that begins with "F" and a number is, word for word, that agreed fact of the charge sheet; all 8 facts occur exactly once.
- FILM-6: `hero3d.js`, `hall.js` and `three.module.min.js` have the SHA-256 sums they have now, so that a change is noticed. No file in `film/` or in the page loads anything from another host.
- The policy header on `/` is the same as on `/hearing`; no inline style or script in `film.html`.
- Change `get("/")` to `get("/hearing")` in the older tests where they test the start page.

At the end run `uv run ruff check .` and `uv run pytest -q`, and report: what you built, which tests you changed and
why, and what you did not check.
