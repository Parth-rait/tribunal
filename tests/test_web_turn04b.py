from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import (
    ALL_IDS,
    KEY,
    Provider,
    card_for,
    completion,
    make_app,
    post_start,
    run_id_from,
    sheet_dict,
    sheet_text,
    start_and_wait,
    visible_text,
)

from tribunal.settings import load_settings
from tribunal.web.views import format_time

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def test_turn04b_fault_1_poll_replaces_only_changed_cards_and_reloads_once(
    app_settings,
) -> None:
    """Fault 1: compare data-role-state, leave unchanged cards, reload once."""

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, _ = await start_and_wait(
                app, client, app_settings, token="fault-1"
            )
            page = await client.get(f"/runs/{run_id}")
            assert page.status_code == 200
            return page.text

    html = asyncio.run(scenario())
    for role_id in ALL_IDS:
        assert f'data-role-id="{role_id}"' in card_for(html, role_id)
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "data-role-state" in script
    assert "data-role-id" in script
    assert 'getAttribute("data-role-state")' in script
    assert "replaceChild" in script or "replaceWith" in script
    assert "region.replaceChildren" not in script
    assert "region.replaceChildren(" not in script
    assert "window.location.reload" in script
    assert "reloading" in script
    assert "3000" in script


def test_turn04b_fault_2_cross_site_posts_are_refused_with_403_sentence(
    app_settings,
) -> None:
    """Fault 2: refuse cross-site POSTs; allow same-origin, none, and no headers."""

    async def post_with(
        headers: dict[str, str], path: str = "/runs", *, data: dict[str, str] | None = None
    ) -> tuple[httpx.Response, Provider]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            payload = data or {
                "sheet": sheet_text(app_settings),
                "version": "3",
                "start_token": "fault-2",
            }
            response = await client.post(path, data=payload, headers=headers)
            return response, provider

    refused_cases = [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "http://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "", "Origin": "http://evil.example"},
    ]
    for headers in refused_cases:
        response, provider = asyncio.run(post_with(headers))
        assert response.status_code == 403, headers
        sentence = response.text.strip()
        assert sentence.endswith(".")
        assert "refused" in sentence.lower()
        assert provider.requests == []

    response, _ = asyncio.run(
        post_with({"Sec-Fetch-Site": "cross-site"}, path="/runs/missing/other", data={})
    )
    assert response.status_code == 403

    allowed_cases = [
        {"Sec-Fetch-Site": "same-origin"},
        {"Sec-Fetch-Site": "none"},
        {"Origin": "http://test", "Host": "test"},
        {},
    ]
    for headers in allowed_cases:
        response, provider = asyncio.run(post_with(headers))
        assert response.status_code == 400, headers
        assert provider.model_requests == []


def test_turn04b_fault_3_create_app_sets_one_stderr_info_handler(
    app_settings,
) -> None:
    """Fault 3: create_app gives logger tribunal one stderr handler at INFO."""

    logger = logging.getLogger("tribunal")
    root = logging.getLogger()
    old_handlers = list(logger.handlers)
    old_level = logger.level
    root_handlers = list(root.handlers)
    old_propagate = logger.propagate
    try:
        logger.handlers = []
        provider = Provider(app_settings)
        make_app(app_settings, provider)
        assert len(logger.handlers) == 1
        handler = logger.handlers[0]
        assert isinstance(handler, logging.StreamHandler)
        assert handler.stream is sys.stderr
        assert handler.level == logging.INFO
        assert logger.level == logging.INFO
        assert list(root.handlers) == root_handlers

        sentinel = logging.NullHandler()
        logger.handlers = [sentinel]
        make_app(app_settings, provider)
        assert logger.handlers == [sentinel]
        assert list(root.handlers) == root_handlers
    finally:
        logger.handlers = old_handlers
        logger.setLevel(old_level)
        logger.propagate = old_propagate


def test_turn04b_fault_3_attempt_line_reaches_stderr(app_settings, capsys) -> None:
    """Fault 3 / LOG-1: the attempt line is written to standard error."""

    logger = logging.getLogger("tribunal")
    old_handlers = list(logger.handlers)
    old_level = logger.level
    try:
        logger.handlers = []
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)

        async def scenario() -> None:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                await start_and_wait(app, client, app_settings, token="fault-3")

        asyncio.run(scenario())
        err = capsys.readouterr().err
        assert "attempt role=jon-snow" in err
        assert "outcome=ok" in err
    finally:
        logger.handlers = old_handlers
        logger.setLevel(old_level)


def test_turn04b_fault_4_unrelated_refusals_have_no_credit_note(
    app_settings,
) -> None:
    """Fault 4: the credit note is not added below unrelated refusals."""

    async def scenario(sheet: str | None = None, version: Any = 1) -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await post_start(
                client,
                app_settings,
                version=version,
                token="fault-4",
                sheet=sheet,
            )
            assert response.status_code == 400
            return visible_text(response.text)

    broken = json.dumps(
        {k: v for k, v in sheet_dict(app_settings).items() if k != "question"}
    )
    for text in (
        asyncio.run(scenario(sheet=broken)),
        asyncio.run(scenario(sheet=sheet_text(app_settings, case_id="TRB-JS-999"))),
        asyncio.run(scenario(version=3)),
    ):
        assert "credit" not in text.lower()
        assert "05:30" not in text

    missing = asyncio.run(
        scenario_without_credit(app_settings)
    )
    assert "The app could not check how much credit is left" in missing
    assert "05:30" not in missing


async def scenario_without_credit(app_settings) -> str:
    provider = Provider(app_settings, credit=None)
    app = make_app(app_settings, provider)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await post_start(
            client, app_settings, token="fault-4-credit-unknown"
        )
        assert response.status_code == 400
        return visible_text(response.text)


def test_turn04b_fault_4_busy_refusal_has_no_credit_note(app_settings) -> None:
    """Fault 4: another working run refusal has no credit note."""

    async def scenario() -> str:
        started = asyncio.Event()
        gate = asyncio.Event()

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow" and count == 1:

                async def wait() -> None:
                    started.set()
                    await gate.wait()
                    return None

                return wait()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await post_start(client, app_settings, token="fault-4-busy-1")
            assert first.status_code == 303
            first_id = run_id_from(first)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            second = await post_start(client, app_settings, token="fault-4-busy-2")
            assert second.status_code == 400
            gate.set()
            await app.state.workflow.wait(first_id)
            return visible_text(second.text)

    text = asyncio.run(scenario())
    assert "Another run is working now." in text
    assert "credit" not in text.lower()
    assert "05:30" not in text


def test_turn04b_fault_5_finished_run_has_no_story_example_story_once_folded(
    app_settings,
) -> None:
    """Fault 5: finished run omits the story; example shows it once, folded."""

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="fault-5"
            )
            assert run.state == "complete"
            run_page = await client.get(f"/runs/{run_id}")
            example = await client.get("/example")
            assert run_page.status_code == 200
            assert example.status_code == 200
            return run_page.text, example.text

    run_html, example_html = asyncio.run(scenario())
    assert "The Throne Room" not in run_html
    assert "Daenerys Targaryen had broken chains" not in run_html
    assert example_html.count("The Throne Room") == 1
    match = re.search(
        r'<details class="example-story">(.*?)</details>',
        example_html,
        re.DOTALL,
    )
    assert match is not None
    assert "<summary>The story</summary>" in match.group(1)
    assert "The Throne Room" in match.group(1)
    assert not re.search(r'<details class="example-story"[^>]*open', example_html)


def test_turn04b_fault_6_times_keep_server_text_and_script_localises(
    app_settings,
) -> None:
    """Fault 6: server <time> text stays; script formats local hours/minutes."""

    async def scenario() -> tuple[str, Any]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="fault-6"
            )
            page = await client.get(f"/runs/{run_id}")
            assert page.status_code == 200
            return page.text, run

    html, run = asyncio.run(scenario())
    assert "<time datetime=" in html
    assert format_time(run.started_at) in html
    assert "UTC" in html
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert 'querySelectorAll("time[datetime]")' in script
    assert "toLocaleTimeString" in script
    assert 'hour: "2-digit"' in script
    assert 'minute: "2-digit"' in script
    assert "element.title" in script
    assert "toLocaleDateString" in script


def test_turn04b_look_start_page_opening_steps_story_people_form(
    app_settings,
) -> None:
    """Turn 4b look: opening, embers, steps, story links, people, version cards."""

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get("/hearing")
            assert page.status_code == 200
            data = sheet_dict(app_settings)
            data.pop("question")
            refused = await client.post(
                "/runs",
                data={
                    "sheet": json.dumps(data),
                    "version": "1",
                    "start_token": "look-refused",
                },
            )
            assert refused.status_code == 400
            return page.text, refused.text

    html, refused = asyncio.run(scenario())
    text = visible_text(html)
    assert "The Tribunal, case TRB-JS-001" in text
    assert "Begin a hearing" in text
    assert 'href="#begin-a-hearing"' in html
    assert 'href="/example"' in html
    assert "Read a finished hearing" in text
    embers = re.findall(r'class="ember"', html)
    assert 1 <= len(embers) <= 12
    assert 'style="' not in html
    assert "Four argue" in text and "Three judge alone" in text and "You decide" in text
    assert "never combines the rulings" in text
    assert 'href="#fact-F8"' in html
    assert 'id="fact-F8"' in html
    assert "The Throne Room" in text
    for advocate in app_settings.roles.advocates:
        assert advocate.name in text
        assert f">{advocate.name}<" in html
    assert "Defence" in text and "Prosecution" in text
    for judge in app_settings.roles.judges:
        assert judge.name in text
    assert "Begin a hearing" in html
    assert len(re.findall(r'class="version-card[ "]', html)) == 2
    assert "Version 1" in text
    assert re.search(r'id="version-1"[^>]*checked', html)
    assert "Chosen" in text
    assert "Change the charge sheet" in text
    assert '<textarea id="sheet"' in html
    assert re.search(r'<details class="sheet-json"[^>]*open', refused)

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    assert "min-height: 100vh" in css or "min-height: 100svh" in css
    assert "@keyframes ember-rise" in css
    assert "radial-gradient" in css
    assert "prefers-reduced-motion: reduce" in css
    assert "counter-increment: chapter" in css
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in css
    assert ".version-card:has(input:checked)" in css
    assert ".chosen-mark" in css
    assert "border: 2px solid var(--text)" in css
    assert "border-style: double" not in css


def test_turn04b_look_run_page_seals_speaking_verdicts_evidence_record(
    app_settings,
) -> None:
    """Turn 4b look: seals, raven line, verdicts, evidence row, open record."""

    async def working_scenario() -> tuple[str, str]:
        started = asyncio.Event()
        gate = asyncio.Event()

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow" and count == 1:

                async def wait() -> None:
                    started.set()
                    await gate.wait()
                    return None

                return wait()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await post_start(client, app_settings, token="look-run-work")
            assert first.status_code == 303
            run_id = run_id_from(first)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            page = await client.get(f"/runs/{run_id}")
            status = await client.get(f"/runs/{run_id}/status")
            gate.set()
            await app.state.workflow.wait(run_id)
            return page.text, status.text

    working_html, status_html = asyncio.run(working_scenario())
    for html in (working_html, status_html):
        assert 'class="raven-says"' in html
        assert 'data-live="raven"' in html
        assert 'role="status"' in html
        assert "still writing" in html or "All four are writing" in html
        assert "usually about a minute, at most 10" in html
        assert html.count('class="seal ') == 7
        assert 'data-role-state="working"' in html
        assert '<ol class="phases"' in html
        assert 'data-role-id="mascot-wolf"' in html
    assert "seal-working" in status_html

    async def finished_scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, _ = await start_and_wait(
                app, client, app_settings, token="look-run-done"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text

    finished_html = asyncio.run(finished_scenario())
    assert "question-first" in finished_html
    assert "question-rest" in finished_html
    assert finished_html.count('class="verdict"') == 3
    assert 'class="principle"' in finished_html
    assert '<details class="record-fold"' not in finished_html
    assert 'class="view record"' in finished_html
    assert 'class="evidence-row"' in finished_html
    assert '<summary>F1</summary>' in finished_html
    assert "Jon Snow" in finished_html

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    assert "seal-working" in css
    assert "seal-failed" in css and "seal-not-run" in css
    assert "rotate(-38deg)" in css
    assert "@keyframes seal-glow" in css
    assert ".seal-done" in css
    assert "text-transform: uppercase" in css
    assert ".principle" in css
    assert "font-style: normal" in css
    assert "font-style: italic" not in css
    assert "font-weight: 400" in css
    assert "font-size: 1.2rem" in css
    assert ".evidence-row" in css and "display: flex" in css
    assert "max-width: 70ch" in css
    assert ".record-fold" in css
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in css


def test_turn04b_look_record_open_when_incomplete(app_settings) -> None:
    """Turn 4b look: record is open when the run is incomplete."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content="not json",
            )
        return None

    async def scenario() -> str:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="look-incomplete"
            )
            assert run.state == "incomplete"
            page = await client.get(f"/runs/{run_id}")
            return page.text

    html = asyncio.run(scenario())
    assert 'class="view record"' in html
    assert "Who took part" in html
    assert 'class="record"' in html
    assert '<details class="record-fold"' not in html
