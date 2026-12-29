from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import re
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from web_helpers import KEY, Provider, answer_for, completion

from tribunal.contracts import AdvocateArgument
from tribunal.evidence import number_evidence
from tribunal.model_client import ModelClient
from tribunal.prompts import (
    ARGUMENTS_END,
    ARGUMENTS_START,
    judge_messages,
)
from tribunal.runs import Run
from tribunal.settings import Settings, load_settings
from tribunal.workflow import MIN_CREDIT_DOLLARS, Workflow

REPO_ROOT = Path(__file__).resolve().parents[1]
KEY_PATH = "/key"
CHAT_PATH = "/chat/completions"


@pytest.fixture
def app_settings() -> Settings:
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def _load_tool() -> Any:
    path = REPO_ROOT / "tools" / "order_test.py"
    spec = importlib.util.spec_from_file_location("tribunal_order_test_tool", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def _complete_run(settings: Settings, version: int = 1) -> Run:
    async def scenario() -> Run:
        provider = Provider(settings)
        client = ModelClient(KEY, transport=httpx.MockTransport(provider))
        workflow = Workflow(settings, client, commit="commit-for-order-test")
        run = await workflow.start(
            settings.cases[0].sheet, version, "token-order-test"
        )
        await workflow.wait(run.id)
        assert run.state == "complete"
        return run

    return asyncio.run(scenario())


def _arguments_from(user_content: str) -> list[dict[str, Any]]:
    match = re.search(
        re.escape(ARGUMENTS_START) + r"\n(.*?)\n" + re.escape(ARGUMENTS_END),
        user_content,
        re.DOTALL,
    )
    assert match is not None
    return json.loads(match.group(1))


def _key_response(credit: float | None) -> httpx.Response:
    if credit is None:
        return httpx.Response(200, json={"data": {"limit": 5}})
    return httpx.Response(
        200,
        json={"data": {"limit": 5, "limit_remaining": credit, "usage": 0.4}},
    )


def test_order_parameter_reverses_arguments_and_app_requests_stay_same(
    app_settings: Settings,
) -> None:
    """ISO-5/turn 6: optional order reverses arguments; the app still uses its order."""
    roles = app_settings.roles
    events = tuple(
        item for item in app_settings.cases[0].events if item.approved
    )
    sheet = app_settings.cases[0].sheet
    evidence = number_evidence(sheet.agreed_facts, events)
    arguments = {
        advocate.id: AdvocateArgument.model_validate(answer_for(advocate.id))
        for advocate in roles.advocates
    }
    judge = roles.judges[0]
    default = judge_messages(
        judge, roles, sheet, evidence, arguments, app_settings.prompts
    )
    same_order = tuple(advocate.id for advocate in roles.advocates)
    explicit_same = judge_messages(
        judge,
        roles,
        sheet,
        evidence,
        arguments,
        app_settings.prompts,
        order=same_order,
    )
    reversed_order = tuple(reversed(same_order))
    reversed_messages = judge_messages(
        judge,
        roles,
        sheet,
        evidence,
        arguments,
        app_settings.prompts,
        order=reversed_order,
    )
    assert default == explicit_same
    default_payload = _arguments_from(default[1]["content"])
    reversed_payload = _arguments_from(reversed_messages[1]["content"])
    assert [item["advocate"] for item in reversed_payload] == list(
        reversed([item["advocate"] for item in default_payload])
    )
    sides = [item["side"] for item in reversed_payload]
    assert all(
        left != right for left, right in zip(sides, sides[1:], strict=False)
    )

    async def scenario() -> list[tuple[str, list[str]]]:
        provider = Provider(app_settings)
        client = ModelClient(KEY, transport=httpx.MockTransport(provider))
        workflow = Workflow(app_settings, client, commit="commit-for-order-test")
        run = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-app-order"
        )
        await workflow.wait(run.id)
        seen: list[tuple[str, list[str]]] = []
        for judge_role in roles.judges:
            for request in provider.requests_for(judge_role.id):
                body = json.loads(request.content)
                payload = _arguments_from(body["messages"][1]["content"])
                seen.append(
                    (
                        judge_role.id,
                        [item["advocate"] for item in payload],
                    )
                )
        return seen

    expected = [advocate.name for advocate in roles.advocates]
    seen = asyncio.run(scenario())
    assert len(seen) == 3
    for _judge_id, names in seen:
        assert names == expected


def test_order_test_uses_snapshot_inputs_snapshot_models_three_at_a_time(
    app_settings: Settings, tmp_path: Path
) -> None:
    """Turn 6 #4: snapshot inputs, snapshot model/settings, at most 3 calls at once."""
    tool = _load_tool()
    run = _complete_run(app_settings)
    run.snapshot["sheet"]["question"] = "Only the snapshot question?"
    run.snapshot["prompts"]["rules"] = "SNAPSHOT RULES TEXT"
    run.snapshot["prompts"]["judge"] = (
        "SNAPSHOT JUDGE PROMPT\n{{rules}}\n{{profile}}"
    )
    for judge in app_settings.roles.judges:
        run.snapshot["profiles"][judge.id] = f"SNAPSHOT PROFILE {judge.id}"
        run.snapshot["role_models"][judge.id] = f"snapshot/{judge.id}-model"
    run.snapshot["call_settings"]["temperature"] = 0.37
    run_file = tmp_path / "complete-run.json"
    run_file.write_text(run.to_json(), encoding="utf-8")
    out_file = tmp_path / "order-out.json"

    requests_seen: list[dict[str, Any]] = []
    active = 0
    max_active = 0
    key_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, max_active, key_calls
        if request.method == "GET" and request.url.path.endswith(KEY_PATH):
            key_calls += 1
            return _key_response(5.0)
        assert request.url.path.endswith(CHAT_PATH)
        body = json.loads(request.content)
        requests_seen.append(body)
        active += 1
        max_active = max(max_active, active)
        try:
            await asyncio.sleep(0.02)
            payload = _arguments_from(body["messages"][1]["content"])
            first = payload[0]["advocate"]
            data = answer_for("judge-a")
            data["verdict"] = (
                "JUSTIFIED" if first == "Jon Snow" else "NOT JUSTIFIED"
            )
            return completion(body["model"], "judge-a", answer=data)
        finally:
            active -= 1

    client = ModelClient(KEY, transport=httpx.MockTransport(handler))
    args = tool.build_parser().parse_args(
        ["--run", str(run_file), "--out", str(out_file)]
    )
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = asyncio.run(
        tool.run_command(
            args,
            settings=app_settings,
            client=client,
            out_stream=stdout,
            err_stream=stderr,
        )
    )
    assert code == 0
    assert stderr.getvalue() == ""
    assert key_calls == 1
    assert len(requests_seen) == 6
    assert max_active == 3
    assert out_file.exists()
    assert KEY not in out_file.read_text(encoding="utf-8")

    roles = app_settings.roles
    snapshot_states = run.snapshot["call_settings"]
    canonical_order = [advocate.name for advocate in roles.advocates]
    expected_models = {
        run.snapshot["role_models"][judge.id] for judge in roles.judges
    }
    assert {body["model"] for body in requests_seen} == expected_models
    seen_orders: dict[str, list[list[str]]] = {
        judge.id: [] for judge in roles.judges
    }
    for body in requests_seen:
        system = body["messages"][0]["content"]
        user = body["messages"][1]["content"]
        assert "SNAPSHOT RULES TEXT" in system
        assert "SNAPSHOT JUDGE PROMPT" in system
        assert app_settings.prompts.rules.strip() not in system
        matching = [
            judge.id
            for judge in roles.judges
            if f"SNAPSHOT PROFILE {judge.id}" in system
        ]
        assert len(matching) == 1
        judge_id = matching[0]
        assert app_settings.roles.judges[0].profile not in system
        assert "Only the snapshot question?" in user
        assert app_settings.cases[0].sheet.question not in user
        assert body["temperature"] == 0.37
        assert body["max_tokens"] == snapshot_states["max_output_tokens"]
        assert body["reasoning"]["effort"] == snapshot_states["reasoning_effort"]
        payload = _arguments_from(user)
        seen_orders[judge_id].append([item["advocate"] for item in payload])
    for judge in roles.judges:
        orders = seen_orders[judge.id]
        assert len(orders) == 2
        assert canonical_order in orders
        assert list(reversed(canonical_order)) in orders

    output = json.loads(out_file.read_text(encoding="utf-8"))
    entries = output["judges"]
    assert len(entries) == 3
    for entry in entries:
        assert entry["judge_id"] in {judge.id for judge in roles.judges}
        assert entry["official_verdict"] == "NOT JUSTIFIED"
        same = entry["same_order"]
        reversed_entry = entry["reversed"]
        assert same["answer"]["verdict"] == "JUSTIFIED"
        assert reversed_entry["answer"]["verdict"] == "NOT JUSTIFIED"
        assert set(same["answer"]) == {
            "main_principle",
            "reasons",
            "strongest_objection",
            "doubt",
            "verdict",
        }
        assert same["cost"] is not None
        assert same["cost"] >= 0
        assert same["seconds"] is not None
        assert same["seconds"] >= 0
        assert reversed_entry["cost"] is not None
        assert reversed_entry["seconds"] is not None

    lines = [line for line in stdout.getvalue().splitlines() if line.strip()]
    assert len(lines) == 3
    for judge, line in zip(roles.judges, lines, strict=True):
        assert judge.id in line
        assert "official" in line
        assert "same order" in line
        assert "reversed" in line
        assert "NOT JUSTIFIED" in line
        assert "JUSTIFIED" in line
    assert KEY not in stdout.getvalue()


def test_order_test_retries_invalid_once_and_records_failed_judge(
    app_settings: Settings, tmp_path: Path
) -> None:
    """Turn 6 #4: invalid answer retried once; a judge without valid answer fails."""
    tool = _load_tool()
    run = _complete_run(app_settings)
    run_file = tmp_path / "complete-run.json"
    run_file.write_text(run.to_json(), encoding="utf-8")
    out_file = tmp_path / "order-out.json"

    judge_profiles = {
        judge.id: judge.profile for judge in app_settings.roles.judges
    }
    counts: dict[tuple[str, str], int] = {}
    attempts_seen: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path.endswith(KEY_PATH):
            return _key_response(5.0)
        body = json.loads(request.content)
        system = body["messages"][0]["content"]
        user = body["messages"][1]["content"]
        judge_id = next(
            role_id
            for role_id, profile in judge_profiles.items()
            if profile in system
        )
        payload = _arguments_from(user)
        order_key = (
            "same" if payload[0]["advocate"] == "Jon Snow" else "reversed"
        )
        key = (judge_id, order_key)
        counts[key] = counts.get(key, 0) + 1
        attempts_seen.append(key)
        if judge_id == "judge-b":
            return completion(body["model"], "judge-a", content="not json")
        if judge_id == "judge-a" and order_key == "same" and counts[key] == 1:
            return completion(body["model"], "judge-a", content="not json")
        data = answer_for("judge-a")
        data["verdict"] = (
            "JUSTIFIED" if order_key == "same" else "NOT JUSTIFIED"
        )
        return completion(body["model"], "judge-a", answer=data)

    client = ModelClient(KEY, transport=httpx.MockTransport(handler))
    args = tool.build_parser().parse_args(
        ["--run", str(run_file), "--out", str(out_file)]
    )
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = asyncio.run(
        tool.run_command(
            args,
            settings=app_settings,
            client=client,
            out_stream=stdout,
            err_stream=stderr,
        )
    )
    assert code == 0
    assert stderr.getvalue() == ""
    assert counts[("judge-a", "same")] == 2
    assert counts[("judge-a", "reversed")] == 1
    assert counts[("judge-b", "same")] == 2
    assert counts[("judge-b", "reversed")] == 2
    assert counts[("judge-c", "same")] == 1
    assert counts[("judge-c", "reversed")] == 1

    output = json.loads(out_file.read_text(encoding="utf-8"))
    by_id = {entry["judge_id"]: entry for entry in output["judges"]}
    same_a = by_id["judge-a"]["same_order"]
    assert same_a["answer"]["verdict"] == "JUSTIFIED"
    assert len(same_a["attempts"]) == 2
    assert same_a["attempts"][0]["outcome"] == "malformed"
    assert same_a["attempts"][1]["outcome"] == "ok"
    assert same_a["cost"] == 0.002
    for order_key in ("same_order", "reversed"):
        failed = by_id["judge-b"][order_key]
        assert failed["state"] == "failed"
        assert failed["answer"] is None
        assert failed["verdict"] is None
        assert failed["failure_reason"]
        assert len(failed["attempts"]) == 2
        assert failed["cost"] == 0.002
        assert failed["seconds"] is not None

    lines = [line for line in stdout.getvalue().splitlines() if line.strip()]
    assert len(lines) == 3
    judge_b_line = next(line for line in lines if "judge-b" in line)
    assert judge_b_line.count("failed") == 2
    assert "official" in judge_b_line
    assert "same order" in judge_b_line
    assert "reversed" in judge_b_line
    assert KEY not in stdout.getvalue()


def test_order_test_checks_credit_with_app_minimum_before_any_call(
    app_settings: Settings, tmp_path: Path
) -> None:
    """Turn 6 #4: below the app's minimum credit, no model call and no output."""
    tool = _load_tool()
    run = _complete_run(app_settings)
    run_file = tmp_path / "complete-run.json"
    run_file.write_text(run.to_json(), encoding="utf-8")
    out_file = tmp_path / "order-out.json"
    chat_calls = 0
    key_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chat_calls, key_calls
        if request.method == "GET" and request.url.path.endswith(KEY_PATH):
            key_calls += 1
            return _key_response(MIN_CREDIT_DOLLARS - 0.01)
        chat_calls += 1
        raise AssertionError("no model call is allowed below minimum credit")

    client = ModelClient(KEY, transport=httpx.MockTransport(handler))
    args = tool.build_parser().parse_args(
        ["--run", str(run_file), "--out", str(out_file)]
    )
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = asyncio.run(
        tool.run_command(
            args,
            settings=app_settings,
            client=client,
            out_stream=stdout,
            err_stream=stderr,
        )
    )
    assert code == 1
    assert key_calls == 1
    assert chat_calls == 0
    assert not out_file.exists()
    assert "credit" in stderr.getvalue().lower()
    assert KEY not in stderr.getvalue()
    assert KEY not in stdout.getvalue()


def test_order_test_refuses_a_run_that_is_not_complete(
    app_settings: Settings, tmp_path: Path
) -> None:
    """Turn 6 #4: only a complete run file is accepted."""
    tool = _load_tool()
    run = _complete_run(app_settings)
    run.state = "incomplete"
    run_file = tmp_path / "incomplete-run.json"
    run_file.write_text(run.to_json(), encoding="utf-8")
    out_file = tmp_path / "order-out.json"
    provider = Provider(app_settings)
    client = ModelClient(KEY, transport=httpx.MockTransport(provider))
    args = tool.build_parser().parse_args(
        ["--run", str(run_file), "--out", str(out_file)]
    )
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = asyncio.run(
        tool.run_command(
            args,
            settings=app_settings,
            client=client,
            out_stream=stdout,
            err_stream=stderr,
        )
    )
    assert code == 1
    assert not out_file.exists()
    assert provider.requests == []
    assert "complete" in stderr.getvalue().lower()
    assert KEY not in stderr.getvalue()
    assert KEY not in stdout.getvalue()
