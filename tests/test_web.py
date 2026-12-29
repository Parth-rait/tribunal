from __future__ import annotations

import asyncio
import copy
import html as html_lib
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import (
    ADVOCATE_ANSWER,
    ADVOCATE_IDS,
    ALL_IDS,
    JUDGE_ANSWER,
    JUDGE_IDS,
    KEY,
    Provider,
    answer_for,
    card_for,
    completion,
    make_app,
    post_start,
    run_id_from,
    sheet_text,
    start_and_wait,
    visible_text,
    with_event,
)

from tribunal.evidence import Event
from tribunal.settings import load_settings
from tribunal.web.middleware import BodyLimitMiddleware
from tribunal.web.views import format_time

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _split_verdicts(role_id: str) -> dict[str, Any]:
    data = answer_for(role_id)
    if role_id == "judge-a":
        data["verdict"] = "JUSTIFIED"
    elif role_id == "judge-b":
        data["verdict"] = "NOT JUSTIFIED"
    elif role_id == "judge-c":
        data["verdict"] = "JUSTIFIED"
    return data


def test_start_page_shows_question_story_numbered_sheet_versions_and_start(
    app_settings,
) -> None:
    """Start page: question, story, foldable numbered sheet, JSON, versions, start."""

    sheet = app_settings.cases[0].sheet

    async def scenario() -> tuple[str, str, Provider]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.get("/hearing")
            second = await client.get("/hearing")
            assert first.status_code == 200
            assert second.status_code == 200
            return first.text, second.text, provider

    html, second_html, provider = asyncio.run(scenario())
    text = visible_text(html)
    assert sheet.question in text
    assert "The Throne Room" in text
    assert "Daenerys Targaryen had broken chains." in text
    order = [
        html.index("Was Jon Snow justified in killing Daenerys Targaryen on purpose?"),
        html.index("Judge this by what he knew at that moment"),
        html.index("Open the charge sheet"),
        html.index('id="sheet"'),
        html.index('id="version-1"'),
        html.index("Start the hearing"),
        html.index("The Throne Room"),
    ]
    assert order == sorted(order)
    details = re.search(r"<details class=\"sheet\">(.*?)</details>", html, re.DOTALL)
    assert details is not None
    assert details.group(1).count('class="fact-number"') == len(sheet.agreed_facts)
    for number, fact in enumerate(sheet.agreed_facts, start=1):
        assert f'<span class="fact-number">F{number}</span>' in details.group(1)
        assert fact in visible_text(details.group(1))
    facts = re.search(r"<ul class=\"facts\">(.*?)</ul>", details.group(1), re.DOTALL)
    assert facts is not None
    assert facts.group(1).count("<li>") == len(sheet.agreed_facts)
    textarea = re.search(
        r'<textarea id="sheet"[^>]*>(.*?)</textarea>', html, re.DOTALL
    )
    assert textarea is not None
    assert json.loads(html_lib.unescape(textarea.group(1))) == sheet.model_dump(
        mode="json"
    )
    for number in (1, 2):
        resolved = app_settings.versions.resolve(number)
        assert resolved.label in text
        assert f'name="version" value="{number}"' in html
    assert "One model plays all seven roles." in text
    assert "7 different models play one role each." in text
    assert 'name="start_token"' in html
    first_token = re.search(
        r'name="start_token" value="([^"]+)"', html
    ).group(1)
    second_token = re.search(
        r'name="start_token" value="([^"]+)"', second_html
    ).group(1)
    assert first_token.strip() and second_token.strip()
    assert first_token != second_token
    assert provider.requests == []


def test_ui_1_three_verdicts_stand_side_by_side_with_equal_weight(
    app_settings,
) -> None:
    """UI-1: 3 judges side by side in one equal-weight row, with no sum."""

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id in JUDGE_IDS:
                return completion(
                    json.loads(request.content)["model"],
                    role_id,
                    answer=_split_verdicts(role_id),
                )
            return None

        provider.behaviour = behaviour
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="token-ui-1"
            )
            assert run.state == "complete"
            response = await client.get(f"/runs/{run_id}")
            assert response.status_code == 200
            return response.text, (STATIC_DIR / "style.css").read_text(
                encoding="utf-8"
            )

    html, css = asyncio.run(scenario())
    cards = [card_for(html, judge_id) for judge_id in JUDGE_IDS]
    assert all('class="role role-judge"' in card for card in cards)
    assert html.count('<div class="judges">') == 1
    assert html.count('class="verdict"') == 3
    assert "JUSTIFIED" in cards[0] and "NOT JUSTIFIED" in cards[1]
    assert "JUSTIFIED" in cards[2]
    assert html.index('data-role-id="judge-a"') < html.index(
        'data-role-id="judge-b"'
    ) < html.index('data-role-id="judge-c"')
    assert ".judges" in css
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in css
    assert "class=\"role role-judge verdict-justified\"" not in html
    assert "verdict-justified" not in css
    assert "verdict-not-justified" not in css


def test_ui_2_each_argument_shows_advocate_and_side_from_settings(
    app_settings,
) -> None:
    """UI-2: every argument names its advocate and side from role data."""

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="token-ui-2"
            )
            assert run.state == "complete"
            page = await client.get(f"/runs/{run_id}")
            return page.text

    html = asyncio.run(scenario())
    for advocate in app_settings.roles.advocates:
        card = card_for(html, advocate.id)
        assert advocate.name in card
        side_line = {
            "defence": "For the defence",
            "prosecution": "For the prosecution",
        }[advocate.side]
        assert side_line in card
        assert f"Position from {advocate.id}." in card
        assert f"Claim from {advocate.id}." in card
    assert html.count(">Defence<") >= 1
    assert html.count(">Prosecution<") >= 1


def test_ui_3_working_page_confirms_run_shows_all_roles_and_changed_times(
    app_settings,
) -> None:
    """UI-3: within 20 s the page says working, shows all 7 roles and times."""

    async def scenario() -> tuple[str, str, str, str]:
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
            response = await post_start(
                client, app_settings, token="token-ui-3"
            )
            assert response.status_code == 303
            run_id = run_id_from(response)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            page = await client.get(f"/runs/{run_id}")
            status = await client.get(f"/runs/{run_id}/status")
            assert page.status_code == 200
            assert status.status_code == 200
            gate.set()
            await app.state.workflow.wait(run_id)
            finished = await client.get(f"/runs/{run_id}")
            run = app.state.workflow.register.get(run_id)
            assert run is not None
            return page.text, status.text, finished.text, run.state

    working_html, status_html, finished_html, final_state = asyncio.run(scenario())
    for role_id in ALL_IDS:
        card = card_for(working_html, role_id)
        assert f'data-role-id="{role_id}"' in card
        assert "State:" in card
        assert "Last changed:" in card
        assert "UTC" in card
    assert "The hearing is working" in working_html
    assert "Run state: arguing" in working_html
    assert "working" in visible_text(working_html) or "done" in visible_text(
        working_html
    )
    assert "waiting" in visible_text(working_html)
    assert '<noscript><meta http-equiv="refresh" content="3"></noscript>' in (
        working_html
    )
    assert 'data-status-url="/runs/' in working_html
    assert "/status\"" in working_html
    assert 'id="changing"' in status_html
    for role_id in ALL_IDS:
        assert f'data-role-id="{role_id}"' in status_html
    assert final_state == "complete"
    assert "This run is complete." in finished_html
    assert 'http-equiv="refresh"' not in finished_html
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "3000" in script
    assert "setInterval" in script
    assert "fetch(" in script


def test_ui_5_evidence_opens_fact_text_and_kinds_and_assumptions_show(
    app_settings,
) -> None:
    """UI-5: evidence opens its text; inference, prediction and series show."""

    event = Event(
        id="S1",
        episode="S8E6",
        source="a source",
        text="Series event text for S1.",
        jon_knew="He was there.",
        approved=True,
    )
    settings = with_event(app_settings, event)

    def custom_answer(role_id: str) -> dict[str, Any]:
        if role_id in ADVOCATE_IDS:
            data = copy.deepcopy(ADVOCATE_ANSWER)
            data["points"] = [
                {
                    "claim": f"Inference claim {role_id}.",
                    "evidence": ["F2"],
                    "kind": "inference",
                    "assumption": None,
                },
                {
                    "claim": f"Prediction claim {role_id}.",
                    "evidence": ["F1", "S1"],
                    "kind": "prediction",
                    "assumption": "If she is not stopped, more die.",
                },
                {
                    "claim": f"Series claim {role_id}.",
                    "evidence": ["S1"],
                    "kind": "fact",
                    "assumption": None,
                },
            ]
        else:
            data = copy.deepcopy(JUDGE_ANSWER)
            data["reasons"] = [
                {
                    "reason": f"Judge fact reason {role_id}.",
                    "evidence": ["F1"],
                    "kind": "fact",
                    "assumption": None,
                },
                {
                    "reason": f"Judge prediction {role_id}.",
                    "evidence": ["S1"],
                    "kind": "prediction",
                    "assumption": "If the army follows her.",
                },
            ]
        return data

    async def scenario() -> str:
        provider = Provider(settings)

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            return completion(
                json.loads(request.content)["model"],
                role_id,
                answer=custom_answer(role_id),
            )

        provider.behaviour = behaviour
        app = make_app(settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, settings, token="token-ui-5"
            )
            assert run.state == "complete"
            page = await client.get(f"/runs/{run_id}")
            return page.text

    html = asyncio.run(scenario())
    text = visible_text(html)
    facts = settings.cases[0].sheet.agreed_facts
    assert "<summary>F1</summary>" in html
    assert "<summary>F2</summary>" in html
    assert "<summary>S1</summary>" in html
    assert facts[0] in text
    assert facts[1] in text
    assert "Series event text for S1." in text
    assert 'class="evidence"' in html
    assert "Inference claim jon-snow." in text
    assert "Prediction claim jon-snow." in text
    assert "Series claim jon-snow." in text
    assert "inference" in text
    assert "prediction" in text
    assert "based only on the series" in text
    assert "This assumes: If she is not stopped, more die." in text
    assert "This assumes: If the army follows her." in text
    assert '<span class="tag">fact</span>' not in html


def test_ui_7_example_page_reads_both_files_shows_date_without_model_calls(
    app_settings, tmp_path: Path
) -> None:
    """UI-7: /example reads both saved files, shows their date, calls no model."""

    async def create_files() -> dict[int, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        dates: dict[int, str] = {}
        examples_dir = tmp_path / "examples"
        examples_dir.mkdir()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            for version in (1, 2):
                _, run = await start_and_wait(
                    app,
                    client,
                    app_settings,
                    version=version,
                    token=f"example-{version}",
                )
                (examples_dir / f"version-{version}.json").write_text(
                    run.to_json(), encoding="utf-8"
                )
                dates[version] = format_time(run.started_at)
        content_dir = tmp_path / "content"
        content_dir.mkdir()
        (content_dir / "story.md").write_text(
            (REPO_ROOT / "content" / "story.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return dates

    dates = asyncio.run(create_files())
    example_settings = replace(app_settings, root=tmp_path)
    calls: list[httpx.Request] = []

    def never_called(role_id: str, count: int, request: httpx.Request) -> Any:
        calls.append(request)
        raise AssertionError("the example page must not call a model")

    provider = Provider(
        example_settings,
        credit=AssertionError("the example page must not ask for calls"),
        behaviour=never_called,
    )
    app = make_app(example_settings, provider)

    async def scenario() -> tuple[httpx.Response, httpx.Response, str]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get("/example")
            download = await client.get("/example/version-1.json")
            return page, download, page.text

    page, download, html = asyncio.run(scenario())
    assert page.status_code == 200
    text = visible_text(html)
    assert "does not exist yet" not in text
    assert "Version 1" in text and "Version 2" in text
    assert app_settings.cases[0].sheet.question in text
    assert dates[1] in text and dates[2] in text
    assert "Provider One" in text
    assert "Position from jon-snow." in text
    model_one = app_settings.versions.resolve(1).role_models["jon-snow"]
    assert model_one in text
    assert page.text.count('class="role role-judge"') == 6
    assert download.status_code == 200
    loaded = json.loads(download.text)
    assert loaded["version"] == 1
    assert loaded["state"] == "complete"
    assert provider.requests == [] and calls == []


def test_ui_7_example_page_says_when_files_do_not_exist_yet(
    app_settings, tmp_path: Path
) -> None:
    """UI-7 / turn 4: without example files the page says they do not exist."""

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(replace(app_settings, root=tmp_path), provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/example")
            assert response.status_code == 200
            return response.text

    html = asyncio.run(scenario())
    text = visible_text(html)
    assert "The saved example for version 1 does not exist yet." in text
    assert "The saved example for version 2 does not exist yet." in text


def test_ui_8_edited_sheet_run_says_so_and_does_not_show_course_story(
    app_settings,
) -> None:
    """UI-8: an edited-sheet run says so and does not present the story as its own."""

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        edited = sheet_text(
            app_settings,
            question="An edited question for this run?",
            agreed_facts=[
                "An edited fact one.",
                *app_settings.cases[0].sheet.agreed_facts[1:],
            ],
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            edited_id, edited_run = await start_and_wait(
                app,
                client,
                app_settings,
                token="token-edited",
                sheet=edited,
            )
            assert edited_run.state == "complete"
            edited_page = await client.get(f"/runs/{edited_id}")
            original_id, original_run = await start_and_wait(
                app,
                client,
                app_settings,
                token="token-original",
            )
            assert original_run.state == "complete"
            original_page = await client.get(f"/runs/{original_id}")
            return edited_page.text, original_page.text

    edited_html, original_html = asyncio.run(scenario())
    edited_text = visible_text(edited_html)
    assert "edited charge sheet" in edited_text
    assert "does not show" in edited_text or "not shown as its own" in edited_text
    assert "The Throne Room" not in edited_html
    assert "Daenerys Targaryen had broken chains" not in edited_html
    assert "An edited question for this run?" in edited_text
    # Turn 4b, fault 5: a finished run page no longer repeats the story.
    assert "The Throne Room" not in original_html
    assert "Daenerys Targaryen had broken chains" not in visible_text(
        original_html
    )


def test_ver_4_both_versions_run_in_one_app_and_each_result_names_it(
    app_settings,
) -> None:
    """VER-4: both versions run in the same app; each page names its version."""

    async def scenario() -> tuple[str, str, Any, Any]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first_id, first = await start_and_wait(
                app, client, app_settings, version=1, token="ver-4-one"
            )
            second_id, second = await start_and_wait(
                app, client, app_settings, version=2, token="ver-4-two"
            )
            one_page = await client.get(f"/runs/{first_id}")
            two_page = await client.get(f"/runs/{second_id}")
            return one_page.text, two_page.text, first, second

    one_html, two_html, first, second = asyncio.run(scenario())
    assert first.version == 1 and second.version == 2
    assert "Version 1" in visible_text(one_html)
    assert app_settings.versions.resolve(1).label in visible_text(one_html)
    assert "Version 2" in visible_text(two_html)
    assert app_settings.versions.resolve(2).label in visible_text(two_html)
    assert "Version 2" not in visible_text(one_html)
    assert "Version 1" not in visible_text(two_html)


def test_after_rulings_button_runs_the_same_saved_sheet_in_other_version(
    app_settings,
) -> None:
    """Turn 4 item 6: the other-version button uses the saved sheet."""

    async def scenario() -> tuple[str, Any, Any, Provider]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        edited = sheet_text(
            app_settings, question="Same saved sheet in both versions?"
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first_id, first = await start_and_wait(
                app,
                client,
                app_settings,
                version=1,
                token="other-first",
                sheet=edited,
            )
            page = await client.get(f"/runs/{first_id}")
            assert page.status_code == 200
            match = re.search(
                r'name="start_token" value="([^"]+)"', page.text
            )
            assert match is not None
            assert f'action="/runs/{first_id}/other"' in page.text
            assert "version 2" in visible_text(page.text).lower()
            started = await client.post(
                f"/runs/{first_id}/other",
                data={"start_token": match.group(1)},
            )
            assert started.status_code == 303
            second_id = run_id_from(started)
            assert second_id != first_id
            await app.state.workflow.wait(second_id)
            second = app.state.workflow.register.get(second_id)
            assert second is not None
            second_page = await client.get(f"/runs/{second_id}")
            return second_page.text, first, second, provider

    second_html, first, second, provider = asyncio.run(scenario())
    assert second.version == 2
    assert second.snapshot["sheet"] == first.snapshot["sheet"]
    assert second.snapshot["sheet"]["question"] == (
        "Same saved sheet in both versions?"
    )
    assert "Version 2" in visible_text(second_html)
    assert "Same saved sheet in both versions?" in visible_text(second_html)
    assert provider.role_calls == {role_id: 2 for role_id in ALL_IDS}


def test_sec_1_visitor_and_model_text_is_escaped_plain_text(
    app_settings,
) -> None:
    """SEC-1: text with script tags or Markdown from the sheet and models stays text."""

    facts = list(app_settings.cases[0].sheet.agreed_facts)
    facts[0] = "Fact F1 with <script>alert('fact')</script>."
    question = "Did <script>alert('question')</script> happen?"
    edited = sheet_text(app_settings, question=question, agreed_facts=facts)

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        data = answer_for(role_id)
        if role_id in ADVOCATE_IDS:
            data["position"] = (
                'Position <script>alert("model")</script> **not bold**'
            )
            data["points"][0]["claim"] = 'Claim <img src=x onerror="alert(2)">'
            data["doubt"] = 'Doubt <script>alert("doubt")</script>'
        else:
            data["reasons"][0]["reason"] = (
                'Reason <script>alert("reason")</script>'
            )
            data["doubt"] = 'Judge doubt <svg onload="alert(3)">'
        return completion(
            json.loads(request.content)["model"], role_id, answer=data
        )

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="sec-1", sheet=edited
            )
            assert run.state == "complete"
            page = await client.get(f"/runs/{run_id}")
            status = await client.get(f"/runs/{run_id}/status")
            assert page.status_code == 200
            assert status.status_code == 200
            return page.text, status.text

    html, status_html = asyncio.run(scenario())
    assert "Did <script>alert('question')</script> happen?" in visible_text(html)
    common_texts = (
        "Fact F1 with <script>alert('fact')</script>.",
        'Position <script>alert("model")</script> **not bold**',
        'Claim <img src=x onerror="alert(2)">',
        'Reason <script>alert("reason")</script>',
        'Judge doubt <svg onload="alert(3)">',
    )
    for raw in (html, status_html):
        assert "<script>alert" not in raw
        assert "<img src=x" not in raw
        assert "<svg onload" not in raw
        assert "&lt;script&gt;" in raw
        assert "**not bold**" in raw
        assert "<strong>not bold</strong>" not in raw
        text = visible_text(raw)
        for expected in common_texts:
            assert expected in text


def test_sec_4_start_page_says_anyone_with_address_can_read_and_ids_are_random(
    app_settings,
) -> None:
    """SEC-4: the start page warns, run IDs are random, unknown runs say so."""

    async def scenario() -> tuple[str, str, str, httpx.Response, httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            start = await client.get("/hearing")
            first_id, _ = await start_and_wait(
                app, client, app_settings, token="sec-4-first"
            )
            second_id, _ = await start_and_wait(
                app, client, app_settings, token="sec-4-second"
            )
            unknown_page = await client.get("/runs/not-a-real-run")
            unknown_file = await client.get("/runs/not-a-real-run.json")
            assert start.status_code == 200
            assert unknown_page.status_code == 404
            assert unknown_file.status_code == 404
            return (
                start.text,
                first_id,
                second_id,
                unknown_page,
                unknown_file,
            )

    start_html, first_id, second_id, unknown_page, unknown_file = asyncio.run(
        scenario()
    )
    start_text = visible_text(start_html)
    assert "Anyone with the address of a run can read it." in start_text
    assert "Private information does not belong here" in start_text
    assert "The site may need about a minute to wake" in start_text
    assert first_id != second_id
    for run_id in (first_id, second_id):
        assert len(run_id) >= 32
        assert re.fullmatch(r"[A-Za-z0-9_-]+", run_id)
        assert run_id not in ("sec-4-first", "sec-4-second")
    assert "no longer knows this run" in visible_text(unknown_page.text)
    assert "no longer knows this run" in unknown_file.text


def test_safety_csp_and_over_100kb_body_refused_before_starting_a_run(
    app_settings,
) -> None:
    """Safety: CSP only this site, and a body over 100 KB is refused."""

    async def scenario() -> tuple[Any, ...]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        huge = '{"question": "' + ("x" * (100 * 1024 + 1)) + '"}'
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            health = await client.get("/health")
            start = await client.get("/hearing")
            css = await client.get("/static/style.css")
            refused = await client.post(
                "/runs",
                data={
                    "sheet": huge,
                    "version": "1",
                    "start_token": "too-big",
                },
            )
            return health, start, css, refused, provider, app

    health, start, css, refused, provider, app = asyncio.run(scenario())
    assert health.status_code == 200
    assert start.status_code == 200
    assert css.status_code == 200
    csp = health.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "connect-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    for response in (health, start, css):
        assert response.headers["content-security-policy"] == csp
    assert refused.status_code == 413
    assert provider.requests == []
    assert len(app.state.workflow.register) == 0


def test_body_limit_middleware_stops_a_streamed_body_at_the_limit() -> None:
    """Safety: a streamed body above the limit is refused before reading it all."""

    async def scenario() -> tuple[bool, int, list[dict[str, Any]]]:
        app_called = False
        consumed = 0
        sent: list[dict[str, Any]] = []
        chunks = (b"abc", b"def", b"ghi", b"jkl")

        async def app(scope: Any, receive: Any, send: Any) -> None:
            nonlocal app_called
            app_called = True

        async def receive() -> dict[str, Any]:
            nonlocal consumed
            if consumed < len(chunks):
                chunk = chunks[consumed]
                consumed += 1
                return {
                    "type": "http.request",
                    "body": chunk,
                    "more_body": consumed < len(chunks),
                }
            return {"type": "http.disconnect"}

        async def send(message: dict[str, Any]) -> None:
            sent.append(message)

        middleware = BodyLimitMiddleware(app, max_bytes=5)
        await middleware(
            {"type": "http", "method": "POST", "headers": []}, receive, send
        )
        return app_called, consumed, sent

    app_called, consumed, sent = asyncio.run(scenario())
    assert app_called is False
    assert consumed == 2
    assert sent[0]["type"] == "http.response.start"
    assert sent[0]["status"] == 413


def test_safety_templates_never_mark_text_safe_and_js_never_uses_inner_html() -> None:
    """Safety: templates autoescape visitor/model text and JS avoids HTML sinks."""

    web_dir = REPO_ROOT / "src" / "tribunal" / "web"
    for path in (web_dir / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "|safe" not in text, path
        assert "autoescape false" not in text.lower(), path
    script = (web_dir / "static" / "app.js").read_text(encoding="utf-8")
    for sink in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
    ):
        assert sink not in script


def test_log_2_record_page_keeps_unknown_values_unknown(app_settings) -> None:
    """LOG-2: a value the provider did not give shows unknown on the page, never 0."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        return completion(
            json.loads(request.content)["model"],
            role_id,
            usage=None,
            provider=None,
        )

    async def scenario() -> tuple[str, Any]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="log-2"
            )
            page = await client.get(f"/runs/{run_id}")
            assert page.status_code == 200
            return page.text, run

    html, run = asyncio.run(scenario())
    assert run.state == "complete"
    assert run.cost is None and run.tokens is None
    assert len(run.attempts) == 7
    totals = re.search(
        r'<dl class="totals">.*?</dl>', html, re.DOTALL
    ).group(0)
    for label in ("Tokens in", "Tokens out", "Tokens total", "Cost"):
        assert f"<dt>{label}</dt><dd>unknown</dd>" in totals
    tbody = re.search(r"<tbody>(.*?)</tbody>", html, re.DOTALL).group(0)
    rows = re.findall(r"<tr>(.*?)</tr>", tbody, re.DOTALL)
    assert len(rows) == 7
    for row in rows:
        cells = [cell.strip() for cell in re.findall(r"<td>(.*?)</td>", row, re.DOTALL)]
        assert len(cells) == 12
        assert cells[3] not in ("", "unknown")
        assert cells[4] not in ("", "unknown")
        assert cells[5] == "unknown"
        assert cells[6] == "ok"
        assert cells[7] != "unknown"
        assert cells[8:12] == ["unknown", "unknown", "unknown", "unknown"]
