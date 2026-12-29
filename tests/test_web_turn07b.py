from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import (
    KEY,
    Provider,
    make_app,
    start_and_wait,
    visible_text,
)

from tribunal.settings import load_settings

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _css_rule(css: str, selector: str) -> str:
    """Return the declarations of the first rule whose selector list has selector."""
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors = [part.strip() for part in match.group(1).split(",")]
        if selector in selectors:
            return match.group(2)
    raise AssertionError(f"no CSS rule for {selector}")


def _header_links(html: str) -> list[tuple[str, str]]:
    match = re.search(
        r'<header class="site-header">(.*?)</header>', html, re.DOTALL
    )
    assert match is not None
    links = re.findall(
        r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        match.group(1),
        re.DOTALL,
    )
    cleaned = []
    for href, body in links:
        text = re.sub(r"<[^>]+>", " ", body)
        cleaned.append((href, " ".join(text.split())))
    return cleaned


def test_turn07b_fonts_come_from_this_site(app_settings: Any) -> None:
    """Look: the five font faces load from /assets/fonts/ on this site."""
    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    blocks = re.findall(r"@font-face\s*\{([^}]*)\}", css)
    assert len(blocks) == 5
    faces: set[tuple[str, str]] = set()
    urls: list[str] = []
    for block in blocks:
        family = re.search(r'font-family:\s*"([^"]+)"', block)
        weight = re.search(r"font-weight:\s*(\d+)", block)
        src = re.search(r"url\(\s*[\"']?([^\"')]+)", block)
        assert family is not None and weight is not None and src is not None
        assert re.search(r"font-display:\s*swap", block)
        url = src.group(1)
        assert url.startswith("/assets/fonts/"), url
        assert not url.startswith("//") and "://" not in url and "data:" not in url
        faces.add((family.group(1), weight.group(1)))
        urls.append(url)
    assert faces == {
        ("Cormorant Unicase", "400"),
        ("Cormorant Unicase", "500"),
        ("Geist", "300"),
        ("Geist", "400"),
        ("Geist", "500"),
    }

    async def scenario() -> list[httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return [await client.get(url) for url in urls]

    responses = asyncio.run(scenario())
    assert all(response.status_code == 200 for response in responses)
    assert all(response.content for response in responses)


def test_turn07b_header_has_three_links_on_every_page(app_settings: Any) -> None:
    """Header: The film (/), The Tribunal (/hearing), A finished hearing (/example)."""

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
            unknown = await client.get("/runs/no-such-run")
            assert unknown.status_code == 404
            pages.append(("not found", unknown.text))
            refused = await client.post(
                "/runs",
                data={"sheet": "{}", "version": "1", "start_token": "x"},
            )
            assert refused.status_code == 400
            pages.append(("refused", refused.text))
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="header-one"
            )
            run_page = await client.get(f"/runs/{one_id}")
            assert run_page.status_code == 200
            pages.append(("run", run_page.text))
            two_id, _ = await start_and_wait(
                app, client, app_settings, version=2, token="header-two"
            )
            compare = await client.get(f"/compare/{one_id}/{two_id}")
            assert compare.status_code == 200
            pages.append(("compare", compare.text))
        return pages

    for name, html in asyncio.run(scenario()):
        assert _header_links(html) == [
            ("/", "The film"),
            ("/hearing", "The Tribunal"),
            ("/example", "A finished hearing"),
        ], name


def test_turn07b_form_comes_before_steps_story_and_people(
    app_settings: Any,
) -> None:
    """Hearing order: form, then How a hearing works, story and people."""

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
    order = [
        html.index('id="begin-a-hearing"'),
        html.index('id="steps-title"'),
        html.index('id="story-title"'),
        html.index('id="people-title"'),
    ]
    assert order == sorted(order)
    assert html.index('<form method="post" action="/runs">') < html.index(
        'id="steps-title"'
    )
    assert "The same case, to read." in visible_text(html)
    # The story still links to the facts of the folded sheet above it.
    assert 'href="#fact-F8"' in html
    assert 'id="fact-F8"' in html
    assert html.index('id="fact-F8"') < html.index('href="#fact-F8"')


def test_turn07b_reading_text_is_not_set_in_capitals() -> None:
    """Look: reading text is Geist 400 and never uppercase."""
    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    for selector in (".claim-text", ".story p", ".facts"):
        declarations = _css_rule(css, selector)
        assert "text-transform: uppercase" not in declarations, selector
        assert "text-transform: none" in declarations, selector
        assert "font-family: var(--sans)" in declarations, selector
        assert "font-weight: 400" in declarations, selector
        expected_size = "1.0625rem" if selector == ".claim-text" else "1.02rem"
        assert f"font-size: {expected_size}" in declarations, selector
        assert "line-height: 1.6" in declarations, selector
