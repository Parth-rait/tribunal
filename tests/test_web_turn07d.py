from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"


def _css_rules(css: str) -> list[tuple[list[str], str]]:
    """Return (selectors, declarations) for every rule, without comments."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    rules: list[tuple[list[str], str]] = []
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors = [part.strip() for part in match.group(1).split(",")]
        rules.append((selectors, match.group(2)))
    return rules


def _css_rule(css: str, selector: str) -> str:
    """Return the declarations of the first rule whose selector list has selector."""
    for selectors, declarations in _css_rules(css):
        if selector in selectors:
            return declarations
    raise AssertionError(f"no CSS rule for {selector}")


def _combined_rules(css: str, selector: str) -> str:
    """Return the declarations of every rule whose selector list has selector."""
    return "\n".join(
        declarations
        for selectors, declarations in _css_rules(css)
        if selector in selectors
    )


def test_turn07d_card_caption_and_overlay_text_have_no_shadow() -> None:
    """Look: the white card's caption and all overlay text carry no text shadow."""

    css = (STATIC_DIR / "film-page.css").read_text(encoding="utf-8")
    card = _combined_rules(css, ".card__cap")
    assert re.search(r"text-shadow\s*:\s*none", card)
    assert "rgba(15, 11, 8" not in card
    assert re.search(r"text-shadow\s*:\s*none", _combined_rules(css, ".overlay"))
    assert re.search(r"text-shadow\s*:\s*none", _combined_rules(css, ".overlay *"))

    shadowed = [
        selector
        for selectors, declarations in _css_rules(css)
        if "rgba(15, 11, 8" in declarations
        for selector in selectors
    ]
    for selector in (
        ".card__cap",
        ".overlay",
        ".overlay__label",
        ".overlay__year",
        ".overlay__note",
    ):
        assert selector not in shadowed, selector

    for selector in (".overlay__label", ".overlay__year", ".overlay__note"):
        assert "font-weight: 400" in _combined_rules(css, selector), selector


def test_turn07d_no_webgl_note_is_centred_with_a_16px_gap() -> None:
    """Look: the no-WebGL sentence and its link sit together in the middle."""

    css = (STATIC_DIR / "film-page.css").read_text(encoding="utf-8")
    no_gl = _css_rule(css, ".no-gl")
    assert "flex-direction: column" in no_gl
    assert "align-items: center" in no_gl
    assert "justify-content: center" in no_gl
    assert "gap: 16px" in no_gl
    assert "display: flex" in _css_rule(css, ".no-gl.is-on")


def test_turn07d_main_buttons_are_filled_and_secondary_stay_outlined() -> None:
    """Look: main buttons are filled, hovering reverses them, secondary stay clear."""

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    button = _css_rule(css, "button")
    assert "background: var(--text)" in button
    assert "color: var(--bg)" in button
    button_hover = _css_rule(css, "button:hover")
    assert "background: var(--bg)" in button_hover
    assert "color: var(--text)" in button_hover

    secondary = _css_rule(css, ".button-secondary")
    assert "background: transparent" in secondary
    assert "color: var(--text)" in secondary
    secondary_hover = _css_rule(css, ".button-secondary:hover")
    assert "background: var(--text)" in secondary_hover
    assert "color: var(--bg)" in secondary_hover

    focus = _css_rule(css, ":focus-visible")
    assert "outline: 3px solid var(--focus)" in focus
    assert "outline: none" not in css
    assert "outline: 0" not in css
