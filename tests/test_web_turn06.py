from __future__ import annotations

import asyncio
import copy
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import (
    ADVOCATE_IDS,
    JUDGE_IDS,
    KEY,
    Provider,
    answer_for,
    completion,
    make_app,
    post_start,
    run_id_from,
    sheet_text,
    start_and_wait,
    visible_text,
)

from tribunal.compare import snapshot_differences
from tribunal.roles import Advocate, Judge, Roles
from tribunal.settings import load_settings
from tribunal.web.views import format_cost

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"
FIXED_SENTENCE = (
    "One pair of hearings shows two answers. It does not prove that the "
    "models caused the difference, because one model can also answer "
    "differently twice."
)


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _make_pair(
    app_settings: Any,
    *,
    first_behaviour: Any = None,
    second_behaviour: Any = None,
    first_sheet: str | None = None,
    second_sheet: str | None = None,
) -> tuple[Any, Any, str, str]:
    """Return (app, provider, version_1_id, version_2_id) after both finish."""

    async def scenario() -> tuple[Any, Any, str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            provider.behaviour = first_behaviour
            one_id, one_run = await start_and_wait(
                app,
                client,
                app_settings,
                version=1,
                token="compare-one",
                sheet=first_sheet,
            )
            assert one_run.state == "complete"
            provider.behaviour = second_behaviour
            two_id, two_run = await start_and_wait(
                app,
                client,
                app_settings,
                version=2,
                token="compare-two",
                sheet=second_sheet,
            )
            assert two_run.state in ("complete", "incomplete", "failed")
        return app, provider, one_id, two_id

    return asyncio.run(scenario())


def _compare_html(
    app_settings: Any, provider: Provider, app: Any, path: str
) -> httpx.Response:
    async def fetch() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get(path)

    return asyncio.run(fetch())


def _cell(html: str, version: int, role_id: str) -> str:
    match = re.search(
        r'<div[^>]*data-compare-version="'
        + str(version)
        + r'"[^>]*data-compare-role="'
        + re.escape(role_id)
        + r'"[^>]*>.*?</div>',
        html,
        re.DOTALL,
    )
    assert match is not None, f"no cell for version {version} role {role_id}"
    return match.group(0)


def test_cmp_2_pure_function_names_every_snapshot_part_that_differs() -> None:
    """CMP-2/CMP-3: a pure function compares only the five snapshot parts."""
    base = {
        "version": 1,
        "sheet": {"question": "q"},
        "approved_events": [{"id": "S1", "text": "e"}],
        "profiles": {"judge-a": "profile"},
        "prompts": {"rules": "r", "advocate": "a", "judge": "j"},
        "call_settings": {"temperature": 0.7},
        "role_models": {"judge-a": "model-one"},
        "commit": "abc",
    }
    assert snapshot_differences(base, copy.deepcopy(base)) == ()

    changes = (
        ("sheet", {"question": "other"}),
        ("approved_events", [{"id": "S1", "text": "other"}]),
        ("profiles", {"judge-a": "other"}),
        ("prompts", {"rules": "other", "advocate": "a", "judge": "j"}),
        ("call_settings", {"temperature": 0.1}),
    )
    for key, value in changes:
        changed = copy.deepcopy(base)
        changed[key] = value
        labels = snapshot_differences(base, changed)
        assert len(labels) == 1
        assert any(word in labels[0] for word in key.split("_")) or key == "sheet"
        if key == "sheet":
            assert "charge sheet" in labels[0]
        if key == "approved_events":
            assert "approved events" in labels[0]
        if key == "call_settings":
            assert "call settings" in labels[0]
        assert "role_models" not in labels[0]

    changed = copy.deepcopy(base)
    changed["sheet"] = {"question": "other"}
    changed["profiles"] = {"judge-a": "other"}
    changed["call_settings"] = {"temperature": 0.1}
    labels = snapshot_differences(base, changed)
    assert len(labels) == 3
    joined = " ".join(labels)
    assert "charge sheet" in joined
    assert "profiles" in joined
    assert "call settings" in joined
    assert "approved events" not in joined
    assert "prompts" not in joined
    # The function never mutates its inputs.
    assert base["sheet"] == {"question": "q"}


def test_cmp_1_to_cmp_5_comparison_page_shows_version_1_left_and_both_answers(
    app_settings,
) -> None:
    """CMP-1/CMP-4/CMP-5: either order works; v1 is left; no comparison wording."""

    def first_behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            data = answer_for(role_id)
            data["verdict"] = "JUSTIFIED"
            data["main_principle"] = "Principle from version one."
            data["reasons"][0]["reason"] = "Reason from version one."
            return completion(
                json.loads(request.content)["model"], role_id, answer=data
            )
        return None

    def second_behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            data = answer_for(role_id)
            data["verdict"] = "NOT JUSTIFIED"
            data["main_principle"] = "Principle from version two."
            data["reasons"][0]["reason"] = "Reason from version two."
            return completion(
                json.loads(request.content)["model"], role_id, answer=data
            )
        return None

    async def scenario() -> tuple[httpx.Response, httpx.Response, Any]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            provider.behaviour = first_behaviour
            one_id, one = await start_and_wait(
                app, client, app_settings, version=1, token="cmp-one"
            )
            provider.behaviour = second_behaviour
            two_id, two = await start_and_wait(
                app, client, app_settings, version=2, token="cmp-two"
            )
            assert one.state == "complete" and two.state == "complete"
            forward = await client.get(f"/compare/{one_id}/{two_id}")
            backward = await client.get(f"/compare/{two_id}/{one_id}")
            assert forward.status_code == 200
            assert backward.status_code == 200
            return forward, backward, app

    forward, backward, _ = asyncio.run(scenario())
    for response in (forward, backward):
        html = response.text
        text = visible_text(html)
        assert FIXED_SENTENCE in text
        # Version 1 column is always left of version 2, whatever the path order.
        assert html.index('data-version="1"') < html.index('data-version="2"')
        assert 'data-version="1"' in html and 'data-version="2"' in html

        for judge_id in JUDGE_IDS:
            one_cell = _cell(html, 1, judge_id)
            two_cell = _cell(html, 2, judge_id)
            assert "Version 1" in visible_text(one_cell)
            assert "Version 2" in visible_text(two_cell)
            model_one = app_settings.versions.resolve(1).role_models[judge_id]
            model_two = app_settings.versions.resolve(2).role_models[judge_id]
            assert model_one in one_cell and model_two in two_cell
            assert "JUSTIFIED" in one_cell
            assert "NOT JUSTIFIED" in two_cell
            assert "Principle from version one." in one_cell
            assert "Principle from version two." in two_cell
            assert "Reason from version one." in one_cell
            assert "Reason from version two." in two_cell

        for advocate_id in ADVOCATE_IDS:
            one_cell = _cell(html, 1, advocate_id)
            two_cell = _cell(html, 2, advocate_id)
            assert "Version 1" in visible_text(one_cell)
            assert "Version 2" in visible_text(two_cell)
            model_one = app_settings.versions.resolve(1).role_models[advocate_id]
            model_two = app_settings.versions.resolve(2).role_models[advocate_id]
            assert model_one in one_cell and model_two in two_cell
            assert f"Position from {advocate_id}." in one_cell
            assert f"Position from {advocate_id}." in two_cell

        # Judges come before advocates; no record/verdict comparison wording.
        assert html.index("The judges") < html.index("The advocates")
        assert "agreement" not in text.lower()
        assert "winner" not in text.lower()
        assert "majority" not in text.lower()
        assert "percentage" not in text.lower()
        assert "tally" not in text.lower()
        assert "two of three" not in text.lower()
        assert "combined" not in text.lower()
        for phrase in ("same verdict", "different verdict", "they agree"):
            assert phrase not in text.lower()
        assert "Your verdict" in text


def test_cmp_4_incomplete_run_is_marked_and_failed_role_says_so_in_place(
    app_settings,
) -> None:
    """CMP-4: a failed run is marked at the top of its column; failed role reads failed."""

    def incomplete_behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return completion(
                json.loads(request.content)["model"], role_id, content="not json"
            )
        return None

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="cmp-incomplete-1"
            )
            provider.behaviour = incomplete_behaviour
            two_id, two = await start_and_wait(
                app, client, app_settings, version=2, token="cmp-incomplete-2"
            )
            assert two.state == "incomplete"
            page = await client.get(f"/compare/{one_id}/{two_id}")
            assert page.status_code == 200
            return page.text

    html = asyncio.run(scenario())
    header_two = re.search(
        r'<div[^>]*class="comparison-head"[^>]*data-version="2"[^>]*>.*?</div>',
        html,
        re.DOTALL,
    )
    assert header_two is not None
    assert "incomplete" in header_two.group(0).lower()
    failed_cell = _cell(html, 2, "judge-b")
    assert "No ruling was given." in failed_cell
    assert "required form" in failed_cell
    assert 'class="verdict"' not in failed_cell
    assert "NOT JUSTIFIED" not in failed_cell
    assert "JUSTIFIED" not in failed_cell
    for judge_id in ("judge-a", "judge-c"):
        cell = _cell(html, 2, judge_id)
        assert 'class="verdict"' in cell
        assert "NOT JUSTIFIED" in cell


def test_cmp_1_two_runs_of_one_version_are_refused_with_sentence(
    app_settings,
) -> None:
    """CMP-1: two runs of the same version cannot be compared."""

    async def scenario() -> tuple[httpx.Response, httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_a, _ = await start_and_wait(
                app, client, app_settings, version=1, token="same-v1-a"
            )
            one_b, _ = await start_and_wait(
                app, client, app_settings, version=1, token="same-v1-b"
            )
            two_a, _ = await start_and_wait(
                app, client, app_settings, version=2, token="same-v2-a"
            )
            two_b, _ = await start_and_wait(
                app, client, app_settings, version=2, token="same-v2-b"
            )
            both_one = await client.get(f"/compare/{one_a}/{one_b}")
            both_two = await client.get(f"/compare/{two_a}/{two_b}")
            return both_one, both_two

    both_one, both_two = asyncio.run(scenario())
    assert both_one.status_code == 400
    assert both_two.status_code == 400
    one_text = visible_text(both_one.text)
    two_text = visible_text(both_two.text)
    assert "both version 1" in one_text
    assert "one version 1 hearing and one version 2 hearing" in one_text
    assert "both version 2" in two_text
    assert "one version 1 hearing and one version 2 hearing" in two_text
    assert 'class="verdict"' not in both_one.text
    assert 'class="verdict"' not in both_two.text
    assert FIXED_SENTENCE not in one_text


def test_comparison_refuses_a_working_run_with_sentence_and_link(
    app_settings,
) -> None:
    """A run that still works is refused with a sentence and a link to it."""

    async def scenario() -> tuple[httpx.Response, str, str]:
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

        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="working-compare-one"
            )
            provider.role_calls.clear()
            provider.behaviour = behaviour
            two = await post_start(
                client, app_settings, version=2, token="working-compare-two"
            )
            assert two.status_code == 303
            two_id = run_id_from(two)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            response = await client.get(f"/compare/{one_id}/{two_id}")
            gate.set()
            await app.state.workflow.wait(two_id)
            return response, two_id, one_id

    response, two_id, _ = asyncio.run(scenario())
    assert response.status_code == 400
    text = visible_text(response.text)
    assert "still working" in text
    assert f'href="/runs/{two_id}"' in response.text
    assert 'class="verdict"' not in response.text
    assert FIXED_SENTENCE not in text


def test_unknown_run_in_comparison_says_no_longer_knows_with_404(
    app_settings,
) -> None:
    """Unknown runs give the 404 page that says it no longer knows this run."""

    async def scenario() -> tuple[httpx.Response, httpx.Response, httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="unknown-cmp"
            )
            one_missing = await client.get(f"/compare/{one_id}/no-such-run")
            missing_one = await client.get(f"/compare/no-such-run/{one_id}")
            both_missing = await client.get("/compare/no-such-a/no-such-b")
            return one_missing, missing_one, both_missing

    for response in asyncio.run(scenario()):
        assert response.status_code == 404
        assert "no longer knows this run" in visible_text(response.text)


def test_cmp_3_differing_snapshots_name_every_part_and_show_no_rulings(
    app_settings,
) -> None:
    """CMP-3: differing snapshots are refused, naming every part, with no rulings."""

    async def scenario() -> httpx.Response:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="differ-one"
            )
            two_id, two = await start_and_wait(
                app, client, app_settings, version=2, token="differ-two"
            )
            two.snapshot["sheet"]["question"] = "A different question?"
            two.snapshot["profiles"]["judge-a"] = "A different profile."
            two.snapshot["call_settings"]["temperature"] = 0.1
            page = await client.get(f"/compare/{one_id}/{two_id}")
            return page

    response = asyncio.run(scenario())
    assert response.status_code == 400
    text = visible_text(response.text)
    assert "charge sheet" in text
    assert "profiles" in text
    assert "call settings" in text
    assert "approved events" not in text
    assert "prompts" not in text
    assert 'class="verdict"' not in response.text
    assert FIXED_SENTENCE not in text
    assert "Reason from judge-a." not in text


def test_cmp_3_differing_sheet_through_the_form_is_refused(app_settings) -> None:
    """CMP-3: two real runs of edited sheets name the sheet difference."""

    edited = sheet_text(app_settings, question="Another saved question?")

    async def scenario() -> httpx.Response:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="sheet-one"
            )
            two_id, _ = await start_and_wait(
                app,
                client,
                app_settings,
                version=2,
                token="sheet-two",
                sheet=edited,
            )
            return await client.get(f"/compare/{one_id}/{two_id}")

    response = asyncio.run(scenario())
    assert response.status_code == 400
    text = visible_text(response.text)
    assert "charge sheet" in text
    assert "Reason from judge-a." not in text


def test_other_redirects_to_new_run_with_old_and_compare_link_needs_valid_with(
    app_settings,
) -> None:
    """`POST /other` redirects with `with`; the link appears only for a valid known partner."""

    async def scenario() -> tuple[httpx.Response, str, str, str, str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="other-v1"
            )
            page = await client.get(f"/runs/{one_id}")
            match = re.search(r'name="start_token" value="([^"]+)"', page.text)
            assert match is not None
            started = await client.post(
                f"/runs/{one_id}/other",
                data={"start_token": match.group(1)},
            )
            assert started.status_code == 303
            location = started.headers["location"]
            new_id = run_id_from(started)
            await app.state.workflow.wait(new_id)

            with_partner = await client.get(f"/runs/{new_id}?with={one_id}")
            reverse_with = await client.get(f"/runs/{one_id}?with={new_id}")
            with_unknown = await client.get(f"/runs/{new_id}?with=not-known")
            no_with = await client.get(f"/runs/{new_id}")

            # A second version 2 run is known but is not a valid partner.
            other_two_id, _ = await start_and_wait(
                app, client, app_settings, version=2, token="other-v2"
            )
            with_same_version = await client.get(
                f"/runs/{new_id}?with={other_two_id}"
            )
            return (
                started,
                location,
                with_partner.text,
                reverse_with.text,
                with_unknown.text,
                no_with.text + with_same_version.text,
            )

    (
        started,
        location,
        with_partner,
        reverse_with,
        with_unknown,
        no_with,
    ) = asyncio.run(scenario())
    assert location.startswith("/runs/")
    new_id = location[len("/runs/") :].split("?")[0]
    assert location == f"/runs/{new_id}?with=" + location.split("?with=")[1]
    assert "?with=" in location
    old_id = location.split("?with=")[1]
    assert f'href="/compare/{new_id}/{old_id}"' in with_partner
    assert "Compare the two hearings" in visible_text(with_partner)
    assert f'href="/compare/{old_id}/{new_id}"' in reverse_with
    assert "Compare the two hearings" in visible_text(reverse_with)
    assert "Compare the two hearings" not in visible_text(with_unknown)
    assert "/compare/" not in with_unknown
    assert "Compare the two hearings" not in visible_text(no_with)
    assert "/compare/" not in no_with


def test_never_looks_for_a_partner_on_its_own(sec4_settings=None) -> None:
    """SEC-4: no `with` means no partner is searched for and no stranger address shown."""
    settings = load_settings(env={"OPENROUTER_API_KEY": KEY})

    async def scenario() -> tuple[str, str]:
        provider = Provider(settings)
        app = make_app(settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, settings, version=1, token="sec4-one"
            )
            two_id, _ = await start_and_wait(
                app, client, settings, version=2, token="sec4-two"
            )
            page = await client.get(f"/runs/{one_id}")
            return page.text, two_id

    html, two_id = asyncio.run(scenario())
    assert "Compare the two hearings" not in visible_text(html)
    assert "/compare/" not in html
    assert two_id not in html


def test_ui_6_your_verdict_is_on_finished_run_compare_and_example_pages(
    app_settings, tmp_path: Path
) -> None:
    """UI-6: the verdict section has the required controls, storage note, and order."""

    async def scenario() -> tuple[str, str, str, str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, one = await start_and_wait(
                app, client, app_settings, version=1, token="ui6-one"
            )
            two_id, two = await start_and_wait(
                app, client, app_settings, version=2, token="ui6-two"
            )
            run_page = await client.get(f"/runs/{one_id}")
            compare_page = await client.get(f"/compare/{one_id}/{two_id}")
            examples_dir = tmp_path / "examples"
            examples_dir.mkdir()
            (examples_dir / "version-1.json").write_text(
                one.to_json(), encoding="utf-8"
            )
            (examples_dir / "version-2.json").write_text(
                two.to_json(), encoding="utf-8"
            )
            from dataclasses import replace

            example_settings = replace(app_settings, root=tmp_path)
            calls: list[httpx.Request] = []

            def never_called(role_id: str, count: int, request: httpx.Request) -> Any:
                calls.append(request)
                raise AssertionError("example page must not call a model")

            example_provider = Provider(
                example_settings,
                credit=AssertionError("example page must not check credit"),
                behaviour=never_called,
            )
            example_app = make_app(example_settings, example_provider)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=example_app), base_url="http://test"
            ) as example_client:
                example_page = await example_client.get("/example")
                example_compare = await example_client.get("/example/compare")
                assert example_provider.requests == []
                assert calls == []
            return (
                run_page.text,
                compare_page.text,
                example_page.text,
                example_compare.text,
                one.to_json(),
            )

    run_html, compare_html, example_html, example_compare_html, _ = asyncio.run(
        scenario()
    )
    for html in (run_html, compare_html, example_html, example_compare_html):
        text = visible_text(html)
        assert text.count("Your verdict") >= 1
        section_match = re.search(
            r'<section[^>]*class="your-verdict"[^>]*>.*?</section>',
            html,
            re.DOTALL,
        )
        assert section_match is not None
        section = section_match.group(0)
        assert "<form" not in section
        assert "action=" not in section
        assert "fetch(" not in section
        assert "innerHTML" not in section
        assert 'value="JUSTIFIED"' in section
        assert 'value="NOT JUSTIFIED"' in section
        assert re.search(r'<input[^>]*type="radio"[^>]*>', section)
        for radio in re.findall(r'<input[^>]*type="radio"[^>]*>', section):
            assert "checked" not in radio
        assert "<label" in section and "Your reason" in section
        assert re.search(r'<textarea[^>]*maxlength="2000"', section)
        assert "Keep it in this browser" in section
        assert "Remove it" in section
        assert "kept" in section.lower()
        assert "sent nowhere" in text.lower()
        assert "never compared with the judges" in text.lower()
        assert "could not be kept" in section.lower()
        assert "<noscript>" in section
        assert "JavaScript" in section
    assert run_html.count('class="your-verdict"') == 1
    assert compare_html.count('class="your-verdict"') == 1
    assert example_html.count('class="your-verdict"') == 1
    assert example_compare_html.count('class="your-verdict"') == 1
    # On the run page, the five views stand in order, Your verdict after the rulings.
    assert run_html.index('id="rulings"') < run_html.index('id="arguments"')
    assert run_html.index('id="arguments"') < run_html.index('id="evidence"')
    assert run_html.index('id="evidence"') < run_html.index('id="your-verdict"')
    assert run_html.index('id="your-verdict"') < run_html.index('id="record"')
    assert run_html.index('data-role-id="judge-a"') < run_html.index(
        'class="your-verdict"'
    )
    # On the example page too.
    assert example_html.index('data-role-id="judge-a"') < example_html.index(
        "Your verdict"
    )
    assert example_html.index("Your verdict") < example_html.index(
        'class="record-fold"'
    )
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "localStorage" in script
    assert "location.pathname" in script
    assert "removeItem" in script
    assert "JSON.stringify" in script
    assert "JSON.parse" in script
    assert 'querySelectorAll("input[type=\\"radio\\"]")' in script or (
        "input[type=" in script and "radio" in script
    )
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in script


def test_ui_6_working_run_has_no_your_verdict_section(app_settings) -> None:
    """UI-6: Your verdict appears only on a finished run."""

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
            response = await post_start(client, app_settings, token="ui6-working")
            assert response.status_code == 303
            run_id = run_id_from(response)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            page = await client.get(f"/runs/{run_id}")
            status = await client.get(f"/runs/{run_id}/status")
            gate.set()
            await app.state.workflow.wait(run_id)
            return page.text + status.text

    html = asyncio.run(scenario())
    assert "Your verdict" not in html
    assert 'class="your-verdict"' not in html


def test_example_page_links_to_example_compare_and_missing_files_are_safe(
    app_settings, tmp_path: Path
) -> None:
    """UI-7/CMP: the example page links to /example/compare only with both files."""

    async def create_files(tmp: Path) -> None:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        examples_dir = tmp / "examples"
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
                    token=f"ex-compare-{version}",
                )
                (examples_dir / f"version-{version}.json").write_text(
                    run.to_json(), encoding="utf-8"
                )

    asyncio.run(create_files(tmp_path))
    from dataclasses import replace

    example_settings = replace(app_settings, root=tmp_path)
    provider = Provider(
        example_settings,
        credit=AssertionError("example compare must not check credit"),
        behaviour=lambda *_args: (_ for _ in ()).throw(
            AssertionError("example compare must not call a model")
        ),
    )
    app = make_app(example_settings, provider)

    async def scenario() -> tuple[str, httpx.Response]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get("/example")
            compare = await client.get("/example/compare")
            return page.text, compare

    page_html, compare = asyncio.run(scenario())
    assert 'href="/example/compare"' in page_html
    assert compare.status_code == 200
    assert FIXED_SENTENCE in visible_text(compare.text)
    assert compare.text.index('data-version="1"') < compare.text.index(
        'data-version="2"'
    )
    assert "Your verdict" in visible_text(compare.text)
    assert provider.requests == []

    missing_root = tmp_path / "missing-root"
    missing_root.mkdir()
    missing_settings = replace(app_settings, root=missing_root)
    missing_app = make_app(missing_settings, Provider(missing_settings))

    async def missing_scenario() -> tuple[httpx.Response, httpx.Response]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=missing_app), base_url="http://test"
        ) as client:
            return (
                await client.get("/example"),
                await client.get("/example/compare"),
            )

    missing_page, missing_compare = asyncio.run(missing_scenario())
    assert 'href="/example/compare"' not in missing_page.text
    assert missing_compare.status_code == 404


def test_small_things_working_sentence_seals_groups_and_cost_dollars(
    app_settings,
) -> None:
    """Turn 6 small things: minute wording, grouped seals, dollar cost with 4 decimals."""

    async def working_scenario() -> str:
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
            response = await post_start(client, app_settings, token="small-working")
            run_id = run_id_from(response)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            page = await client.get(f"/runs/{run_id}")
            gate.set()
            await app.state.workflow.wait(run_id)
            return page.text

    working_html = asyncio.run(working_scenario())
    assert "usually about a minute, at most 10" in working_html
    assert "about 3 minutes" not in working_html

    async def finished_scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, _ = await start_and_wait(
                app, client, app_settings, token="small-finished"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text

    finished_html = asyncio.run(finished_scenario())
    seals = re.search(
        r'<section class="seals".*?</section>', finished_html, re.DOTALL
    )
    assert seals is not None
    seal_html = seals.group(0)
    order = [
        "Jon Snow",
        "Tyrion Lannister",
        "Daenerys Targaryen",
        "Grey Worm",
        "Judge A: Duty and Right",
    ]
    positions = [seal_html.index(name) for name in order]
    assert positions == sorted(positions)
    assert "Defence" in seal_html
    assert "Prosecution" in seal_html
    assert "Judges" in seal_html
    assert seals.group(0).index("Defence") < seal_html.index("Jon Snow")
    assert seal_html.index("Prosecution") < seal_html.index("Daenerys Targaryen")
    assert seal_html.index("Judges") < seal_html.index("Judge A: Duty and Right")

    # Cost: $0.001 per attempt, seven attempts = $0.0070.
    totals = re.search(r'<dl class="totals">.*?</dl>', finished_html, re.DOTALL)
    assert totals is not None
    assert "<dt>Cost</dt><dd>$0.0070</dd>" in totals.group(0)
    tbody = re.search(r"<tbody>(.*?)</tbody>", finished_html, re.DOTALL)
    assert tbody is not None
    assert "$0.0010" in tbody.group(0)
    assert format_cost(0.0181) == "$0.0181"
    assert format_cost(None) == "unknown"


def test_small_things_seal_sides_come_from_settings() -> None:
    """Turn 6: seal group labels follow the side set in settings."""
    settings = load_settings(env={"OPENROUTER_API_KEY": KEY})
    swapped_advocates = tuple(
        Advocate(
            advocate.id,
            advocate.name,
            "prosecution" if advocate.side == "defence" else "defence",
            advocate.profile,
        )
        for advocate in settings.roles.advocates
    )
    swapped_roles = Roles(
        advocates=swapped_advocates,
        judges=tuple(
            Judge(judge.id, judge.name, judge.profile)
            for judge in settings.roles.judges
        ),
    )
    from dataclasses import replace

    swapped = replace(settings, roles=swapped_roles)

    async def scenario() -> str:
        provider = Provider(swapped)
        app = make_app(swapped, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, _ = await start_and_wait(
                app, client, swapped, token="swapped-sides"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text

    html = asyncio.run(scenario())
    seals = re.search(r'<section class="seals".*?</section>', html, re.DOTALL)
    assert seals is not None
    seal_html = seals.group(0)
    defence_group = re.search(
        r'<div class="seal-group">.*?Defence.*?</div>', seal_html, re.DOTALL
    )
    assert defence_group is not None
    assert "Jon Snow" not in defence_group.group(0)
    assert "Daenerys Targaryen" in defence_group.group(0)


def test_turn06b_comparison_claims_keep_evidence_row(app_settings) -> None:
    """UI-5: the comparison page uses the same claim macro, evidence row included."""
    app, provider, one_id, two_id = _make_pair(app_settings)
    response = _compare_html(
        app_settings, provider, app, f"/compare/{one_id}/{two_id}"
    )
    assert response.status_code == 200
    for version in (1, 2):
        for role_id in JUDGE_IDS + ADVOCATE_IDS:
            cell = _cell(response.text, version, role_id)
            assert 'class="evidence-row"' in cell
    templates = REPO_ROOT / "src" / "tribunal" / "web" / "templates"
    macros = (templates / "_macros.html").read_text(encoding="utf-8")
    compare_template = (templates / "compare.html").read_text(encoding="utf-8")
    assert "compare_claim" not in macros
    assert "compare_claim" not in compare_template


def test_turn06b_comparison_refusals_use_their_own_heading(app_settings) -> None:
    """CMP-1/CMP-2/CMP-3: comparison refusals say these hearings cannot be compared."""

    async def scenario() -> tuple[list[tuple[httpx.Response, str]], httpx.Response]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        checked: list[tuple[httpx.Response, str]] = []
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            one_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="head-one"
            )
            two_id, two = await start_and_wait(
                app, client, app_settings, version=2, token="head-two"
            )
            same_id, _ = await start_and_wait(
                app, client, app_settings, version=1, token="head-same"
            )
            checked.append(
                (await client.get(f"/compare/{one_id}/{same_id}"), "both version 1")
            )

            other_id, other = await start_and_wait(
                app, client, app_settings, version=1, token="head-other"
            )
            other.version = 3
            checked.append(
                (
                    await client.get(f"/compare/{other_id}/{two_id}"),
                    "needs one version 1 hearing and one version 2 hearing",
                )
            )

            two.snapshot["sheet"]["question"] = "Another saved question?"
            checked.append(
                (await client.get(f"/compare/{one_id}/{two_id}"), "charge sheet")
            )

            started = asyncio.Event()
            gate = asyncio.Event()

            def working_behaviour(
                role_id: str, count: int, request: httpx.Request
            ) -> Any:
                if role_id == "jon-snow" and count == 1:
                    async def wait() -> None:
                        started.set()
                        await gate.wait()
                        return None

                    return wait()
                return None

            provider.role_calls.clear()
            provider.behaviour = working_behaviour
            working = await post_start(
                client, app_settings, version=2, token="head-working"
            )
            assert working.status_code == 303
            working_id = run_id_from(working)
            await asyncio.wait_for(started.wait(), timeout=2.0)
            checked.append(
                (
                    await client.get(f"/compare/{one_id}/{working_id}"),
                    "still working",
                )
            )
            gate.set()
            await app.state.workflow.wait(working_id)
            other_refusal = await client.post(
                f"/runs/{other_id}/other", data={"start_token": "head-refusal"}
            )
        return checked, other_refusal

    checked, other_refusal = asyncio.run(scenario())
    for response, phrase in checked:
        assert response.status_code == 400
        title = re.search(r"<title>(.*?)</title>", response.text, re.DOTALL)
        heading = re.search(r"<h1[^>]*>(.*?)</h1>", response.text, re.DOTALL)
        assert title is not None
        assert heading is not None
        assert "These hearings cannot be compared" in title.group(1)
        assert "These hearings cannot be compared" in heading.group(1)
        assert phrase in visible_text(response.text)
    assert other_refusal.status_code == 400
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", other_refusal.text, re.DOTALL)
    assert heading is not None
    assert "The hearing could not start" in heading.group(1)
    assert "Version 3" in visible_text(other_refusal.text)


def test_turn06b_keep_without_choice_keeps_nothing_and_names_the_choice() -> None:
    """UI-6: keep without a chosen verdict stores nothing and shows the error line."""
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    message = "Choose JUSTIFIED or NOT JUSTIFIED first."
    assert message in script
    keep_start = script.index("keepButton.addEventListener")
    remove_start = script.index("removeButton.addEventListener", keep_start)
    keep_block = script[keep_start:remove_start]
    assert "localStorage.setItem" in keep_block
    choice_check = keep_block.index("verdict.choice")
    store = keep_block.index("localStorage.setItem")
    assert choice_check < store
    assert message in keep_block[:store]
    # The error is cleared on a successful keep, and on a successful remove.
    assert 'setVerdictError(section, "")' in keep_block[store:]
    remove_block = script[remove_start:]
    assert "localStorage.removeItem" in remove_block
    assert 'setVerdictError(section, "")' in remove_block


def test_turn06b_verdict_buttons_share_a_row_and_roles_are_set(app_settings) -> None:
    """UI-6: verdict buttons share a row, with status below and alert/status roles."""

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            run_id, _ = await start_and_wait(
                app, client, app_settings, token="layout-verdict"
            )
            page = await client.get(f"/runs/{run_id}")
            return page.text

    html = asyncio.run(scenario())
    section = re.search(
        r'<section[^>]*class="your-verdict"[^>]*>.*?</section>',
        html,
        re.DOTALL,
    )
    assert section is not None
    section_html = section.group(0)
    actions = re.search(
        r'<div[^>]*class="[^"]*your-verdict-actions[^"]*"[^>]*>.*?</div>',
        section_html,
        re.DOTALL,
    )
    assert actions is not None
    assert "data-your-verdict-keep" in actions.group(0)
    assert "data-your-verdict-remove" in actions.group(0)
    status_tag = re.search(r"<[^>]*data-your-verdict-status[^>]*>", section_html)
    error_tag = re.search(r"<[^>]*data-your-verdict-error[^>]*>", section_html)
    assert status_tag is not None
    assert error_tag is not None
    assert 'role="status"' in status_tag.group(0)
    assert 'role="alert"' in error_tag.group(0)
    assert actions.end() < status_tag.start()

    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"\.your-verdict-actions\s*\{([^}]*)\}", css)
    assert rule is not None
    body = rule.group(1)
    assert "display: flex" in body
    assert "flex-wrap: wrap" in body
    assert "gap:" in body
    assert "margin-top:" in body
    assert "@media (max-width: 360px)" in css
