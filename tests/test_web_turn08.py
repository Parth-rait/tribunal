from __future__ import annotations

import asyncio
import copy
import html as html_lib
import re
from dataclasses import replace
from itertools import product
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
    make_app,
    visible_text,
)

from tribunal.roles import Advocate, Roles
from tribunal.runs import ROLE_STATES, AttemptEntry, Run
from tribunal.settings import load_settings
from tribunal.web.views import build_run_page

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "templates"
STATIC_DIR = REPO_ROOT / "src" / "tribunal" / "web" / "static"


@pytest.fixture
def app_settings():
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _snapshot(
    settings: Any,
    *,
    facts: list[str] | None = None,
    events: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    sheet = copy.deepcopy(settings.cases[0].sheet.model_dump(mode="json"))
    if facts is not None:
        sheet["agreed_facts"] = list(facts)
    return {
        "sheet": sheet,
        "approved_events": list(events or []),
    }


def _make_run(
    settings: Any,
    *,
    state: str = "arguing",
    states: dict[str, str] | None = None,
    answers: dict[str, Any] | None = None,
    facts: list[str] | None = None,
    events: list[dict[str, Any]] | None = None,
    started_at: float = 100.0,
    finished_at: float | None = None,
    run_id: str = "turn08-run",
    version: int = 1,
) -> Run:
    run = Run.create(
        version=version,
        snapshot=_snapshot(settings, facts=facts, events=events),
        role_ids=ALL_IDS,
        now=started_at,
        run_id=run_id,
    )
    run.state = state
    run.finished_at = finished_at
    for role_id, role_state in (states or {}).items():
        entry = run.roles[role_id]
        entry.state = role_state
        entry.changed_at = started_at
        entry.answer = (answers or {}).get(role_id)
    return run


def _states(advocates: tuple[str, ...], judges: tuple[str, ...]) -> dict[str, str]:
    return {
        **dict(zip(ADVOCATE_IDS, advocates, strict=True)),
        **dict(zip(JUDGE_IDS, judges, strict=True)),
    }


def _full_page(
    settings: Any,
    run: Run,
) -> str:
    async def scenario() -> str:
        provider = Provider(settings)
        app = make_app(settings, provider)
        app.state.workflow.register.add(run)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get(f"/runs/{run.id}")
            assert page.status_code == 200
            return page.text

    return asyncio.run(scenario())


def _answer_advocate(claims: list[tuple[str, list[str]]]) -> dict[str, Any]:
    return {
        "position": "A position.",
        "points": [
            {
                "claim": text,
                "evidence": list(evidence),
                "kind": "fact",
                "assumption": None,
            }
            for text, evidence in claims
        ],
        "strongest_point_against": {"point": "against", "answer": "reply"},
        "doubt": "a doubt",
        "closing": "a closing.",
    }


def _answer_judge(
    reasons: list[tuple[str, list[str]]], verdict: str = "JUSTIFIED"
) -> dict[str, Any]:
    return {
        "main_principle": "A principle.",
        "reasons": [
            {
                "reason": text,
                "evidence": list(evidence),
                "kind": "fact",
                "assumption": None,
            }
            for text, evidence in reasons
        ],
        "strongest_objection": {"objection": "objection", "answer": "reply"},
        "doubt": "a doubt",
        "verdict": verdict,
    }


def _run_cases() -> list[
    tuple[
        str,
        str,
        tuple[str, ...],
        tuple[str, ...],
        tuple[str, ...],
        tuple[str, str, str],
    ]
]:
    waiting = ("waiting",) * 3
    done_judges = ("done",) * 3
    done_adv = ("done",) * 4
    return [
        (
            "arguing all waiting",
            "arguing",
            ("waiting", "waiting", "waiting", "waiting"),
            waiting,
            ("done", "working", "waiting", "waiting"),
            ("waiting", "waiting", "waiting"),
        ),
        (
            "arguing one working",
            "arguing",
            ("working", "waiting", "waiting", "waiting"),
            waiting,
            ("done", "working", "waiting", "waiting"),
            ("working", "waiting", "waiting"),
        ),
        (
            "arguing mixed",
            "arguing",
            ("done", "waiting", "working", "done"),
            waiting,
            ("done", "working", "waiting", "waiting"),
            ("waiting", "working", "waiting"),
        ),
        (
            "arguing failed",
            "arguing",
            ("failed", "working", "done", "waiting"),
            waiting,
            ("done", "failed", "waiting", "waiting"),
            ("failed", "waiting", "waiting"),
        ),
        (
            "arguing all done",
            "arguing",
            done_adv,
            waiting,
            ("done", "done", "waiting", "waiting"),
            ("done", "done", "waiting"),
        ),
        (
            "judging none started",
            "judging",
            done_adv,
            waiting,
            ("done", "done", "waiting", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "judging one working",
            "judging",
            done_adv,
            ("working", "waiting", "waiting"),
            ("done", "done", "working", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "judging one done one working",
            "judging",
            done_adv,
            ("done", "working", "waiting"),
            ("done", "done", "working", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "judging all done",
            "judging",
            done_adv,
            done_judges,
            ("done", "done", "done", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "judging failed",
            "judging",
            done_adv,
            ("done", "failed", "working"),
            ("done", "done", "failed", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "judging not run",
            "judging",
            done_adv,
            ("not run", "not run", "not run"),
            ("done", "done", "failed", "waiting"),
            ("done", "done", "flying"),
        ),
        (
            "complete",
            "complete",
            done_adv,
            done_judges,
            ("done", "done", "done", "working"),
            ("done", "done", "done"),
        ),
        (
            "incomplete",
            "incomplete",
            done_adv,
            ("done", "failed", "not run"),
            ("done", "done", "failed", "working"),
            ("done", "done", "failed"),
        ),
        (
            "failed advocates",
            "failed",
            ("failed", "failed", "failed", "failed"),
            ("not run",) * 3,
            ("done", "failed", "failed", "waiting"),
            ("failed", "failed", "failed"),
        ),
        (
            "failed judges",
            "failed",
            done_adv,
            ("not run",) * 3,
            ("done", "done", "failed", "waiting"),
            ("done", "done", "failed"),
        ),
    ]


def test_room_1_room_3_phases_for_every_kind_of_run(app_settings: Any) -> None:
    """ROOM-1, ROOM-3: the four phases follow only from real role states."""

    assert [phase["id"] for phase in _phases_of(app_settings)] == [
        "sheet",
        "argue",
        "rule",
        "decide",
    ]
    for name, run_state, advocates, judges, expected, _mascots in _run_cases():
        run = _make_run(
            app_settings,
            state=run_state,
            states=_states(advocates, judges),
            started_at=100.0,
            finished_at=164.0 if run_state in ("complete", "incomplete", "failed") else None,
        )
        page = build_run_page(run, app_settings)
        phases = page["phases"]
        assert [phase["label"] for phase in phases] == [
            "Sheet read",
            "Four argue",
            "Three rule alone",
            "You decide",
        ], name
        assert tuple(phase["state"] for phase in phases) == expected, name
        assert phases[0]["state"] == "done", name


def _phases_of(settings: Any) -> tuple[dict[str, Any], ...]:
    run = _make_run(settings, state="arguing", states=_states(("waiting",) * 4, ("waiting",) * 3))
    return build_run_page(run, settings)["phases"]


def test_room_2_mascot_states_for_every_kind_of_run(app_settings: Any) -> None:
    """ROOM-2: the wolf, dragon and raven follow only from real role states."""

    for name, run_state, advocates, judges, _expected, expected_mascots in _run_cases():
        run = _make_run(
            app_settings,
            state=run_state,
            states=_states(advocates, judges),
        )
        page = build_run_page(run, app_settings)
        mascots = page["mascots"]
        assert (
            mascots["wolf"],
            mascots["dragon"],
            mascots["raven"],
        ) == expected_mascots, name


def test_room_2_wolf_and_dragon_use_one_shared_rule(app_settings: Any) -> None:
    """ROOM-2: the wolf and the dragon use the same size, states and rule."""

    for left, right in product(ROLE_STATES, repeat=2):
        run = _make_run(
            app_settings,
            state="arguing",
            states=_states((left, right, left, right), ("waiting",) * 3),
        )
        mascots = build_run_page(run, app_settings)["mascots"]
        assert mascots["wolf"] == mascots["dragon"]
        if "failed" in (left, right) or "not run" in (left, right):
            expected = "failed"
        elif left == "done" and right == "done":
            expected = "done"
        elif "working" in (left, right):
            expected = "working"
        else:
            expected = "waiting"
        assert mascots["wolf"] == expected, (left, right)


def test_room_2_raven_sentences_follow_the_states(app_settings: Any) -> None:
    """ROOM-2: the raven says one or two short sentences from the real states."""

    arguing = _run_cases()[0:1]
    del arguing

    def raven(run_state: str, advocates: tuple[str, ...], judges: tuple[str, ...]) -> str:
        run = _make_run(
            app_settings,
            state=run_state,
            states=_states(advocates, judges),
        )
        return build_run_page(run, app_settings)["raven_says"]

    all_waiting = ("waiting",) * 3
    all_done_judges = ("done",) * 3
    assert (
        raven("arguing", ("waiting",) * 4, all_waiting)
        == "All four are writing. I wait for their papers."
    )
    assert (
        raven(
            "arguing",
            ("done", "working", "working", "working"),
            all_waiting,
        )
        == "Jon Snow has handed in a paper. Tyrion Lannister, Daenerys "
        "Targaryen, and Grey Worm are still writing."
    )
    assert (
        raven(
            "arguing",
            ("done", "done", "working", "working"),
            all_waiting,
        )
        == "Jon Snow and Tyrion Lannister have handed in their papers. "
        "Daenerys Targaryen and Grey Worm are still writing."
    )
    assert (
        raven("judging", ("done",) * 4, ("working", "working", "working"))
        == "I have carried all four papers to the bench. Each judge reads them alone."
    )
    assert (
        raven("judging", ("done",) * 4, ("done", "working", "working"))
        == "Judge A has ruled. Judge B and Judge C are still thinking."
    )
    assert (
        raven("judging", ("done",) * 4, ("done", "done", "working"))
        == "Judge A and Judge B have ruled. Judge C is still thinking."
    )
    assert (
        raven("complete", ("done",) * 4, all_done_judges)
        == "All three have ruled, each alone. Now it is your turn."
    )
    assert (
        raven("incomplete", ("done",) * 4, ("done", "failed", "not run"))
        == "Not every seat could finish. What is missing is marked in its place."
    )
    assert (
        raven("failed", ("failed",) * 4, ("not run",) * 3)
        == "This hearing could not be finished. Each place says what happened."
    )


def test_room_5_evidence_rows_show_used_unused_failed_and_no_counts(
    app_settings: Any,
) -> None:
    """ROOM-5: evidence rows list every fact and show use, with no counts."""

    facts = ["First agreed fact.", "Second agreed fact."]
    events = [
        {
            "id": "S1",
            "episode": "S8E6",
            "source": "a source",
            "text": "First approved event.",
            "jon_knew": "He saw it.",
            "approved": True,
        }
    ]
    answers = {
        "jon-snow": _answer_advocate(
            [
                ("Jon rests on F1.", ["F1"]),
                ("Jon also rests on F1 and F2.", ["F1", "F2"]),
            ]
        ),
        "tyrion-lannister": _answer_advocate([("Tyrion uses S1.", ["S1"])]),
        "daenerys-targaryen": _answer_advocate([("A failed role used F1.", ["F1"])]),
        "judge-a": _answer_judge([("Judge A uses F2.", ["F2"])]),
        "judge-b": _answer_judge([("A judge not run used F1.", ["F1"])]),
        "judge-c": _answer_judge([("Judge C uses S1.", ["S1"])]),
    }
    states = _states(
        ("done", "done", "failed", "waiting"),
        ("done", "not run", "done"),
    )
    run = _make_run(
        app_settings,
        state="failed",
        states=states,
        answers=answers,
        facts=facts,
        events=events,
        finished_at=150.0,
    )
    rows = build_run_page(run, app_settings)["evidence_rows"]
    assert [row["number"] for row in rows] == ["F1", "F2", "S1"]
    assert [row["text"] for row in rows] == [
        "First agreed fact.",
        "Second agreed fact.",
        "First approved event.",
    ]
    for row in rows:
        assert set(row) == {"number", "text", "uses"}
        for word in ("count", "total", "number_of"):
            assert not any(word in key for key in row)
        assert [use["role_id"] for use in row["uses"]] == list(ALL_IDS)
        assert [use["kind"] for use in row["uses"]] == [
            "advocate",
            "advocate",
            "advocate",
            "advocate",
            "judge",
            "judge",
            "judge",
        ]
        for use in row["uses"]:
            assert set(use) == {
                "role_id",
                "name",
                "initials",
                "kind",
                "used",
                "claims",
            }
            assert isinstance(use["initials"], str) and use["initials"]
            assert isinstance(use["claims"], tuple)

    by_number = {row["number"]: row for row in rows}
    f1 = {use["role_id"]: use for use in by_number["F1"]["uses"]}
    assert f1["jon-snow"]["used"] is True
    assert f1["jon-snow"]["claims"] == (
        "Jon rests on F1.",
        "Jon also rests on F1 and F2.",
    )
    assert f1["tyrion-lannister"]["used"] is False
    assert f1["tyrion-lannister"]["claims"] == ()
    assert f1["daenerys-targaryen"]["used"] is False
    assert f1["daenerys-targaryen"]["claims"] == ()
    assert f1["grey-worm"]["used"] is False
    assert f1["judge-a"]["used"] is False
    assert f1["judge-b"]["used"] is False
    assert f1["judge-b"]["claims"] == ()
    assert f1["judge-c"]["used"] is False

    f2 = {use["role_id"]: use for use in by_number["F2"]["uses"]}
    assert f2["jon-snow"]["used"] is True
    assert f2["jon-snow"]["claims"] == ("Jon also rests on F1 and F2.",)
    assert f2["tyrion-lannister"]["used"] is False
    assert f2["judge-a"]["used"] is True
    assert f2["judge-a"]["claims"] == ("Judge A uses F2.",)
    assert f2["judge-b"]["used"] is False
    assert f2["judge-c"]["used"] is False

    s1 = {use["role_id"]: use for use in by_number["S1"]["uses"]}
    assert s1["jon-snow"]["used"] is False
    assert s1["tyrion-lannister"]["used"] is True
    assert s1["tyrion-lannister"]["claims"] == ("Tyrion uses S1.",)
    assert s1["daenerys-targaryen"]["used"] is False
    assert s1["judge-a"]["used"] is False
    assert s1["judge-b"]["used"] is False
    assert s1["judge-c"]["used"] is True
    assert s1["judge-c"]["claims"] == ("Judge C uses S1.",)


def test_room_1_room_2_room_3_working_page_is_the_courtroom(
    app_settings: Any,
) -> None:
    """ROOM-1, ROOM-2, ROOM-3: working page is a courtroom; status carries it."""

    run = _make_run(
        app_settings,
        state="arguing",
        states=_states(
            ("working", "waiting", "done", "working"),
            ("waiting", "waiting", "waiting"),
        ),
        answers={"daenerys-targaryen": answer_for("daenerys-targaryen")},
        started_at=100.0,
    )

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        app.state.workflow.register.add(run)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get(f"/runs/{run.id}")
            status = await client.get(f"/runs/{run.id}/status")
            assert page.status_code == 200
            assert status.status_code == 200
            return page.text, status.text

    working_html, status_html = asyncio.run(scenario())
    for html in (working_html, status_html):
        text = visible_text(html)
        assert "The hearing is working" in text
        assert "Run state: arguing" in text
        assert '<ol class="phases" aria-label="Where the hearing is">' in html
        for phase_id in ("sheet", "argue", "rule", "decide"):
            assert f'data-role-id="phase-{phase_id}"' in html
        assert 'data-role-id="phase-sheet" data-role-state="done"' in html
        assert 'data-role-id="phase-argue" data-role-state="working"' in html
        assert 'data-role-id="phase-rule" data-role-state="waiting"' in html
        assert 'data-role-id="phase-decide" data-role-state="waiting"' in html
        assert '<section class="seals courtroom"' in html
        assert 'data-role-id="mascot-wolf" data-role-state="working"' in html
        assert 'data-role-id="mascot-dragon" data-role-state="working"' in html
        assert 'data-role-id="mascot-raven" data-role-state="waiting"' in html
        assert "The wolf keeps the defence" in html
        assert "The dragon keeps the prosecution" in html
        assert "The raven carries the papers" in html
        assert '<p class="raven-says" role="status" data-live="raven">' in html
        assert "The next speaker" in html or "still writing" in html
        assert "A hearing is usually about a minute, at most 10." in html
        assert 'data-live="speaking"' in html
        assert 'href="#paper-jon-snow"' in html
        assert 'href="#paper-judge-a"' in html
        assert 'class="quill" aria-hidden="true"><i></i><i></i><i></i>' in html
        assert 'class="speaking-now"' not in html

    assert '<p class="clock">Time in court <span data-clock data-started="' in working_html
    assert '>0:00</span>' in working_html
    assert "Time in court" not in status_html
    assert '<section class="decide-first" data-decide-first hidden' in working_html
    assert "Let me decide before I see the rulings" in working_html
    assert (
        "The rulings stay covered until you have written your own verdict."
        in working_html
    )
    for role_id in ALL_IDS:
        assert f'id="paper-{role_id}"' in working_html
    assert working_html.index("court-judges") < working_html.index("court-raven")
    assert working_html.index("court-raven") < working_html.index("court-defence")
    assert working_html.index("court-defence") < working_html.index(
        "court-prosecution"
    )
    assert "This page asks for the run's state every 3 seconds." in working_html
    assert "This page asks for the run's state every 3 seconds." in status_html


def test_room_4_finished_workbench_has_five_views_without_a_script(
    app_settings: Any,
) -> None:
    """ROOM-4: the finished page is a workbench of five visible views."""

    answers = {role_id: answer_for(role_id) for role_id in ALL_IDS}
    run = _make_run(
        app_settings,
        state="complete",
        states=_states(("done",) * 4, ("done",) * 3),
        answers=answers,
        started_at=100.0,
        finished_at=164.0,
    )
    run.attempts.append(AttemptEntry("jon-snow", 1, 1, "a/model", outcome="ok"))
    html = _full_page(app_settings, run)
    assert not re.search(r"\shidden(?=[\s>])", html)
    assert "hidden" not in re.findall(r"<section[^>]*>", html)[0]
    views = re.findall(r'<section class="view ([^"]+)" id="([^"]+)" data-view', html)
    assert views == [
        ("rulings", "rulings"),
        ("arguments", "arguments"),
        ("evidence", "evidence"),
        ("your-verdict", "your-verdict"),
        ("record", "record"),
    ]
    nav = re.search(
        r'<nav class="views" aria-label="Parts of this hearing">(.*?)</nav>',
        html,
        re.DOTALL,
    )
    assert nav is not None
    links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', nav.group(1))
    assert links == [
        ("#rulings", "The rulings"),
        ("#arguments", "The arguments"),
        ("#evidence", "The evidence"),
        ("#your-verdict", "Your verdict"),
        ("#record", "The record"),
    ]
    assert "Time in court 1:04" in visible_text(html)
    assert 'class="phases"' in html
    assert 'class="raven-strip"' in html
    assert "The judges" in visible_text(html)
    assert "The advocates" in visible_text(html)
    assert "The evidence" in visible_text(html)
    assert "Your verdict" in visible_text(html)
    assert "Who took part" in visible_text(html)
    assert "The best argument against it, and the doubt" in html
    assert "The best point against me, and my doubt" in html
    assert 'data-pick="jon-snow"' in html
    assert 'data-pick="daenerys-targaryen"' in html
    assert 'aria-pressed="true"' in html
    assert 'aria-pressed="false"' in html
    assert "Next: the arguments" in html
    assert "Next: the evidence" in html
    assert "Next: the record" in html
    assert "The rulings are sealed until you have decided." in html
    assert "Write my verdict" in html
    assert "Break the seal now" in html
    assert 'href="#rulings"' in html
    assert "Which facts did each role rest its case on?" in visible_text(html)
    assert "Nobody used this fact." in html
    assert "<details class=\"record-fold\"" not in html
    assert '<div class="record" tabindex="0" role="region"' in html


def test_room_4_failed_run_shows_the_same_views(app_settings: Any) -> None:
    """ROOM-4: a failed run shows the same views, with rulings as the default."""

    answers = {
        "jon-snow": answer_for("jon-snow"),
        "tyrion-lannister": answer_for("tyrion-lannister"),
        "daenerys-targaryen": answer_for("daenerys-targaryen"),
        "grey-worm": answer_for("grey-worm"),
    }
    run = _make_run(
        app_settings,
        state="failed",
        states=_states(("done",) * 4, ("failed", "not run", "not run")),
        answers=answers,
        started_at=100.0,
        finished_at=140.0,
    )
    html = _full_page(app_settings, run)
    assert not re.search(r"\shidden(?=[\s>])", html)
    assert "This run failed." in visible_text(html)
    assert [name for name, _id in re.findall(
        r'<section class="view ([^"]+)" id="([^"]+)" data-view', html
    )] == ["rulings", "arguments", "evidence", "your-verdict", "record"]
    assert 'data-workbench data-run-state="failed"' in html
    assert "Your verdict" in visible_text(html)
    assert 'class="view-cover"' not in html
    assert "No ruling was given." in html


def test_room_4_ids_are_unique_on_run_and_example_pages(
    app_settings: Any, tmp_path: Path
) -> None:
    """ROOM-4: ids are unique on a run page and on the example with both files."""

    answers = {role_id: answer_for(role_id) for role_id in ALL_IDS}
    run = _make_run(
        app_settings,
        state="complete",
        states=_states(("done",) * 4, ("done",) * 3),
        answers=answers,
        started_at=100.0,
        finished_at=164.0,
    )
    second = _make_run(
        app_settings,
        state="complete",
        states=_states(("done",) * 4, ("done",) * 3),
        answers=answers,
        started_at=100.0,
        finished_at=164.0,
        run_id="turn08-run-2",
        version=2,
    )
    examples_dir = tmp_path / "examples"
    examples_dir.mkdir()
    (examples_dir / "version-1.json").write_text(run.to_json(), encoding="utf-8")
    (examples_dir / "version-2.json").write_text(second.to_json(), encoding="utf-8")
    example_settings = replace(app_settings, root=tmp_path)

    async def scenario() -> tuple[str, str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        app.state.workflow.register.add(run)
        example_app = make_app(example_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get(f"/runs/{run.id}")
            assert page.status_code == 200
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=example_app), base_url="http://test"
            ) as example_client:
                example = await example_client.get("/example")
                assert example.status_code == 200
                return page.text, example.text

    run_html, example_html = asyncio.run(scenario())
    ids = re.findall(r'\sid="([^"]+)"', run_html)
    assert len(ids) == len(set(ids))
    for role_id in ALL_IDS:
        assert ids.count(f"paper-{role_id}") == 1
    example_ids = re.findall(r'\sid="([^"]+)"', example_html)
    assert len(example_ids) == len(set(example_ids))
    assert "v1-rulings" in example_ids and "v2-rulings" in example_ids
    assert "v1-paper-jon-snow" in example_ids
    assert "v2-paper-jon-snow" in example_ids
    assert 'data-workbench' not in example_html
    assert '<nav class="views"' not in example_html
    assert "The other version" not in example_html
    assert "Next: the arguments" not in example_html
    assert "Next: the evidence" not in example_html
    assert "Next: the record" not in example_html
    assert example_html.count('class="role role-judge"') == 6
    assert example_html.count("Version 1:") == 1
    assert example_html.count("Version 2:") == 1
    assert example_html.count("<details class=\"record-fold\"") == 2


def test_room_4_arguments_and_decide_first_are_wired_in_the_script() -> None:
    """ROOM-4, ROOM-6, ROOM-7: the script wires views, pickers, clock and cover."""

    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    for needle in (
        'querySelectorAll("section.view[data-view]")',
        'setAttribute("aria-current", "true")',
        "hashchange",
        "location.hash",
        "sessionStorage",
        "debug" if False else "decideFirstKey",
        "localStorage",
        "data-view-cover",
        "data-clock",
        "data-pick",
        "aria-pressed",
        "js-pick",
        "tabindex",
        "focus(",
    ):
        assert needle in script, needle
    assert "element.style" not in script
    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    assert css.rstrip().endswith("}")
    reduced_at = css.index("@media (prefers-reduced-motion: reduce)")
    assert reduced_at > css.index("@keyframes raven-drift")
    assert ".mascot-asleep" in css
    assert "filter: grayscale(1)" in css
    assert "transform-box: fill-box" in css
    assert ".keeper-flying .mascot-raven .mascot-wing-near" in css
    assert ".keeper-done .mascot" in css
    assert ".views" in css
    assert "position: sticky" in css
    assert "overflow-x: auto" in css
    for media in ("@media (max-width: 760px)", "@media (max-width: 420px)"):
        assert media in css
    for selector in (".court-grid", ".evidence-fact", ".paper-picker"):
        assert selector in css


def test_room_8_no_em_dash_in_templates_or_visible_pages(app_settings: Any) -> None:
    """ROOM-8: no em dash in visible text; film.html is untouched by this turn."""

    for path in sorted(TEMPLATES_DIR.glob("*.html")):
        if path.name == "film.html":
            continue
        assert "\u2014" not in path.read_text(encoding="utf-8"), path

    answers = {role_id: answer_for(role_id) for role_id in ALL_IDS}
    run = _make_run(
        app_settings,
        state="complete",
        states=_states(("done",) * 4, ("done",) * 3),
        answers=answers,
        started_at=100.0,
        finished_at=164.0,
    )

    async def scenario() -> list[str]:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        app.state.workflow.register.add(run)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            hearing = await client.get("/hearing")
            example = await client.get("/example")
            page = await client.get(f"/runs/{run.id}")
            assert hearing.status_code == 200
            assert example.status_code == 200
            assert page.status_code == 200
            return [hearing.text, example.text, page.text]

    for html in asyncio.run(scenario()):
        assert "\u2014" not in html


def test_room_2_start_page_has_the_three_animals(app_settings: Any) -> None:
    """ROOM-2: the start page has the raven, wolf and dragon in their places."""

    async def scenario() -> str:
        provider = Provider(app_settings)
        app = make_app(app_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            page = await client.get("/hearing")
            assert page.status_code == 200
            return page.text

    html = asyncio.run(scenario())
    assert "I carry the papers. Two sides, three judges, and then it is up to you." in html
    raven = re.search(
        r'<div class="keeper keeper-raven keeper-done start-raven".*?</div>',
        html,
        re.DOTALL,
    )
    assert raven is not None
    assert 'data-role-id="mascot-raven"' in raven.group(0)
    assert 'data-role-state="done"' in raven.group(0)
    assert html.index("Start the hearing") < html.index("start-raven")
    people = html[html.index('id="people-title"') :]
    assert 'data-role-id="mascot-wolf" data-role-state="done"' in people
    assert 'data-role-id="mascot-dragon" data-role-state="done"' in people
    assert people.index("The wolf keeps the defence") < people.index("Prosecution")
    assert "The dragon keeps the prosecution" in people


def test_safety_room_texts_are_escaped_and_pages_have_no_style_attribute(
    app_settings: Any,
) -> None:
    """ROOM-2, SEC-1, CSP: raven and sheet texts are escaped; no style attribute."""

    malicious_name = "<script>alert('raven')</script>"
    advocates = tuple(
        Advocate(
            advocate.id,
            malicious_name if advocate.id == "jon-snow" else advocate.name,
            advocate.side,
            advocate.profile,
        )
        for advocate in app_settings.roles.advocates
    )
    bad_roles = Roles(advocates=advocates, judges=app_settings.roles.judges)
    bad_settings = replace(app_settings, roles=bad_roles)
    facts = list(bad_settings.cases[0].sheet.agreed_facts)
    facts[0] = "Fact with <script>alert('sheet')</script>."
    run = _make_run(
        bad_settings,
        state="arguing",
        states=_states(("working", "waiting", "failed", "waiting"), ("waiting",) * 3),
        answers={
            "jon-snow": answer_for("jon-snow"),
        },
        facts=facts,
    )
    # Make the raven name the malicious advocate: put the role in done state
    # while another advocate is still working.
    run.roles["jon-snow"].state = "done"
    run.roles["jon-snow"].answer = answer_for("jon-snow")
    run.roles["tyrion-lannister"].state = "working"
    run.roles["daenerys-targaryen"].state = "working"
    run.roles["grey-worm"].state = "working"
    html = _full_page(bad_settings, run)
    assert "<script>alert('raven')</script>" not in html
    assert "<script>alert('sheet')</script>" not in html
    raven = re.search(
        r'<p class="raven-says"[^>]*>(.*?)</p>', html, re.DOTALL
    )
    assert raven is not None
    assert "&lt;script&gt;alert(&#39;raven&#39;)&lt;/script&gt;" in raven.group(1)
    assert "has handed in a paper." in html_lib.unescape(raven.group(1))
    assert "&lt;script&gt;alert(&#39;sheet&#39;)&lt;/script&gt;" in html
    assert "style=" not in html
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "style=" not in script
    assert ".style" not in script

    async def pages() -> list[str]:
        provider = Provider(bad_settings)
        app = make_app(bad_settings, provider)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            hearing = await client.get("/hearing")
            example = await client.get("/example")
            assert hearing.status_code == 200
            assert example.status_code == 200
            return [hearing.text, example.text]

    for page in asyncio.run(pages()):
        assert "style=" not in page
        assert "<script>alert" not in page


def test_room_2_evidence_row_has_screen_reader_text_and_groups(
    app_settings: Any,
) -> None:
    """ROOM-5: each evidence seal has a screen-reader text in three groups."""

    answers = {
        "jon-snow": _answer_advocate([("Jon uses F1.", ["F1"])]),
        "judge-c": _answer_judge([("Judge C uses F1.", ["F1"])]),
    }
    facts = ["First agreed fact.", "Second agreed fact."]
    run = _make_run(
        app_settings,
        state="incomplete",
        states=_states(("done", "done", "done", "done"), ("done", "failed", "done")),
        answers=answers,
        facts=facts,
    )
    html = _full_page(app_settings, run)
    assert "Jon Snow: used" in html
    assert "Tyrion Lannister: not used" in html
    assert "Judge C: used" in html
    assert "Judge B: not used" in html
    assert "Nobody used this fact." in html
    assert "What they said with it" in html
    assert "Jon uses F1." in html
    assert "Judge C uses F1." in html
    assert "evidence-seal-used" in html
    assert "evidence-seal-unused" in html
    assert 'class="evidence-use-group"' in html
    assert "used by" not in visible_text(html).lower()
