from __future__ import annotations

import asyncio
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import KEY, Provider, make_app, start_and_wait, visible_text

import tribunal.web.app as web_app
from tribunal.settings import load_settings
from tribunal.web.middleware import CSP_VALUE

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "src" / "tribunal" / "web"
FILM_DIR = WEB_DIR / "film"
STATIC_DIR = WEB_DIR / "static"
CHARGE_SHEET = REPO_ROOT / "cases" / "TRB-JS-001" / "charge_sheet.json"

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

FILM_HASHES = {
    "js/hero3d.js": "afd7a0da581d53daf3d58ee937c7dd4d675bb86a3f2bca8bc7231302481ccf81",
    "js/hall.js": "0027055173140374dd5026d448d136dfb49e922cda03172ec0f06a0c5766b2f0",
    "js/vendor/three.module.min.js": (
        "fba62dfd6f0cdf58c9647d9cfe6e83cec5cf98eb24a7677ad116f4c0fca33902"
    ),
}


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


class _Scan(HTMLParser):
    """Collect elements, attributes and ancestor chains from one HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.nodes: list[dict[str, Any]] = []
        self._stack: list[dict[str, Any]] = []

    def _node(self, tag: str, attrs: list[tuple[str, str | None]]) -> dict[str, Any]:
        node = {
            "tag": tag,
            "attrs": {
                name.lower(): (value if value is not None else "")
                for name, value in attrs
            },
            "ancestors": list(self._stack),
        }
        self.nodes.append(node)
        return node

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = self._node(tag, attrs)
        if tag not in VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self._node(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index]["tag"] == tag:
                del self._stack[index:]
                break

    @property
    def ids(self) -> set[str]:
        return {
            node["attrs"]["id"]
            for node in self.nodes
            if node["attrs"].get("id")
        }

    @property
    def classes(self) -> set[str]:
        return {
            name
            for node in self.nodes
            for name in node["attrs"].get("class", "").split()
        }

    @property
    def data_attrs(self) -> set[str]:
        return {
            name
            for node in self.nodes
            for name in node["attrs"]
            if name.startswith("data-")
        }

    @property
    def links(self) -> list[dict[str, Any]]:
        return [node for node in self.nodes if node["tag"] == "a"]


def _scan(html: str) -> _Scan:
    parser = _Scan()
    parser.feed(html)
    parser.close()
    return parser


def _has_ancestor(
    node: dict[str, Any],
    *,
    tag: str | None = None,
    element_id: str | None = None,
    class_name: str | None = None,
) -> bool:
    if element_id is not None and node["attrs"].get("id") == element_id:
        return True
    if tag is not None and node["tag"] == tag:
        return True
    if class_name is not None and class_name in node["attrs"].get("class", "").split():
        return True
    return False


def _within(
    node: dict[str, Any],
    *,
    tag: str | None = None,
    element_id: str | None = None,
    class_name: str | None = None,
) -> bool:
    return any(
        _has_ancestor(
            parent, tag=tag, element_id=element_id, class_name=class_name
        )
        for parent in node["ancestors"]
    )


def _hero_lookups() -> tuple[set[str], set[str], set[str]]:
    text = (FILM_DIR / "js" / "hero3d.js").read_text(encoding="utf-8")
    ids = set(re.findall(r"\$\('#([A-Za-z0-9_-]+)'\)", text))
    ids |= set(re.findall(r"\bel\('([A-Za-z0-9_-]+)'\)", text))
    ids |= set(re.findall(r"getElementById\('([A-Za-z0-9_-]+)'\)", text))
    selectors = re.findall(r"\$\('([^']+)'\)", text)
    selectors += re.findall(r"\.querySelector(?:All)?\('([^']+)'\)", text)
    classes: set[str] = set()
    data_attrs: set[str] = set()
    for selector in selectors:
        ids |= set(re.findall(r"#([A-Za-z0-9_-]+)", selector))
        classes |= set(re.findall(r"\.([A-Za-z_][A-Za-z0-9_-]*)", selector))
        data_attrs |= set(re.findall(r"\[(data-[a-z0-9-]+)\]", selector))
    return ids, classes, data_attrs


def _is_external(url: str) -> bool:
    value = url.strip()
    return (
        value.startswith("//")
        or "://" in value
        or value.lower().startswith(("http:", "https:"))
    )


async def _get_film(app_settings: Any) -> str:
    provider = Provider(app_settings)
    app = make_app(app_settings, provider)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/")
        assert response.status_code == 200
        return response.text


def test_film_2_every_name_hero3d_looks_up_exists_in_the_page(
    app_settings,
) -> None:
    """FILM-2: hero3d.js finds every id, class and data attribute it asks for."""

    lookup_ids, lookup_classes, lookup_data = _hero_lookups()
    assert lookup_ids, "no ids collected from hero3d.js"
    assert lookup_classes, "no classes collected from hero3d.js"
    assert lookup_data, "no data attributes collected from hero3d.js"

    html = asyncio.run(_get_film(app_settings))
    page = _scan(html)
    assert lookup_ids <= page.ids, f"missing ids: {lookup_ids - page.ids}"
    assert lookup_classes <= page.classes, (
        f"missing classes: {lookup_classes - page.classes}"
    )
    assert lookup_data <= page.data_attrs, (
        f"missing data attributes: {lookup_data - page.data_attrs}"
    )


def test_film_3_links_to_the_hearing_without_javascript(app_settings) -> None:
    """FILM-3: one click to the hearing in the preloader, header, end, no-WebGL and noscript."""

    html = asyncio.run(_get_film(app_settings))
    page = _scan(html)
    links = page.links
    text = visible_text(html)
    assert links
    assert all(not _within(link, tag="canvas") for link in links)

    preloader_links = [
        link
        for link in links
        if _within(link, element_id="preloader")
        and link["attrs"].get("href") == "/hearing"
    ]
    assert preloader_links
    assert "Go straight to the hearing" in text

    header_links = [
        link
        for link in links
        if _within(link, tag="header") and link["attrs"].get("href") == "/hearing"
    ]
    assert header_links
    assert "To the hearing" in text

    end_links = [
        link
        for link in links
        if "film-begin" in link["attrs"].get("class", "").split()
        and link["attrs"].get("href") == "/hearing#begin-a-hearing"
    ]
    assert end_links
    assert "Begin a hearing" in text

    no_gl_links = [
        link
        for link in links
        if _within(link, element_id="noGl")
        and link["attrs"].get("href") == "/hearing"
    ]
    assert no_gl_links
    assert "Go to the hearing" in text

    noscript_links = [
        link
        for link in links
        if _within(link, tag="noscript") and link["attrs"].get("href") == "/hearing"
    ]
    assert noscript_links
    assert "This film needs WebGL 2." in text


def test_film_4_hearing_and_a_whole_run_work_without_film_assets(
    app_settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FILM-4: /hearing and a run work when the /assets files are missing."""

    empty_film = tmp_path / "film"
    for part in ("assets", "css", "js"):
        (empty_film / part).mkdir(parents=True)
    monkeypatch.setattr(web_app, "FILM_DIR", empty_film)

    provider = Provider(app_settings)
    app = make_app(app_settings, provider)

    async def scenario() -> tuple[str, str, str, list[str]]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            missing = await client.get(
                "/assets/fonts/cormorant-unicase-latin-400-normal.woff2"
            )
            assert missing.status_code == 404
            hearing = await client.get("/hearing")
            assert hearing.status_code == 200
            run_id, run = await start_and_wait(
                app, client, app_settings, token="film-4"
            )
            assert run.state == "complete"
            run_page = await client.get(f"/runs/{run_id}")
            assert run_page.status_code == 200
            status = await client.get(f"/runs/{run_id}/status")
            assert status.status_code == 200
            pages = [hearing.text, run_page.text, status.text]
            return run_id, hearing.text, run_page.text, pages

    run_id, hearing_html, run_html, pages = asyncio.run(scenario())
    assert run_id
    assert "Start the hearing" in visible_text(hearing_html)
    assert "Version 1" in visible_text(run_html)
    for html in pages:
        page = _scan(html)
        for node in page.nodes:
            for name in ("href", "src"):
                value = node["attrs"].get(name, "")
                assert "/js/" not in value, value
                assert "/assets/film" not in value, value
        assert "/assets/film" not in html


def test_film_5_overlay_facts_are_the_agreed_facts_word_for_word() -> None:
    """FILM-5: each overlay fact is the charge sheet's fact, and each of the 8 appears once."""

    content = (FILM_DIR / "js" / "content3d.js").read_text(encoding="utf-8")
    sheet = json.loads(CHARGE_SHEET.read_text(encoding="utf-8"))
    facts = sheet["agreed_facts"]
    assert len(facts) == 8
    matches = re.findall(r"'F(\d+)\. ([^']*)'", content)
    assert matches
    seen: list[int] = []
    for number_text, text in matches:
        number = int(number_text)
        assert 1 <= number <= 8, number_text
        assert text == facts[number - 1], (
            f"F{number} in content3d.js differs from the charge sheet"
        )
        seen.append(number)
    assert sorted(seen) == list(range(1, 9))


def test_film_6_engine_unchanged_and_no_other_host_is_loaded(
    app_settings,
) -> None:
    """FILM-6: engine file hashes match, and nothing is loaded from another host."""

    for relative, expected in FILM_HASHES.items():
        actual = hashlib.sha256((FILM_DIR / relative).read_bytes()).hexdigest()
        assert actual == expected, f"{relative} changed"

    html = asyncio.run(_get_film(app_settings))
    page = _scan(html)
    for node in page.nodes:
        for name in ("href", "src", "srcset", "poster", "data", "action"):
            value = node["attrs"].get(name, "")
            if value:
                assert not _is_external(value), (node["tag"], name, value)

    css_files = [STATIC_DIR / "film-page.css", *sorted((FILM_DIR / "css").glob("*.css"))]
    for path in css_files:
        css = path.read_text(encoding="utf-8")
        for url in re.findall(r"url\(\s*['\"]?([^'\")]+)", css):
            assert not _is_external(url), (path.name, url)
        for target in re.findall(r"@import\s+(?:url\()?['\"]?([^'\");]+)", css):
            assert not _is_external(target), (path.name, target)

    allowed_text_urls = {
        "http://www.w3.org/1999/xhtml",
        "https://jcgt.org/published/0007/04/01/",
    }
    for path in sorted((FILM_DIR / "js").rglob("*.js")):
        script = path.read_text(encoding="utf-8")
        assert set(re.findall(r"https?://[^\s'\"`)]+", script)) <= allowed_text_urls
        for spec in re.findall(
            r"(?:\bfrom|\bimport\s*\()\s*['\"]([^'\"]+)['\"]", script
        ):
            assert not _is_external(spec), (path.name, spec)
        for call in re.findall(
            r"(?:fetch|loadTexture|Audio|Worker)\(\s*['\"`]([^'\"`]+)", script
        ):
            assert not _is_external(call), (path.name, call)
        for assigned in re.findall(
            r"\.(?:src|href)\s*=\s*['\"`]([^'\"`]+)", script
        ):
            assert not _is_external(assigned), (path.name, assigned)


def test_policy_header_same_on_film_and_hearing_and_no_inline_style_or_script(
    app_settings,
) -> None:
    """CSP is unchanged on /, and film.html has no inline style or script."""

    async def scenario() -> tuple[httpx.Response, httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get("/"), await client.get("/hearing")

    film, hearing = asyncio.run(scenario())
    assert film.status_code == 200
    assert hearing.status_code == 200
    assert film.headers["content-security-policy"] == CSP_VALUE
    assert (
        film.headers["content-security-policy"]
        == hearing.headers["content-security-policy"]
    )
    html = film.text
    assert not re.search(r"<style\b", html, re.IGNORECASE)
    assert "<base" not in html.lower()
    assert "data:" not in html.lower()
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", html, re.DOTALL | re.I)
    assert scripts
    for attrs, body in scripts:
        assert 'src="/js/hero3d.js"' in attrs
        assert body.strip() == ""
    page = _scan(html)
    for node in page.nodes:
        assert "style" not in node["attrs"], (node["tag"], node["attrs"])


def test_addresses_film_hearing_assets_links_and_icon(app_settings) -> None:
    """Addresses: / film, /hearing start, mounts, start-page links and icon."""

    async def scenario() -> dict[str, httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            pages = {
                "film": await client.get("/"),
                "hearing": await client.get("/hearing"),
                "refused": await client.post(
                    "/runs", data={"sheet": "{}", "version": "1", "start_token": "x"}
                ),
                "unknown": await client.get("/runs/no-such-run"),
                "font": await client.get(
                    "/assets/fonts/cormorant-unicase-latin-400-normal.woff2"
                ),
                "css": await client.get("/css/film.css"),
                "js": await client.get("/js/hero3d.js"),
                "sources": await client.get("/SOURCES.md"),
                "film_sources": await client.get("/film/SOURCES.md"),
                "icon": await client.get("/static/icon.svg"),
            }
            return pages

    pages = asyncio.run(scenario())
    assert pages["film"].status_code == 200
    assert pages["hearing"].status_code == 200
    assert pages["refused"].status_code == 400
    assert "Start the hearing" in visible_text(pages["hearing"].text)
    assert "Start the hearing" in visible_text(pages["refused"].text)
    for key in ("font", "css", "js", "icon"):
        assert pages[key].status_code == 200, key
    assert pages["sources"].status_code == 404
    assert pages["film_sources"].status_code == 404
    assert "Go to the start page" in visible_text(pages["unknown"].text)
    assert 'href="/hearing"' in pages["unknown"].text
    for key in ("film", "hearing", "refused"):
        assert 'href="/static/icon.svg"' in pages[key].text
        assert 'rel="icon"' in pages[key].text
    icon = pages["icon"].text.lower()
    assert "#0f0b08" in icon and "#fbf8ee" in icon
    assert pages["film"].text.lstrip().lower().startswith("<!doctype html>")
    assert 'class="is-loading"' in pages["film"].text
    assert 'The<br>Tribunal</a>' in pages["hearing"].text


def test_film_page_markup_head_and_required_parts(app_settings) -> None:
    """The film page has the exact structure, text and names the engine expects."""

    html = asyncio.run(_get_film(app_settings))
    page = _scan(html)
    head = html.split("</head>", 1)[0]
    assert '<html lang="en">' in html
    assert "<title>The Tribunal</title>" in head
    assert 'name="description"' in head
    assert 'name="viewport"' in head
    assert 'name="theme-color" content="#0f0b08"' in head
    assert 'href="/static/icon.svg"' in head
    preload_hrefs = re.findall(
        r'<link[^>]+rel="preload"[^>]+href="([^"]+)"', head
    )
    if not preload_hrefs:
        preload_hrefs = re.findall(
            r'<link[^>]+href="([^"]+)"[^>]+rel="preload"', head
        )
    assert preload_hrefs == [
        "/assets/fonts/cormorant-unicase-latin-400-normal.woff2",
        "/assets/fonts/geist-latin-300-normal.woff2",
    ]
    assert len(re.findall(r'<link[^>]+rel="preload"[^>]+crossorigin', head)) == 2
    style_hrefs = re.findall(
        r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', head
    )
    if not style_hrefs:
        style_hrefs = re.findall(
            r'<link[^>]+href="([^"]+)"[^>]+rel="stylesheet"', head
        )
    assert style_hrefs == [
        "/css/film.css",
        "/css/film-responsive.css",
        "/static/film-page.css",
    ]
    assert head.index(preload_hrefs[0]) < head.index(style_hrefs[0])
    assert '<script type="module" src="/js/hero3d.js"></script>' in html
    assert html.rstrip().endswith("</body>\n</html>") or html.rstrip().endswith(
        "</body></html>"
    )
    assert html.index('id="preloader"') < html.index('id="stage"')
    assert html.index('id="stage"') < html.index('id="overlay"')
    assert html.index('id="overlay"') < html.index('id="cursor"')
    assert html.index('id="cursor"') < html.index('id="top"')
    assert html.index('id="top"') < html.index('id="noGl"')
    assert html.index('id="noGl"') < html.index("<noscript>")
    assert html.index("<noscript>") < html.index('<script type="module"')

    for element_id in (
        "preloader",
        "preFrame",
        "preEnter",
        "enterBtn",
        "preCount",
        "preStatus",
        "preHint",
        "stage",
        "gl",
        "logo",
        "card",
        "cardImg",
        "cardCap",
        "titles",
        "bodies",
        "centers",
        "againBtn",
        "rail",
        "hint",
        "hintWord",
        "overlay",
        "ovClose",
        "ovYear",
        "ovTitle",
        "ovLabel",
        "ovImg",
        "ovText",
        "ovNote",
        "cursor",
        "top",
        "noGl",
    ):
        assert element_id in page.ids, element_id

    text = visible_text(html)
    for expected in (
        "Case TRB-JS-001",
        "Go straight to the hearing",
        "Enter",
        "000",
        "Rising",
        "Best on a large screen. Scroll slowly.",
        "To the hearing",
        "Watch again",
        "Begin a hearing",
        "I, The queen: facts 1 and 8",
        "I/III — Noon",
        "The queen",
        "II/III — Storm",
        "The burning",
        "III/III — Moonrise",
        "The killing",
        "Click to read",
        "step inside",
        "Close",
        "(Esc)",
        "Please do not touch!",
        "This film needs WebGL 2.",
        "The facts are the agreed facts of the charge sheet. "
        "The painting is not a scene from the series.",
    ):
        assert expected in text, expected

    preloader = next(n for n in page.nodes if n["attrs"].get("id") == "preloader")
    assert preloader["attrs"].get("role") == "status"
    assert preloader["attrs"].get("aria-live") == "polite"
    overlay = next(n for n in page.nodes if n["attrs"].get("id") == "overlay")
    assert overlay["attrs"].get("role") == "dialog"
    assert overlay["attrs"].get("aria-modal") == "true"
    assert overlay["attrs"].get("aria-labelledby") == "ovTitle"
    assert "hidden" in overlay["attrs"]
    card = next(n for n in page.nodes if n["attrs"].get("id") == "card")
    assert card["attrs"].get("aria-label") == "Read the agreed facts of this chapter"
    logo = next(n for n in page.nodes if n["attrs"].get("id") == "logo")
    assert logo["attrs"].get("href") == "#top"
    assert logo["attrs"].get("aria-label") == "The Tribunal, back to the start"
    assert logo["attrs"].get("class") == "header__logo display"
    rail_buttons = [
        n
        for n in page.nodes
        if n["tag"] == "button"
        and "rail__item" in n["attrs"].get("class", "").split()
    ]
    assert [n["attrs"].get("data-chapter") for n in rail_buttons] == ["0", "1", "2"]
    thumbs = [
        n["attrs"].get("src")
        for n in page.nodes
        if n["tag"] == "img"
        and "rail__thumb" in n["attrs"].get("class", "").split()
    ]
    assert thumbs == [
        "/assets/paintings/consummation-thumb.webp",
        "/assets/paintings/destruction-thumb.webp",
        "/assets/paintings/desolation-thumb.webp",
    ]
    sound_buttons = [
        n for n in page.nodes if "data-sound-toggle" in n["attrs"]
    ]
    assert len(sound_buttons) == 3
    for button in sound_buttons:
        assert button["tag"] == "button"
        assert button["attrs"].get("type") == "button"
        assert button["attrs"].get("aria-pressed") == "true"
        assert {"sound", "caps"} <= set(button["attrs"].get("class", "").split())
    assert any(
        "sound--overlay" in b["attrs"].get("class", "").split()
        for b in sound_buttons
    )
    assert html.count("data-sound-label") == 3
    assert html.count("data-sound-toggle") == 3
    sound_markup = re.findall(
        r"<button[^>]*data-sound-toggle[^>]*>.*?</button>", html, re.DOTALL
    )
    assert len(sound_markup) == 3
    for markup in sound_markup:
        assert 'class="sound__bars" aria-hidden="true"' in markup
        assert markup.count("<i></i>") == 6
        assert "Sound [on]" in markup
    circles = [n for n in page.nodes if n["tag"] == "circle"]
    assert any(
        c["attrs"].get("class") == "cursor__ring"
        and c["attrs"].get("r") == "7.75"
        and c["attrs"].get("stroke") == "#FBF8EE"
        and c["attrs"].get("stroke-opacity") == "0.25"
        and c["attrs"].get("stroke-width") == "0.5"
        for c in circles
    )
    assert any(
        c["attrs"].get("class") == "cursor__dot"
        and c["attrs"].get("fill") == "#FBF8EE"
        and c["attrs"].get("r") == "2"
        for c in circles
    )
    svg = next(
        n for n in page.nodes if n["tag"] == "svg" and n["attrs"].get("fill") == "none"
    )
    assert svg["attrs"].get("viewbox") == "0 0 16 16"
    cursor_cross = [
        n
        for n in page.nodes
        if n["tag"] == "img"
        and n["attrs"].get("src") == "/assets/ui/cursor-cross.svg"
    ]
    assert len(cursor_cross) == 1
    assert cursor_cross[0]["attrs"].get("width") == "9"
    assert cursor_cross[0]["attrs"].get("height") == "9"
    assert cursor_cross[0]["attrs"].get("alt") == ""
    assert 'href="/hearing#begin-a-hearing"' in html
    assert 'href="/hearing"' in html
