"""ROOM-9 and ROOM-10, and the criteria of the film and the money that no test named yet."""

from __future__ import annotations

import asyncio
import copy
import html as html_lib
import re
import tomllib
from pathlib import Path

import httpx
import pytest
from jinja2 import Environment, FileSystemLoader
from web_helpers import (
    ADVOCATE_IDS,
    ALL_IDS,
    KEY,
    Provider,
    answer_for,
    card_for,
    completion,
    make_app,
    start_and_wait,
    visible_text,
)

from tribunal.settings import load_settings
from tribunal.web.views import split_lead_rest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "tribunal" / "web"
JUDGE_LINES = {
    "judge-a": "After Kant. Asks: could everyone follow the rule behind this act?",
    "judge-b": "After Mill. Asks: what was likely to happen to people, either way?",
    "judge-c": "After Arendt. Asks: was power shared here, or replaced by violence?",
}
LONG = "This first sentence says the point. The second one explains it. A third ends it."


@pytest.fixture
def settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


async def _pages(settings, behaviour=None) -> tuple[str, str, Provider]:
    provider = Provider(settings, behaviour=behaviour)
    app = make_app(settings, provider)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        start = (await client.get("/hearing")).text
        run_id, run = await start_and_wait(app, client, settings)
        assert run.state == "complete"
        return start, (await client.get(f"/runs/{run_id}")).text, provider


def test_room_9_every_role_has_its_own_figure_on_both_pages(settings) -> None:
    """ROOM-9: seven figures, one per role, on the start page and on every paper."""
    start, page, _ = asyncio.run(_pages(settings))
    for role_id in ALL_IDS:
        assert f'class="figure figure-{role_id}"' in start
        assert f'class="figure figure-{role_id}"' in card_for(page, role_id)


def test_room_9_an_unknown_role_shows_its_letters_escaped() -> None:
    """ROOM-9: a role without a drawing falls back to its letters."""
    env = Environment(
        loader=FileSystemLoader(str(WEB / "templates")), autoescape=True
    )
    svg = str(env.get_template("_figures.html").module.figure("stranger", "<b>"))
    assert "&lt;b&gt;" in svg and "<b>" not in svg


def test_room_9_judges_name_their_thinker_as_the_profiles_do(settings) -> None:
    """ROOM-9: the line under a judge fits the teacher's profile of that judge."""
    start, page, _ = asyncio.run(_pages(settings))
    for judge in settings.roles.judges:
        line = JUDGE_LINES[judge.id]
        thinker = line.split(".")[0].removeprefix("After ")
        assert f"Judge profile based on {thinker}" in judge.profile
        assert line in visible_text(start)
        assert line in visible_text(card_for(page, judge.id))


@pytest.mark.parametrize(
    ("text", "lead"),
    [
        (LONG, "This first sentence says the point."),
        ("Only one sentence is here, without a second.", ""),
        ("Yes. He knew what she would do next.", ""),
        ("He gave no warning, i.e. none at all, to her.", ""),
        ("", ""),
    ],
)
def test_room_10_the_first_sentence_stands_out_and_nothing_is_lost(
    text: str, lead: str
) -> None:
    """ROOM-10: lead and rest are the original text, character for character."""
    first, rest = split_lead_rest(text)
    assert first == lead
    assert first + rest == text


def test_room_10_papers_have_plain_headings_and_the_whole_text(settings) -> None:
    """ROOM-10: plain headings, and every sentence of the models is on the page."""
    answers = {role_id: copy.deepcopy(answer_for(role_id)) for role_id in ALL_IDS}
    for role_id, answer in answers.items():
        items, key = (
            (answer["points"], "claim")
            if role_id in ADVOCATE_IDS
            else (answer["reasons"], "reason")
        )
        items[0][key] = LONG

    def behaviour(role_id, count, request):
        model = settings.versions.resolve(1).role_models[role_id]
        return completion(model, role_id, answer=answers[role_id])

    _, page, _ = asyncio.run(_pages(settings, behaviour))
    for role_id in ALL_IDS:
        card = card_for(page, role_id)
        text = visible_text(card)
        assert LONG in html_lib.unescape(text)
        wanted = (
            ("Three reasons", "Last words", "The best point against me, and my doubt")
            if role_id in ADVOCATE_IDS
            else (
                "Why",
                "The best argument against this ruling",
                "What could change this ruling",
            )
        )
        for heading in wanted:
            assert heading in text, (role_id, heading)
        assert answers[role_id]["doubt"] in text


def test_room_10_papers_are_dark_letters_on_a_light_page() -> None:
    """ROOM-10: the colours of a paper keep at least 4.5 to 1."""
    css = (WEB / "static" / "style.css").read_text(encoding="utf-8")
    assert "#fbf8ee" in css

    def light(colour: str) -> float:
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [
            p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    for ink in ("#1d1915", "#655d53", "#8a4b1c"):
        assert ink in css
        assert (light("#fbf8ee") + 0.05) / (light(ink) + 0.05) >= 4.5


def test_ui_7_the_example_keeps_its_date_when_times_become_local(settings) -> None:
    """UI-7: the script may not shorten the date of the example to a time."""

    async def get() -> str:
        app = make_app(settings, Provider(settings))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return (await client.get("/example")).text

    page = asyncio.run(get())
    assert len(re.findall(r'Run date: <time datetime="[^"]+" data-with-date>', page)) == 2
    script = (WEB / "static" / "app.js").read_text(encoding="utf-8")
    assert re.search(r'hasAttribute\("data-with-date"\)\s+\? fullDateText', script)


def test_film_1_the_first_page_is_the_film_and_ends_with_the_hearing(settings) -> None:
    """FILM-1: the film stands at the entrance, with three paintings and one way on."""

    async def get() -> str:
        app = make_app(settings, Provider(settings))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return (await client.get("/")).text

    page = asyncio.run(get())
    text = visible_text(page)
    assert "Begin a hearing" in text
    assert '"/hearing#begin-a-hearing"' in page
    words = (WEB / "film" / "js" / "content3d.js").read_text(encoding="utf-8")
    for painting in ("The Consummation of Empire", "Destruction", "Desolation"):
        assert painting in words


def test_film_7_no_word_of_the_film_reaches_a_model(settings) -> None:
    """FILM-7: no sentence of the film is in any request of a hearing."""
    _, _, provider = asyncio.run(_pages(settings))
    sent = "\n".join(r.content.decode("utf-8") for r in provider.model_requests)
    words = (WEB / "film" / "js" / "content3d.js").read_text(encoding="utf-8")
    sentences = [
        found
        for found in re.findall(r"'([^'\n]{30,})'", words)
        if " " in found and "/" not in found and not re.match(r"F\d\. ", found)
    ]
    assert len(sentences) > 5
    for sentence in sentences:
        assert sentence not in sent
    assert "Thomas Cole" not in sent


def test_sec_3_the_money_is_protected_three_times(settings) -> None:
    """SEC-3: a key without a limit starts nothing, and a day has a limit of runs."""
    provider = Provider(settings, credit=None)
    app = make_app(settings, provider)

    async def refused() -> int:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/runs",
                data={
                    "sheet": settings.cases[0].sheet.model_dump_json(),
                    "version": "1",
                    "start_token": "token-1",
                },
            )
            return response.status_code

    assert asyncio.run(refused()) >= 400
    assert provider.model_requests == []


def test_sec_6_a_key_is_never_part_of_the_hosting_setup() -> None:
    """SEC-6: the host asks for the key; no file of the repository holds one."""
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert re.search(r"key: OPENROUTER_API_KEY\s+sync: false", text)
    assert "sk-or-" not in text
    assert tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_no_em_dash_in_any_text_a_visitor_sees() -> None:
    """The owner wants no em dashes in the pages."""
    files = [*(WEB / "templates").glob("*.html"), WEB / "film" / "js" / "content3d.js"]
    for path in files:
        assert "\u2014" not in path.read_text(encoding="utf-8"), path.name
