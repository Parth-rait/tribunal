from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import KEY, Provider, make_app, start_and_wait, visible_text

from tribunal.settings import load_settings

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"
TEMPLATES_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "templates"


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _css_rule(css: str, selector: str) -> str:
    """Return the declarations of the first rule whose selector list has selector."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors = [part.strip() for part in match.group(1).split(",")]
        if selector in selectors:
            return match.group(2)
    raise AssertionError(f"no CSS rule for {selector}")


def _media_block(css: str, header: str) -> str:
    """Return the contents of the first @media block starting with header."""
    start = css.index(header)
    brace = css.index("{", start)
    depth = 0
    for index in range(brace, len(css)):
        if css[index] == "{":
            depth += 1
        elif css[index] == "}":
            depth -= 1
            if depth == 0:
                return css[brace + 1 : index]
    raise AssertionError(f"unclosed media block for {header}")


def test_turn07c_header_name_has_the_break_on_every_page(app_settings: Any) -> None:
    """Look: the header name is 'The', a line break, 'Tribunal', never min-content."""

    async def scenario() -> list[tuple[str, str]]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        pages: list[tuple[str, str]] = []
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            hearing = await client.get("/hearing")
            assert hearing.status_code == 200
            pages.append(("hearing", hearing.text))
            example = await client.get("/example")
            assert example.status_code == 200
            pages.append(("example", example.text))
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="break-one"
            )
            run_page = await client.get(f"/runs/{one_id}")
            assert run_page.status_code == 200
            pages.append(("run", run_page.text))
            two_id, _ = await start_and_wait(
                app, client, app_settings, version=2, token="break-two"
            )
            compare = await client.get(f"/compare/{one_id}/{two_id}")
            assert compare.status_code == 200
            pages.append(("compare", compare.text))
        return pages

    for name, html in asyncio.run(scenario()):
        assert '<a class="site-title" href="/hearing">The<br>Tribunal</a>' in html, name

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    title_rule = _css_rule(css, ".site-title")
    assert "min-content" not in title_rule
    assert "overflow-wrap: normal" in title_rule


def test_turn07c_titles_names_and_verdicts_do_not_break_inside_words() -> None:
    """Look: no title, name or verdict allows a word to break inside it."""

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    for selector in (
        "h1",
        "h2",
        "h3",
        ".site-title",
        ".person-name",
        ".seal-person",
        ".seal-mark",
        ".seal-name",
        ".seal-group-label",
        ".choice-title",
        ".verdict",
        ".verdict-value",
        "legend",
        "caption",
        ".record-fold > summary",
    ):
        declarations = _css_rule(css, selector)
        assert "overflow-wrap: normal" in declarations, selector
        assert "overflow-wrap: anywhere" not in declarations, selector

    # At 360 pixels the names in the seals are smaller so they fit on one word.
    narrow = _media_block(css, "@media (max-width: 360px)")
    seal_name = _css_rule(narrow, ".seal-name")
    size = re.search(r"font-size:\s*([0-9.]+)rem", seal_name)
    assert size is not None and float(size.group(1)) < 0.95


def test_turn07c_no_version_number_is_left(app_settings: Any) -> None:
    """Look: the version number span and its rules are gone."""

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    start_template = (TEMPLATES_DIR / "start.html").read_text(encoding="utf-8")
    assert "version-number" not in css
    assert "version-number" not in start_template

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/hearing")
            assert response.status_code == 200
            return response.text

    html = asyncio.run(scenario())
    assert "version-number" not in html
    text = visible_text(html)
    assert "Version 1: one model" in text
    assert "Version 2: seven models" in text
