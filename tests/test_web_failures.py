from __future__ import annotations

import asyncio
import html as html_lib
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import (
    ADVOCATE_IDS,
    ALL_IDS,
    JUDGE_IDS,
    KEY,
    Provider,
    answer_for,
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


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _card_with_failure(role_id: str, state: str, reason: str) -> Any:
    return lambda role_id_: role_id_ == role_id


def test_ui_4_failed_judge_says_what_happened_in_its_place_not_as_verdict(
    app_settings,
) -> None:
    """UI-4: a failed judge has plain failure text where a ruling would be."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content="not json",
            )
        return None

    async def scenario() -> tuple[str, Any]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="ui-4"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text, run

    html, run = asyncio.run(scenario())
    assert run.state == "incomplete"
    failed_card = card_for(html, "judge-b")
    assert 'class="failure"' in failed_card
    assert "No ruling was given." in failed_card
    assert "required form" in failed_card
    assert 'class="verdict"' not in failed_card
    assert "NOT JUSTIFIED" not in failed_card
    for judge_id in ("judge-a", "judge-c"):
        card = card_for(html, judge_id)
        assert 'class="verdict"' in card
        assert "NOT JUSTIFIED" in card


@pytest.mark.parametrize(
    "failed_judges", [("judge-a",), ("judge-a", "judge-c")]
)
def test_fail_4_one_or_two_failed_judges_show_the_existing_rulings(
    app_settings, failed_judges: tuple[str, ...]
) -> None:
    """FAIL-4: 1 or 2 failed judges mean incomplete with the rest shown."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in failed_judges:
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content="not json",
            )
        return None

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="fail-4-incomplete"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text, run.state

    html, state = asyncio.run(scenario())
    assert state == "incomplete"
    assert "This run is incomplete." in visible_text(html)
    for judge_id in JUDGE_IDS:
        card = card_for(html, judge_id)
        if judge_id in failed_judges:
            assert 'class="failure"' in card
            assert 'class="verdict"' not in card
            assert "No ruling was given." in card
        else:
            assert 'class="verdict"' in card
            assert "NOT JUSTIFIED" in card


def test_fail_4_all_three_judges_failing_makes_the_page_failed(
    app_settings,
) -> None:
    """FAIL-4: when all three judges fail the run is failed and no verdict shows."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content="not json",
            )
        return None

    async def scenario() -> tuple[str, Any]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="fail-4-all"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text, run

    html, run = asyncio.run(scenario())
    assert run.state == "failed"
    text = visible_text(html)
    assert "This run failed." in text
    assert 'class="verdict"' not in html
    for judge_id in JUDGE_IDS:
        card = card_for(html, judge_id)
        assert 'class="failure"' in card
        assert "No ruling was given." in card
    for advocate_id in ADVOCATE_IDS:
        assert f"Position from {advocate_id}." in card_for(html, advocate_id)


def test_fail_5_no_count_majority_summary_or_comparison_of_verdicts(
    app_settings,
) -> None:
    """FAIL-5: no page, title, label or record counts or compares verdicts."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            answer = answer_for(role_id)
            answer["verdict"] = (
                "JUSTIFIED" if role_id != "judge-b" else "NOT JUSTIFIED"
            )
            return completion(
                json.loads(request.content)["model"],
                role_id,
                answer=answer,
            )
        return None

    async def scenario() -> tuple[str, str, str]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, run = await start_and_wait(
                app, client, app_settings, token="fail-5"
            )
            assert run.state == "complete"
            page = await client.get(f"/runs/{run_id}")
            file_response = await client.get(f"/runs/{run_id}.json")
            return page.text, file_response.text, run_id

    html, exported, _ = asyncio.run(scenario())
    text = visible_text(html).lower()
    banned = (
        "majority",
        "combined",
        "winner",
        "tally",
        "agreed verdict",
        "split verdict",
        "two of three",
        "2 of 3",
        "in favour",
        "count of verdicts",
    )
    for phrase in banned:
        assert phrase not in text
        assert phrase not in exported.lower()
    titles = re.findall(r"<title>(.*?)</title>", html, re.DOTALL | re.I)
    labels = re.findall(r'aria-label="([^"]*)"', html)
    for value in titles + labels:
        low = value.lower()
        for phrase in banned:
            assert phrase not in low
        assert "summary" not in low
    assert html.count('class="verdict"') == 3
    assert "JUSTIFIED" in html and "NOT JUSTIFIED" in html
    assert "verdict-justified" not in html
    assert "verdict-not-justified" not in html
    css_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "tribunal"
        / "web"
        / "static"
        / "style.css"
    )
    css = css_path.read_text(encoding="utf-8")
    assert ".verdict {" in css
    assert "verdict-justified" not in css
    assert "verdict-not-justified" not in css
    verdict_classes = {
        name
        for classes in re.findall(r'class="([^"]*)"', html)
        for name in classes.split()
        if name.startswith("verdict-")
    }
    assert verdict_classes <= {"verdict-value"}


def test_fail_7_reading_working_page_status_and_json_does_not_stop_or_repeat(
    app_settings,
) -> None:
    """FAIL-7: polling page, status and file leaves the run and calls unchanged."""

    async def scenario() -> tuple[Provider, Any]:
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
                client, app_settings, token="fail-7"
            )
            assert response.status_code == 303
            run_id = run_id_from(response)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            other_ids = [rid for rid in ADVOCATE_IDS if rid != "jon-snow"]
            for _ in range(100):
                if all(provider.role_calls.get(rid) == 1 for rid in other_ids):
                    break
                await asyncio.sleep(0.01)
            before_requests = len(provider.model_requests)
            before_calls = dict(provider.role_calls)
            run = app.state.workflow.register.get(run_id)
            assert run is not None
            before_attempts = len(run.attempts)
            assert before_attempts >= 1
            for _ in range(3):
                page = await client.get(f"/runs/{run_id}")
                status = await client.get(f"/runs/{run_id}/status")
                data = await client.get(f"/runs/{run_id}.json")
                assert page.status_code == 200
                assert status.status_code == 200
                assert data.status_code == 200
            assert len(provider.model_requests) == before_requests
            assert provider.role_calls == before_calls
            assert len(run.attempts) == before_attempts
            assert run.state in ("arguing", "judging")
            assert app.state.workflow.register.get(run_id) is run
            gate.set()
            await app.state.workflow.wait(run_id)
            assert run.state == "complete"
            assert provider.role_calls == {rid: 1 for rid in ALL_IDS}
            assert len(provider.model_requests) == 7
            finished = await client.get(f"/runs/{run_id}")
            assert "This run is complete." in visible_text(finished.text)
            reload_again = await client.get(f"/runs/{run_id}")
            assert reload_again.status_code == 200
            assert provider.role_calls == {rid: 1 for rid in ALL_IDS}
            return provider, run

    provider, run = asyncio.run(scenario())
    assert run.state == "complete"
    assert provider.key_requests == 1


def test_lim_4_pressing_start_twice_with_same_token_starts_one_run(
    app_settings,
) -> None:
    """LIM-4: two presses with the same start token start only one run."""

    async def scenario() -> tuple[Provider, Any, str, str]:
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
            first = await post_start(
                client, app_settings, token="same-token"
            )
            assert first.status_code == 303
            await asyncio.wait_for(started.wait(), timeout=2.0)
            second = await post_start(
                client, app_settings, token="same-token"
            )
            assert second.status_code == 303
            first_id = run_id_from(first)
            second_id = run_id_from(second)
            assert first_id == second_id
            assert provider.key_requests == 1
            assert len(app.state.workflow.register) == 1
            run = app.state.workflow.register.get(first_id)
            assert run is not None
            gate.set()
            await app.state.workflow.wait(first_id)
            return provider, run, first_id, second_id

    provider, run, first_id, second_id = asyncio.run(scenario())
    assert first_id == second_id
    assert run.state == "complete"
    assert provider.role_calls == {rid: 1 for rid in ALL_IDS}
    assert provider.key_requests == 1


def test_lim_6_refusals_show_sentence_unchanged_with_example_link(
    app_settings,
) -> None:
    """LIM-6: every start refusal shows its sentence and offers the example."""

    async def scenario(
        *,
        credit: Any = 5.0,
        version: Any = 1,
        sheet: str | None = None,
    ) -> tuple[int, str, str, Provider, Any]:
        provider = Provider(app_settings, credit=credit)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await post_start(
                client,
                app_settings,
                version=version,
                token="lim-6",
                sheet=sheet,
            )
            return (
                response.status_code,
                response.text,
                visible_text(response.text),
                provider,
                app,
            )

    status, raw, text, provider, app = asyncio.run(
        scenario(credit=0.24)
    )
    assert status == 400
    assert (
        "The credit for new hearings is used up, so no run was started. "
        "You can still read the saved example."
    ) in text
    assert "0.24" not in text
    assert raw.count('href="/example"') == 2
    assert provider.model_requests == []
    assert len(app.state.workflow.register) == 0

    status, raw, text, provider, app = asyncio.run(
        scenario(credit=None)
    )
    assert status == 400
    assert (
        "The app could not check how much credit is left, so no run was "
        "started. Please try again in a few minutes, or read the saved "
        "example."
    ) in text
    assert raw.count('href="/example"') == 2
    assert provider.requests != [] and provider.model_requests == []

    unknown_case = sheet_text(app_settings, case_id="TRB-JS-999")
    status, raw, text, provider, app = asyncio.run(
        scenario(sheet=unknown_case)
    )
    assert status == 400
    assert (
        "The case 'TRB-JS-999' is not one of the cases this app holds "
        "(TRB-JS-001), so no run was started."
    ) in text
    assert raw.count('href="/example"') == 2
    assert provider.requests == []

    status, raw, text, provider, app = asyncio.run(scenario(version=3))
    assert status == 400
    assert (
        "Version '3' is not a version this app offers, so no run was started."
    ) in text
    assert raw.count('href="/example"') == 2
    assert provider.requests == []


def test_lim_6_bad_sheet_refusal_echoes_what_the_visitor_typed(
    app_settings,
) -> None:
    """LIM-6 / turn 4: a refused sheet returns its sentence and the typed text."""

    data = sheet_dict(
        app_settings, source="Typed source with <script>alert(9)</script>"
    )
    data.pop("question")
    typed = json.dumps(data, ensure_ascii=False)
    provider = Provider(app_settings)
    app = make_app(app_settings, provider)

    async def scenario() -> tuple[int, str, str]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/runs",
                data={
                    "sheet": typed,
                    "version": "2",
                    "start_token": "bad-sheet-token",
                },
            )
            return response.status_code, response.text, visible_text(response.text)

    status, raw, text = asyncio.run(scenario())
    assert status == 400
    assert "The charge sheet was refused: missing field: question." in text
    assert raw.count('href="/example"') == 2
    match = re.search(r"<textarea[^>]*>(.*?)</textarea>", raw, re.DOTALL)
    assert match is not None
    assert html_lib.unescape(match.group(1)) == typed
    assert "Typed source with <script>alert(9)</script>" not in raw
    assert 'id="version-2"' in raw
    assert re.search(
        r'id="version-2"[^>]*checked|checked[^>]*id="version-2"', raw
    )
    assert provider.requests == []


def test_lim_6_working_run_and_other_route_refusals_show_sentence_and_example(
    app_settings,
) -> None:
    """LIM-6: busy and other-version refusals keep their sentence and example link."""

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

    async def scenario() -> tuple[str, str, Provider, Any, str]:
        provider = Provider(app_settings, behaviour=behaviour)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await post_start(
                client, app_settings, token="lim-6-first"
            )
            assert first.status_code == 303
            first_id = run_id_from(first)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            refused = await post_start(
                client, app_settings, token="lim-6-second"
            )
            assert refused.status_code == 400
            busy_text = visible_text(refused.text)
            assert (
                "Another run is working now. Please wait for it to finish, "
                "then try again."
            ) in busy_text
            assert 'href="/example"' in refused.text
            assert provider.key_requests == 1
            gate.set()
            await app.state.workflow.wait(first_id)
            provider.credit = 0.0
            other = await client.post(
                f"/runs/{first_id}/other", data={"start_token": "other-refused"}
            )
            assert other.status_code == 400
            other_text = visible_text(other.text)
            assert (
                "The credit for new hearings is used up, so no run was started. "
                "You can still read the saved example."
            ) in other_text
            assert other.text.count('href="/example"') == 2
            assert len(app.state.workflow.register) == 1
            return refused.text, other.text, provider, app, first_id

    busy_raw, other_raw, provider, app, first_id = asyncio.run(scenario())
    assert busy_raw.count('href="/example"') == 2
    assert "Another run is working now." in visible_text(busy_raw)
    assert "The credit for new hearings is used up" in visible_text(other_raw)
    assert len(app.state.workflow.register) == 1
    run = app.state.workflow.register.get(first_id)
    assert run is not None and run.state == "complete"
    assert provider.model_requests
