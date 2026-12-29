from __future__ import annotations

import asyncio
import copy
import importlib.util
import inspect
import io
import json
import logging
import sys
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path
from typing import Any

import httpx
import pytest

from tribunal.contracts import ChargeSheet
from tribunal.model_client import ModelClient
from tribunal.prompts import (
    ARGUMENTS_END,
    ARGUMENTS_START,
    CHARGE_SHEET_END,
    CHARGE_SHEET_START,
    EVIDENCE_END,
    EVIDENCE_START,
)
from tribunal.roles import Roles
from tribunal.runs import Run, RunRegister
from tribunal.settings import Settings, load_settings
from tribunal.workflow import (
    BUSY_DELAYS,
    MAX_RUNS_PER_DAY,
    MIN_CREDIT_DOLLARS,
    CreditNotKnownRefused,
    NotEnoughCreditRefused,
    RunWorkingRefused,
    SheetRefused,
    StartRefused,
    TooManyRunsRefused,
    UnknownCaseRefused,
    UnknownVersionRefused,
    Workflow,
)

KEY = "test-key-workflow-123"
ADVOCATE_IDS = ("jon-snow", "tyrion-lannister", "daenerys-targaryen", "grey-worm")
JUDGE_IDS = ("judge-a", "judge-b", "judge-c")
ALL_IDS = ADVOCATE_IDS + JUDGE_IDS

ADVOCATE_ANSWER: dict[str, Any] = {
    "position": "Jon was justified.",
    "points": [
        {"claim": "one", "evidence": ["F1"], "kind": "fact", "assumption": None},
        {"claim": "two", "evidence": ["F2"], "kind": "inference", "assumption": None},
        {"claim": "three", "evidence": ["F3"], "kind": "fact", "assumption": None},
    ],
    "strongest_point_against": {"point": "against", "answer": "reply"},
    "doubt": "a doubt",
    "closing": "short closing",
}

JUDGE_ANSWER: dict[str, Any] = {
    "main_principle": "A principle.",
    "reasons": [
        {"reason": "r1", "evidence": ["F1"], "kind": "fact", "assumption": None},
        {"reason": "r2", "evidence": ["F2"], "kind": "inference", "assumption": None},
    ],
    "strongest_objection": {"objection": "o", "answer": "a"},
    "doubt": "d",
    "verdict": "NOT JUSTIFIED",
}


def answer_for(role_id: str) -> dict[str, Any]:
    if role_id in ADVOCATE_IDS:
        data = copy.deepcopy(ADVOCATE_ANSWER)
        data["position"] = f"Position from {role_id}."
        data["points"][0]["claim"] = f"Claim from {role_id}."
    else:
        data = copy.deepcopy(JUDGE_ANSWER)
        data["doubt"] = f"Doubt from {role_id}."
        data["reasons"][0]["reason"] = f"Reason from {role_id}."
    return data


def role_for_body(body: dict[str, Any], roles: Roles) -> str:
    system = body["messages"][0]["content"]
    for advocate in roles.advocates:
        if advocate.profile in system:
            return advocate.id
    for judge in roles.judges:
        if judge.profile in system:
            return judge.id
    raise AssertionError("request does not match any role profile")


def completion(
    model: str,
    role_id: str,
    *,
    answer: dict[str, Any] | None = None,
    usage: dict[str, Any] | None | object = ...,
    finish_reason: str = "stop",
    reported_model: str | None = None,
    provider: str | None = "Provider One",
    content: str | None = None,
) -> httpx.Response:
    if content is None:
        content = json.dumps(answer_for(role_id) if answer is None else answer)
    body: dict[str, Any] = {
        "id": f"req-{role_id}",
        "model": model if reported_model is None else reported_model,
        "choices": [
            {
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
    }
    if provider is not None:
        body["provider"] = provider
    if usage is ...:
        body["usage"] = {
            "prompt_tokens": 11,
            "completion_tokens": 22,
            "cost": 0.001,
        }
    elif usage is not None:
        body["usage"] = usage
    return httpx.Response(200, json=body)


class Provider:
    """Fake OpenRouter through httpx.MockTransport."""

    def __init__(
        self,
        settings: Settings,
        *,
        credit: Any = 5.0,
        behaviour: Any = None,
        before_response: Any = None,
    ) -> None:
        self.settings = settings
        self.credit = credit
        self.behaviour = behaviour
        self.before_response = before_response
        self.requests: list[httpx.Request] = []
        self.key_requests = 0
        self.role_calls: dict[str, int] = {}

    @property
    def model_requests(self) -> list[httpx.Request]:
        return [
            request
            for request in self.requests
            if request.url.path.endswith("/chat/completions")
        ]

    def requests_for(self, role_id: str) -> list[httpx.Request]:
        return [
            request
            for request in self.model_requests
            if role_for_body(json.loads(request.content), self.settings.roles)
            == role_id
        ]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "GET" and request.url.path.endswith("/key"):
            self.key_requests += 1
            value = self.credit
            if callable(value):
                value = value(self.key_requests)
            if isinstance(value, Exception):
                raise value
            if value is None:
                return httpx.Response(200, json={"data": {"limit": 5}})
            return httpx.Response(
                200,
                json={
                    "data": {
                        "limit": 5,
                        "limit_remaining": value,
                        "usage": 0.4,
                    }
                },
            )
        body = json.loads(request.content)
        role_id = role_for_body(body, self.settings.roles)
        self.role_calls[role_id] = self.role_calls.get(role_id, 0) + 1
        count = self.role_calls[role_id]
        response = None
        if self.behaviour is not None:
            response = self.behaviour(role_id, count, request)
        if inspect.isawaitable(response):
            response = await response
        if self.before_response is not None:
            self.before_response(role_id, count, request)
        if isinstance(response, BaseException):
            raise response
        if response is None:
            response = completion(body["model"], role_id)
        return response


def make_workflow(
    settings: Settings,
    provider: Provider,
    **kwargs: Any,
) -> tuple[Workflow, RunRegister, list[float]]:
    client = ModelClient(KEY, transport=httpx.MockTransport(provider))
    register = kwargs.pop("register", None)
    if register is None:
        register = RunRegister()
    sleep_calls: list[float] = kwargs.pop("sleep_calls", [])

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    if "sleep" not in kwargs:
        kwargs["sleep"] = fake_sleep
    if "uniform" not in kwargs:
        kwargs["uniform"] = lambda low, high: 0.0
    if "commit" not in kwargs:
        kwargs["commit"] = "commit-for-tests"
    workflow = Workflow(settings, client, register=register, **kwargs)
    return workflow, register, sleep_calls


def run_once_sync(
    workflow: Workflow,
    settings: Settings,
    *,
    version: int = 1,
    token: str = "token-1",
    sheet: str | bytes | ChargeSheet | None = None,
) -> Run:
    async def go() -> Run:
        chosen = settings.cases[0].sheet if sheet is None else sheet
        run = await workflow.start(chosen, version, token)
        await workflow.wait(run.id)
        return run

    return asyncio.run(go())


@pytest.fixture
def app_settings() -> Settings:
    return load_settings(env={"OPENROUTER_API_KEY": KEY})


def extract_block(text: str, start: str, end: str) -> Any:
    lines = text.splitlines()
    start_index = lines.index(start)
    end_index = lines.index(end)
    return json.loads("\n".join(lines[start_index + 1 : end_index]))


def test_full_version_1_run_completes_with_all_seven_roles(app_settings: Settings) -> None:
    """The workflow runs 4 advocates then 3 judges and ends complete (VER-1)."""
    provider = Provider(app_settings)
    workflow, register, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, version=1)
    assert run.state == "complete"
    assert register.working() is None
    assert run.finished_at is not None
    assert list(run.roles) == list(app_settings.roles.role_ids)
    for role_id in ALL_IDS:
        entry = run.roles[role_id]
        assert entry.state == "done"
        assert entry.answer == answer_for(role_id)
        assert entry.failure_reason is None
    assert len(provider.model_requests) == 7
    assert provider.key_requests == 1
    assert len(run.attempts) == 7
    for attempt in run.attempts:
        assert attempt.attempt == 1
        assert attempt.call == 1
        assert attempt.outcome == "ok"
        assert attempt.model_reported == attempt.model_asked
        assert attempt.company_reported == "Provider One"
        assert attempt.http_status == 200
        assert attempt.tokens_in == 11
        assert attempt.tokens_out == 22
        assert attempt.cost == 0.001
        assert attempt.start is not None and attempt.end is not None
        assert attempt.end >= attempt.start
    assert run.cost == pytest.approx(0.007)
    assert run.tokens_in == 77
    assert run.tokens_out == 154
    assert run.tokens == 231
    version_one_model = app_settings.versions.resolve(1).role_models
    asked_models = {
        json.loads(request.content)["model"] for request in provider.model_requests
    }
    assert asked_models == set(version_one_model.values())
    assert len(asked_models) == 1


def test_version_2_run_uses_the_seven_role_models(app_settings: Settings) -> None:
    """VER-1 / VER-2: version 2 asks each role's own model from the list."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, version=2)
    assert run.state == "complete"
    assert run.version == 2
    expected = app_settings.versions.resolve(2).role_models
    for role_id in ALL_IDS:
        requests = provider.requests_for(role_id)
        assert len(requests) == 1
        assert json.loads(requests[0].content)["model"] == expected[role_id]
        assert run.roles[role_id].state == "done"
    assert len(set(expected.values())) == 7


def _normalised_request(request: httpx.Request) -> tuple[Any, ...]:
    raw = request.content
    body = json.loads(raw)
    model = body["model"]
    needle = json.dumps(model).encode()
    normalised_body = raw.replace(needle, b'"MODEL"', 1)
    headers = dict(request.headers)
    headers["content-length"] = str(len(normalised_body))
    return (
        request.method,
        str(request.url),
        tuple(sorted(headers.items())),
        normalised_body,
    )


def test_ver_3_version_1_and_version_2_requests_differ_only_in_model_name(
    app_settings: Settings,
) -> None:
    """VER-3: same sheet and fake answers give identical requests but model name."""
    captured: dict[int, dict[str, tuple[Any, ...]]] = {}
    raw_requests: dict[int, list[httpx.Request]] = {}
    for version in (1, 2):
        provider = Provider(app_settings)
        workflow, _, _ = make_workflow(app_settings, provider)
        run = run_once_sync(
            workflow, app_settings, version=version, token=f"token-{version}"
        )
        assert run.state == "complete"
        raw_requests[version] = list(provider.model_requests)
        assert len(raw_requests[version]) == 7
        captured[version] = {}
        for role_id in ALL_IDS:
            requests = provider.requests_for(role_id)
            assert len(requests) == 1
            captured[version][role_id] = _normalised_request(requests[0])
        for request in raw_requests[version]:
            headers = dict(request.headers)
            assert headers["authorization"] == f"Bearer {KEY}"
            assert headers["content-type"].startswith("application/json")
            assert int(headers["content-length"]) == len(request.content)
    assert captured[1] == captured[2]
    for role_id in ALL_IDS:
        normalised_headers = dict(captured[1][role_id][2])
        assert normalised_headers["content-length"] == str(
            len(captured[1][role_id][3])
        )

    bodies_one = [json.loads(r.content) for r in raw_requests[1]]
    bodies_two = [json.loads(r.content) for r in raw_requests[2]]
    effort = app_settings.versions.resolve(1).call_settings.reasoning_effort
    for body in (*bodies_one, *bodies_two):
        assert body["reasoning"] == {"effort": effort}
    assert len({body["model"] for body in bodies_one}) == 1
    assert len({body["model"] for body in bodies_two}) == 7
    v2_models = set(app_settings.versions.resolve(2).role_models.values())
    for request in raw_requests[2]:
        body = json.loads(request.content)
        assert body["model"] in v2_models


def test_iso_1_each_advocate_request_holds_only_its_own_profile(
    app_settings: Settings,
) -> None:
    """ISO-1: an advocate's request has instructions, own profile, sheet, evidence."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    roles = app_settings.roles
    facts = app_settings.cases[0].sheet.agreed_facts
    for advocate in roles.advocates:
        requests = provider.requests_for(advocate.id)
        assert len(requests) == 1
        body = json.loads(requests[0].content)
        messages = body["messages"]
        assert [item["role"] for item in messages] == ["system", "user"]
        system, user = messages[0]["content"], messages[1]["content"]
        assert app_settings.prompts.rules in system
        assert advocate.profile in system
        for other in roles.advocates + roles.judges:
            if other.id != advocate.id:
                assert other.profile not in system
                assert other.profile not in user
        assert ARGUMENTS_START not in user
        sheet_payload = extract_block(user, CHARGE_SHEET_START, CHARGE_SHEET_END)
        assert sheet_payload["question"] == app_settings.cases[0].sheet.question
        assert "agreed_facts" not in sheet_payload
        evidence_payload = extract_block(user, EVIDENCE_START, EVIDENCE_END)
        assert [item["number"] for item in evidence_payload][: len(facts)] == [
            f"F{index}" for index in range(1, len(facts) + 1)
        ]


def test_iso_2_each_judge_request_holds_only_own_profile_and_checked_arguments(
    app_settings: Settings,
) -> None:
    """ISO-2: a judge gets own profile, sheet, evidence, 4 arguments, no judge data."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    roles = app_settings.roles
    for judge in roles.judges:
        requests = provider.requests_for(judge.id)
        assert len(requests) == 1
        body = json.loads(requests[0].content)
        system = body["messages"][0]["content"]
        user = body["messages"][1]["content"]
        assert judge.profile in system
        for other in roles.judges:
            if other.id != judge.id:
                assert other.profile not in system
                assert other.profile not in user
        for advocate in roles.advocates:
            assert advocate.profile not in system
            assert advocate.profile not in user
        arguments_payload = extract_block(user, ARGUMENTS_START, ARGUMENTS_END)
        assert len(arguments_payload) == 4
        for role_id in JUDGE_IDS:
            if role_id != judge.id:
                assert f"Doubt from {role_id}." not in user
                assert f"Doubt from {role_id}." not in system
        assert "verdict" not in json.dumps(arguments_payload).lower()


def test_iso_3_no_judge_is_called_until_all_four_advocates_succeed(
    app_settings: Settings,
) -> None:
    """ISO-3: judges are only called after all 4 advocates have succeeded."""
    responded: list[str] = []
    violations: list[str] = []

    def before(role_id: str, count: int, request: httpx.Request) -> None:
        if role_id in JUDGE_IDS:
            if sorted(responded) != sorted(ADVOCATE_IDS):
                violations.append(role_id)
        else:
            responded.append(role_id)

    provider = Provider(app_settings, before_response=before)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    assert violations == []
    assert provider.role_calls == {role_id: 1 for role_id in ALL_IDS}


def test_iso_3_a_failed_advocate_stops_the_run_and_no_judge_is_called(
    app_settings: Settings,
) -> None:
    """ISO-3 / FAIL-3: an advocate that fails twice stops the run before judges."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "grey-worm":
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content="not json",
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "failed"
    assert register.working() is None
    assert run.roles["grey-worm"].state == "failed"
    assert "required form" in run.roles["grey-worm"].failure_reason
    for judge_id in JUDGE_IDS:
        assert run.roles[judge_id].state == "not run"
        assert provider.requests_for(judge_id) == []
    for advocate_id in ADVOCATE_IDS:
        if advocate_id != "grey-worm":
            assert run.roles[advocate_id].state == "done"
            assert run.roles[advocate_id].answer is not None
    assert provider.role_calls["grey-worm"] == 2
    assert provider.role_calls["jon-snow"] == 1


def test_iso_4_each_call_is_separate_with_no_shared_history_even_one_model(
    app_settings: Settings,
) -> None:
    """ISO-4: 7 separate calls, each with only system and user messages."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, version=1)
    assert run.state == "complete"
    assert len(provider.model_requests) == 7
    for request in provider.model_requests:
        body = json.loads(request.content)
        assert [item["role"] for item in body["messages"]] == ["system", "user"]
        text = json.dumps(body["messages"])
        assert "assistant" not in text
        assert "version" not in text.lower()
        assert KEY not in text
    for advocate_id in ADVOCATE_IDS:
        request = provider.requests_for(advocate_id)[0]
        user = json.loads(request.content)["messages"][1]["content"]
        for other in ADVOCATE_IDS:
            if other != advocate_id:
                assert f"Claim from {other}." not in user
                assert f"Claim from {other}." not in json.loads(request.content)[
                    "messages"
                ][0]["content"]


def test_iso_5_every_judge_gets_the_same_arguments_in_alternating_order(
    app_settings: Settings,
) -> None:
    """ISO-5: all 3 judges receive identical argument lists with sides alternating."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    payloads = []
    for judge_id in JUDGE_IDS:
        request = provider.requests_for(judge_id)[0]
        user = json.loads(request.content)["messages"][1]["content"]
        payloads.append(extract_block(user, ARGUMENTS_START, ARGUMENTS_END))
    assert payloads[0] == payloads[1] == payloads[2]
    names = [item["advocate"] for item in payloads[0]]
    sides = [item["side"] for item in payloads[0]]
    assert names == [role.name for role in app_settings.roles.advocates]
    assert all(left != right for left, right in pairwise(sides))
    assert [item["argument"]["position"] for item in payloads[0]] == [
        f"Position from {role.id}." for role in app_settings.roles.advocates
    ]


def test_fail_1_retry_uses_same_model_and_same_messages_and_2_attempts_in_all(
    app_settings: Settings,
) -> None:
    """FAIL-1: a retryable failure gets one more try with the same model and input."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-a" and count == 1:
            return httpx.ReadTimeout("slow", request=request)
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    requests = provider.requests_for("judge-a")
    assert len(requests) == 2
    assert requests[0].content == requests[1].content
    entries = [item for item in run.attempts if item.role == "judge-a"]
    assert [item.attempt for item in entries] == [1, 2]
    assert [item.call for item in entries] == [1, 2]
    assert [item.outcome for item in entries] == ["timeout", "ok"]
    assert {item.model_asked for item in entries} == {
        app_settings.versions.resolve(1).role_models["judge-a"]
    }
    assert run.roles["judge-a"].state == "done"
    for role_id in ALL_IDS:
        if role_id != "judge-a":
            assert provider.role_calls[role_id] == 1


def test_fail_1_a_role_stops_after_two_failed_attempts(app_settings: Settings) -> None:
    """FAIL-1: after 2 attempts a role fails and is not asked a third time."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return completion(
                json.loads(request.content)["model"], role_id, content="not json"
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "incomplete"
    assert provider.role_calls["judge-b"] == 2
    requests = provider.requests_for("judge-b")
    assert len(requests) == 2
    assert requests[0].content == requests[1].content
    entries = [item for item in run.attempts if item.role == "judge-b"]
    assert [item.outcome for item in entries] == ["malformed", "malformed"]
    assert [item.attempt for item in entries] == [1, 2]
    assert run.roles["judge-b"].state == "failed"
    assert "required form" in run.roles["judge-b"].failure_reason
    assert run.roles["judge-a"].state == "done"
    assert run.roles["judge-c"].state == "done"


def test_fail_1_busy_does_not_use_up_an_attempt_and_uses_delays(
    app_settings: Settings,
) -> None:
    """FAIL-1: busy waits 5 and 10 seconds, asks again, and uses one attempt."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-a" and count <= 2:
            return httpx.Response(
                429,
                json={"error": {"code": 429, "message": "busy"}},
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, sleep_calls = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    assert sleep_calls == [5.0, 10.0]
    assert provider.role_calls["judge-a"] == 3
    entries = [item for item in run.attempts if item.role == "judge-a"]
    assert [item.outcome for item in entries] == ["busy", "busy", "ok"]
    assert [item.attempt for item in entries] == [1, 1, 1]
    assert [item.call for item in entries] == [1, 2, 3]
    assert {item.model_asked for item in entries} == {
        app_settings.versions.resolve(1).role_models["judge-a"]
    }
    requests = provider.requests_for("judge-a")
    assert len(requests) == 3
    assert requests[0].content == requests[1].content == requests[2].content
    assert entries[0].http_status == 429
    assert entries[1].http_status == 429


def test_fail_1_after_five_busy_retries_the_role_fails_as_busy(
    app_settings: Settings,
) -> None:
    """FAIL-1: at most 5 busy retries per role: waits 5,10,20,30,45 then fails."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-a":
            return httpx.Response(
                429, json={"error": {"code": 429, "message": "busy"}}
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, sleep_calls = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "incomplete"
    assert sleep_calls == list(BUSY_DELAYS) == [5.0, 10.0, 20.0, 30.0, 45.0]
    assert provider.role_calls["judge-a"] == 6
    entries = [item for item in run.attempts if item.role == "judge-a"]
    assert len(entries) == 6
    assert [item.outcome for item in entries] == ["busy"] * 6
    assert [item.attempt for item in entries] == [1] * 6
    assert [item.call for item in entries] == [1, 2, 3, 4, 5, 6]
    assert run.roles["judge-a"].state == "failed"
    assert "busy" in run.roles["judge-a"].failure_reason
    assert run.roles["judge-b"].state == "done"
    assert run.roles["judge-c"].state == "done"
    for role_id in ADVOCATE_IDS:
        assert run.roles[role_id].state == "done"


@pytest.mark.parametrize(
    ("retry_after", "first_delay", "expected_wait"),
    [
        ("100", 5.0, 62.5),
        ("25", 5.0, 27.5),
        ("1", 5.0, 7.5),
        (None, 5.0, 7.5),
    ],
)
def test_fail_1_retry_after_extends_the_wait_up_to_60_plus_jitter(
    app_settings: Settings,
    retry_after: str | None,
    first_delay: float,
    expected_wait: float,
) -> None:
    """FAIL-1: wait longer if Retry-After asks, at most 60, plus up to 3 seconds."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-a" and count == 1:
            headers = {} if retry_after is None else {"Retry-After": retry_after}
            return httpx.Response(
                429,
                json={"error": {"code": 429, "message": "busy"}},
                headers=headers,
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, sleep_calls = make_workflow(
        app_settings,
        provider,
        busy_delays=(first_delay,),
        max_busy_retries=1,
        uniform=lambda low, high: 2.5,
    )
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    assert sleep_calls == [expected_wait]
    assert provider.role_calls["judge-a"] == 2


def test_fail_1_waiting_never_goes_past_the_end_of_the_run(
    app_settings: Settings,
) -> None:
    """FAIL-6 / FAIL-1: a busy wait that would pass the run limit does not happen."""
    now = [0.0]

    async def fake_clock_sleep(delay: float) -> None:
        sleep_calls.append(delay)
        now[0] += delay

    sleep_calls: list[float] = []

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-a":
            return httpx.Response(
                429, json={"error": {"code": 429, "message": "busy"}}
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(
        app_settings,
        provider,
        sleep=fake_clock_sleep,
        clock=lambda: now[0],
        run_time_limit_seconds=12.0,
    )
    run = run_once_sync(workflow, app_settings, token="token-deadline")
    assert sleep_calls == [5.0]
    assert provider.role_calls["judge-a"] == 2
    assert run.state == "incomplete"
    assert run.roles["judge-a"].state == "failed"
    assert "time limit" in run.roles["judge-a"].failure_reason
    assert register.working() is None


def test_fail_2_refused_fails_at_once_and_sends_no_judges(
    app_settings: Settings,
) -> None:
    """FAIL-2: a refused advocate fails at once; run failed, no judge called."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "jon-snow":
            return httpx.Response(
                401,
                json={"error": {"code": 401, "message": "bad key for this call"}},
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, sleep_calls = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "failed"
    assert sleep_calls == []
    assert provider.role_calls["jon-snow"] == 1
    assert [item.outcome for item in run.attempts if item.role == "jon-snow"] == [
        "refused"
    ]
    entry = [item for item in run.attempts if item.role == "jon-snow"][0]
    assert entry.http_status == 401
    assert entry.error_code == 401
    assert entry.provider_error == "bad key for this call"
    assert run.roles["jon-snow"].state == "failed"
    assert "refused" in run.roles["jon-snow"].failure_reason
    assert "bad key for this call" in run.roles["jon-snow"].failure_reason
    for judge_id in JUDGE_IDS:
        assert provider.role_calls.get(judge_id, 0) == 0
        assert run.roles[judge_id].state == "not run"
    for advocate_id in ADVOCATE_IDS:
        if advocate_id != "jon-snow":
            assert run.roles[advocate_id].state == "done"
            assert run.roles[advocate_id].answer is not None


def test_fail_2_a_refused_judge_fails_at_once_and_gives_an_incomplete_run(
    app_settings: Settings,
) -> None:
    """FAIL-2 / FAIL-4: a refused judge is not retried; the run is incomplete."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return httpx.Response(
                400, json={"error": {"code": 400, "message": "model not found"}}
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, sleep_calls = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "incomplete"
    assert sleep_calls == []
    assert provider.role_calls["judge-b"] == 1
    assert run.roles["judge-b"].state == "failed"
    assert run.roles["judge-a"].state == "done"
    assert run.roles["judge-c"].state == "done"
    assert run.roles["judge-a"].answer is not None
    assert run.roles["judge-c"].answer is not None


@pytest.mark.parametrize(
    "failed_judges",
    [("judge-a",), ("judge-a", "judge-c"), ("judge-b",)],
)
def test_fail_4_one_or_two_failed_judges_make_the_run_incomplete(
    app_settings: Settings, failed_judges: tuple[str, ...]
) -> None:
    """FAIL-4: with 1 or 2 failed judges the run is incomplete and the rest show."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in failed_judges:
            return completion(
                json.loads(request.content)["model"], role_id, content="not json"
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "incomplete"
    for judge_id in JUDGE_IDS:
        if judge_id in failed_judges:
            assert run.roles[judge_id].state == "failed"
            assert run.roles[judge_id].answer is None
            assert run.roles[judge_id].failure_reason
            assert provider.role_calls[judge_id] == 2
        else:
            assert run.roles[judge_id].state == "done"
            assert run.roles[judge_id].answer == answer_for(judge_id)
            assert provider.role_calls[judge_id] == 1


def test_fail_4_all_three_judges_fail_makes_the_run_failed(
    app_settings: Settings,
) -> None:
    """FAIL-4: when all 3 judges fail, the run is failed."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            return httpx.Response(
                403, json={"error": {"code": 403, "message": "no access"}}
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "failed"
    for judge_id in JUDGE_IDS:
        assert run.roles[judge_id].state == "failed"
        assert provider.role_calls[judge_id] == 1
    for advocate_id in ADVOCATE_IDS:
        assert run.roles[advocate_id].state == "done"


def test_fail_5_no_combined_verdict_count_or_majority(
    app_settings: Settings,
) -> None:
    """FAIL-5: three separate rulings, no combined verdict, count or majority."""
    verdicts = {
        "judge-a": "JUSTIFIED",
        "judge-b": "NOT JUSTIFIED",
        "judge-c": "JUSTIFIED",
    }

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id in JUDGE_IDS:
            answer = answer_for(role_id)
            answer["verdict"] = verdicts[role_id]
            return completion(
                json.loads(request.content)["model"], role_id, answer=answer
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings)
    assert run.state == "complete"
    for judge_id, verdict in verdicts.items():
        assert run.roles[judge_id].answer["verdict"] == verdict
    data = run.to_dict()
    assert "verdict" not in data
    assert set(data["roles"]) == set(ALL_IDS)

    def keys(value: Any) -> list[str]:
        found: list[str] = []
        if isinstance(value, dict):
            for key, item in value.items():
                found.append(str(key).lower())
                found.extend(keys(item))
        elif isinstance(value, list):
            for item in value:
                found.extend(keys(item))
        return found

    all_keys = keys(data)
    for banned in ("majority", "combined", "winner", "tally", "summary"):
        assert not any(banned in key for key in all_keys)
    text = run.to_json().lower()
    for banned in ("majority", "combined verdict", "winner"):
        assert banned not in text


def test_fail_6_run_ends_at_the_time_limit_and_marks_working_roles_failed(
    app_settings: Settings,
) -> None:
    """FAIL-6: the run stops at its limit; working roles become failed, none work."""
    import time

    async def hang() -> None:
        await asyncio.sleep(5)
        return None

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "grey-worm":
            return hang()
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(
        app_settings, provider, run_time_limit_seconds=0.15
    )
    started = time.monotonic()
    run = run_once_sync(workflow, app_settings, token="token-limit")
    elapsed = time.monotonic() - started
    assert elapsed < 2.0
    assert run.state == "failed"
    assert register.working() is None
    assert run.roles["grey-worm"].state == "failed"
    assert "time limit" in run.roles["grey-worm"].failure_reason
    for judge_id in JUDGE_IDS:
        assert run.roles[judge_id].state == "not run"
        assert provider.role_calls.get(judge_id, 0) == 0
    for role in run.roles.values():
        assert role.state in ("done", "failed", "not run")
    for advocate_id in ADVOCATE_IDS:
        if advocate_id != "grey-worm":
            assert run.roles[advocate_id].state == "done"
    assert all(item.outcome != "sent" for item in run.attempts)
    stopped = [item for item in run.attempts if item.role == "grey-worm"]
    assert [item.outcome for item in stopped] == ["timeout"]
    assert stopped[0].end is not None


def test_fail_6_time_limit_during_judging_marks_working_judge_failed(
    app_settings: Settings,
) -> None:
    """FAIL-6 / FAIL-4: limit while judging: working judge failed, run incomplete."""
    async def hang() -> None:
        await asyncio.sleep(5)
        return None

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-c":
            return hang()
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(
        app_settings, provider, run_time_limit_seconds=0.15
    )
    run = run_once_sync(workflow, app_settings, token="token-judge-limit")
    assert run.state == "incomplete"
    assert register.working() is None
    assert run.roles["judge-c"].state == "failed"
    assert "time limit" in run.roles["judge-c"].failure_reason
    assert run.roles["judge-a"].state == "done"
    assert run.roles["judge-b"].state == "done"
    for role in run.roles.values():
        assert role.state in ("done", "failed", "not run")


def test_fail_6_a_crash_ends_the_run_as_failed_and_logs_without_key(
    app_settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """FAIL-6 / LOG-3: an unexpected error ends the run failed; log has no key."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "jon-snow":
            raise RuntimeError(f"unexpected boom with {KEY}")
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(app_settings, provider)
    with caplog.at_level(logging.ERROR, logger="tribunal"):
        run = run_once_sync(workflow, app_settings, token="token-crash")
    assert run.state == "failed"
    assert register.working() is None
    assert all(
        role.state in ("done", "failed", "not run") for role in run.roles.values()
    )
    assert run.roles["jon-snow"].state == "failed"
    assert run.roles["jon-snow"].failure_reason == (
        "The run stopped because of an unexpected error."
    )
    for judge_id in JUDGE_IDS:
        assert provider.role_calls.get(judge_id, 0) == 0
    error_records = [r for r in caplog.records if r.name == "tribunal"]
    assert error_records
    assert any("crashed" in record.getMessage() for record in error_records)
    assert KEY not in caplog.text
    assert all("\n" not in record.getMessage() for record in error_records)


def test_fail_7_reading_a_working_run_neither_stops_nor_repeats_work(
    app_settings: Settings,
) -> None:
    """FAIL-7: polling or copying the record of a working run changes nothing."""

    async def scenario() -> tuple[Run, Provider, RunRegister]:
        gate = asyncio.Event()

        async def wait_gate() -> None:
            await gate.wait()
            return None

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow" and count == 1:
                return wait_gate()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        workflow, register, _ = make_workflow(app_settings, provider)
        run = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-fail-7"
        )
        for _ in range(5):
            await asyncio.sleep(0)
        assert register.get(run.id) is run
        assert register.runs == (run,)
        assert run.state == "arguing"
        assert run.roles["jon-snow"].state == "working"
        before = len(provider.model_requests)
        assert before <= 4
        snapshot = run.to_dict()
        copy_of_run = Run.from_dict(json.loads(json.dumps(snapshot)))
        assert copy_of_run == run
        assert len(provider.model_requests) == before
        assert register.get(run.id) is run
        gate.set()
        await workflow.wait(run.id)
        return run, provider, register

    run, provider, register = asyncio.run(scenario())
    assert run.state == "complete"
    assert len(provider.model_requests) == 7
    assert provider.key_requests == 1
    assert provider.role_calls == {role_id: 1 for role_id in ALL_IDS}
    assert register.working() is None


def test_log_1_attempt_is_in_record_before_send_and_one_line_in_log(
    app_settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """LOG-1: attempt entered before it is sent, completed after, one log line."""
    holder: dict[str, Any] = {"during": None}

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "jon-snow" and count == 1:
            run = holder["register"].runs[0]
            entries = [item for item in run.attempts if item.role == "jon-snow"]
            holder["during"] = [
                (
                    item.outcome,
                    item.end,
                    item.model_reported,
                    item.attempt,
                    item.call,
                    item.model_asked,
                )
                for item in entries
            ]
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, register, _ = make_workflow(app_settings, provider)
    holder["register"] = register
    with caplog.at_level(logging.INFO, logger="tribunal"):
        run = run_once_sync(workflow, app_settings, token="token-log-1")
    assert holder["during"] == [
        (
            "sent",
            None,
            None,
            1,
            1,
            app_settings.versions.resolve(1).role_models["jon-snow"],
        )
    ]
    assert len(run.attempts) == 7
    for item in run.attempts:
        assert item.outcome == "ok"
        assert item.model_reported == item.model_asked
        assert item.company_reported == "Provider One"
        assert item.request_id == f"req-{item.role}"
        assert item.tokens_in == 11
        assert item.tokens_out == 22
        assert item.cost == 0.001
        assert item.start is not None and item.end is not None
        assert item.end >= item.start
    log_lines = [
        record.getMessage()
        for record in caplog.records
        if record.name == "tribunal"
        and record.getMessage().startswith("attempt ")
    ]
    assert len(log_lines) == 7
    assert all("\n" not in line and "\r" not in line for line in log_lines)
    text = "\n".join(log_lines)
    for role_id in ALL_IDS:
        assert f"role={role_id}" in text
    assert "outcome=ok" in text
    assert "tokens_in=11" in text
    assert "tokens_out=22" in text
    assert "cost=0.001" in text
    assert KEY not in caplog.text
    for text_from_model in (
        "Claim from",
        "Position from",
        "Doubt from",
        "Reason from",
        "NOT JUSTIFIED",
    ):
        assert text_from_model not in caplog.text


def test_log_3_key_and_model_text_stay_out_of_run_file_and_logs(
    app_settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """LOG-3 / LOG-1: refused error is logged on one line, key nowhere."""

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "jon-snow":
            return httpx.Response(
                401,
                json={
                    "error": {
                        "code": 401,
                        "message": f"first line\nsecond line with {KEY}",
                    }
                },
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    with caplog.at_level(logging.INFO, logger="tribunal"):
        run = run_once_sync(workflow, app_settings, token="token-log-3")
    assert run.state == "failed"
    exported = run.to_json()
    assert KEY not in exported
    assert KEY not in caplog.text
    assert "first line" in exported
    assert "first line" in caplog.text
    refused_lines = [
        record.getMessage()
        for record in caplog.records
        if record.name == "tribunal"
        and "outcome=refused" in record.getMessage()
    ]
    assert len(refused_lines) == 1
    assert "\n" not in refused_lines[0]
    assert "\r" not in refused_lines[0]
    assert KEY not in refused_lines[0]
    # No model answer text is in the log.
    assert "Claim from" not in caplog.text


def test_log_2_missing_and_partial_usage_are_unknown_not_zero(
    app_settings: Settings,
) -> None:
    """LOG-2: unknown tokens and cost are stored as None, and so are the sums."""

    def missing(role_id: str, count: int, request: httpx.Request) -> Any:
        return completion(json.loads(request.content)["model"], role_id, usage=None)

    provider = Provider(app_settings, behaviour=missing)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-missing-usage")
    assert run.state == "complete"
    for item in run.attempts:
        assert item.tokens_in is None
        assert item.tokens_out is None
        assert item.cost is None
        assert item.tokens_in != 0
        assert item.tokens_out != 0
        assert item.cost != 0
    assert run.tokens_in is None
    assert run.tokens_out is None
    assert run.tokens is None
    assert run.cost is None

    def partial(role_id: str, count: int, request: httpx.Request) -> Any:
        return completion(
            json.loads(request.content)["model"],
            role_id,
            usage={"prompt_tokens": 5},
        )

    provider = Provider(app_settings, behaviour=partial)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-partial-usage")
    assert run.state == "complete"
    assert all(item.tokens_in == 5 for item in run.attempts)
    assert all(item.tokens_out is None for item in run.attempts)
    assert all(item.cost is None for item in run.attempts)
    assert run.tokens_in == 35
    assert run.tokens_out is None
    assert run.cost is None
    assert run.tokens is None


def test_log_2_zero_given_by_provider_is_zero_in_run_totals(
    app_settings: Settings,
) -> None:
    """LOG-2: zeros the provider gives are kept, and totals are zero not None."""

    def zeros(role_id: str, count: int, request: httpx.Request) -> Any:
        return completion(
            json.loads(request.content)["model"],
            role_id,
            usage={"prompt_tokens": 0, "completion_tokens": 0, "cost": 0},
        )

    provider = Provider(app_settings, behaviour=zeros)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-zero-usage")
    assert run.state == "complete"
    assert run.cost == 0.0
    assert run.tokens_in == 0
    assert run.tokens_out == 0
    assert run.tokens == 0
    assert run.cost is not None
    assert run.tokens is not None
    assert all(item.cost == 0.0 for item in run.attempts)


def test_log_4_snapshot_holds_the_start_state_and_whole_run_roundtrips(
    app_settings: Settings,
) -> None:
    """LOG-4: snapshot keeps version, sheet, events, profiles, prompts, settings."""
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(
        app_settings, provider, commit="commit-for-tests"
    )
    run = run_once_sync(workflow, app_settings, token="token-log-4")
    assert run.state == "complete"
    snapshot = run.snapshot
    assert set(snapshot) == {
        "version",
        "sheet",
        "approved_events",
        "profiles",
        "prompts",
        "call_settings",
        "role_models",
        "commit",
    }
    assert snapshot["version"] == 1
    loaded_case = app_settings.cases[0]
    assert snapshot["sheet"] == loaded_case.sheet.model_dump(mode="json")
    assert snapshot["approved_events"] == [
        {
            "id": event.id,
            "episode": event.episode,
            "source": event.source,
            "text": event.text,
            "jon_knew": event.jon_knew,
            "approved": True,
        }
        for event in loaded_case.events
        if event.approved
    ]
    expected_profiles = {
        advocate.id: advocate.profile for advocate in app_settings.roles.advocates
    }
    expected_profiles.update(
        {judge.id: judge.profile for judge in app_settings.roles.judges}
    )
    assert snapshot["profiles"] == expected_profiles
    assert snapshot["prompts"] == {
        "rules": app_settings.prompts.rules,
        "advocate": app_settings.prompts.advocate,
        "judge": app_settings.prompts.judge,
    }
    resolved = app_settings.versions.resolve(1)
    assert snapshot["call_settings"] == asdict(resolved.call_settings)
    assert snapshot["call_settings"]["reasoning_effort"] == "low"
    assert snapshot["role_models"] == resolved.role_models
    assert snapshot["commit"] == "commit-for-tests"

    data = run.to_dict()
    data["snapshot"]["profiles"]["jon-snow"] = "changed"
    assert run.snapshot["profiles"]["jon-snow"] != "changed"
    exported = json.loads(run.to_json())
    assert exported == run.to_dict()
    assert Run.from_dict(exported) == run
    assert Run.from_json(run.to_json()) == run
    assert KEY not in run.to_json()


def test_lim_1_below_minimum_credit_does_not_start_a_run(
    app_settings: Settings,
) -> None:
    """LIM-1: less than 0.25 dollars left refuses, and never shows the amount."""
    assert MIN_CREDIT_DOLLARS == 0.25
    expected = (
        "The credit for new hearings is used up, so no run was started. "
        "You can still read the saved example."
    )

    async def scenario(remaining: float) -> tuple[Any, Provider, RunRegister]:
        provider = Provider(app_settings, credit=remaining)
        workflow, register, _ = make_workflow(app_settings, provider)
        with pytest.raises(NotEnoughCreditRefused) as exc:
            await workflow.start(
                app_settings.cases[0].sheet, 1, f"token-{remaining}"
            )
        return exc.value, provider, register

    for remaining in (0, 0.0, 0.24, -1):
        error, provider, register = asyncio.run(scenario(remaining))
        message = str(error)
        assert message == error.message
        assert message == expected
        assert "0.24" not in message
        assert "-1" not in message
        assert provider.key_requests == 1
        assert provider.model_requests == []
        assert len(register) == 0
        assert register.working() is None


def test_lim_1_exactly_minimum_credit_is_enough_to_start(
    app_settings: Settings,
) -> None:
    """LIM-1: at the 0.25 dollar minimum the run starts."""
    provider = Provider(app_settings, credit=MIN_CREDIT_DOLLARS)
    workflow, register, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-minimum")
    assert run.state == "complete"
    assert provider.key_requests == 1
    assert len(provider.model_requests) == 7
    assert len(register) == 1


def test_lim_1_minimum_credit_can_be_passed_for_tests(
    app_settings: Settings,
) -> None:
    """LIM-1: the minimum credit can be passed to Workflow."""
    provider = Provider(app_settings, credit=0.2)
    workflow, _, _ = make_workflow(
        app_settings, provider, min_credit_dollars=0.1
    )
    run = run_once_sync(workflow, app_settings, token="token-custom-min")
    assert run.state == "complete"


@pytest.mark.parametrize("kind", ["missing", "transport"])
def test_lim_1_unknown_credit_refuses_and_sends_no_model_call(
    app_settings: Settings, kind: str
) -> None:
    """LIM-1: if OpenRouter does not answer the credit check, no run starts."""
    expected = (
        "The app could not check how much credit is left, so no run was "
        "started. Please try again in a few minutes, or read the saved example."
    )

    async def scenario() -> tuple[Any, Provider, RunRegister]:
        if kind == "missing":
            credit: Any = None
        else:

            def credit(_count: int) -> Exception:
                return httpx.ConnectError("offline")
        provider = Provider(app_settings, credit=credit)
        workflow, register, _ = make_workflow(app_settings, provider)
        with pytest.raises(CreditNotKnownRefused) as exc:
            await workflow.start(app_settings.cases[0].sheet, 1, "token-unknown")
        return exc.value, provider, register

    error, provider, register = asyncio.run(scenario())
    assert str(error).strip()
    assert error.message == str(error)
    assert error.message == expected
    assert provider.key_requests == 1
    assert provider.model_requests == []
    assert len(register) == 0


def test_lim_7_at_most_30_runs_start_in_24_hours(
    app_settings: Settings,
) -> None:
    """LIM-7: at most 30 runs start in 24 hours; the 31st is refused."""
    assert MAX_RUNS_PER_DAY == 30
    provider = Provider(app_settings)
    workflow, register, _ = make_workflow(app_settings, provider)

    async def scenario() -> tuple[Run, Any]:
        for index in range(MAX_RUNS_PER_DAY):
            run = await workflow.start(
                app_settings.cases[0].sheet, 1, f"token-day-{index}"
            )
            await workflow.wait(run.id)
            assert run.state == "complete"
        with pytest.raises(TooManyRunsRefused) as exc:
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-day-over"
            )
        return run, exc.value

    _, error = asyncio.run(scenario())
    assert str(error) == error.message
    assert error.message == (
        "The 30 hearings of the last 24 hours are used up. Please come back "
        "later, or read the saved example."
    )
    assert provider.key_requests == MAX_RUNS_PER_DAY
    assert len(provider.model_requests) == 7 * MAX_RUNS_PER_DAY
    assert len(register) == 20
    assert register.find_by_token("token-day-over") is None


def test_lim_7_limit_can_be_passed_and_message_uses_it(
    app_settings: Settings,
) -> None:
    """LIM-7: the daily limit can be passed to Workflow; the message uses it."""
    provider = Provider(app_settings)
    workflow, register, _ = make_workflow(
        app_settings, provider, max_runs_per_day=2
    )

    async def scenario() -> Any:
        for index in range(2):
            run = await workflow.start(
                app_settings.cases[0].sheet, 1, f"token-limit-{index}"
            )
            await workflow.wait(run.id)
        with pytest.raises(TooManyRunsRefused) as exc:
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-limit-over"
            )
        return exc.value

    error = asyncio.run(scenario())
    assert error.message == (
        "The 2 hearings of the last 24 hours are used up. Please come back "
        "later, or read the saved example."
    )
    assert provider.key_requests == 2
    assert len(register) == 2


def test_lim_7_runs_age_out_after_24_hours_using_the_workflow_clock(
    app_settings: Settings,
) -> None:
    """LIM-7: the count is a rolling 24 hours based on the workflow clock."""
    now = [0.0]
    provider = Provider(app_settings)
    workflow, _, _ = make_workflow(
        app_settings,
        provider,
        max_runs_per_day=1,
        clock=lambda: now[0],
    )

    async def scenario() -> None:
        first = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-clock-1"
        )
        await workflow.wait(first.id)
        now[0] = 86399.0
        with pytest.raises(TooManyRunsRefused):
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-clock-2"
            )
        now[0] = 86400.0
        second = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-clock-3"
        )
        await workflow.wait(second.id)
        assert second.state == "complete"
        now[0] = 86401.0
        with pytest.raises(TooManyRunsRefused):
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-clock-4"
            )

    asyncio.run(scenario())
    assert provider.key_requests == 2
    assert len(provider.model_requests) == 14


def test_lim_7_only_started_runs_count_and_repeated_token_does_not_count(
    app_settings: Settings,
) -> None:
    """LIM-7: refused starts and repeated tokens do not use up the daily limit."""
    provider = Provider(app_settings, credit=0.0)
    workflow, register, _ = make_workflow(
        app_settings, provider, max_runs_per_day=1
    )

    async def scenario() -> tuple[Run, Any]:
        with pytest.raises(NotEnoughCreditRefused):
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-not-started"
            )
        provider.credit = 5.0
        first = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-repeated"
        )
        await workflow.wait(first.id)
        assert first.state == "complete"
        assert provider.key_requests == 2
        again = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-repeated"
        )
        assert again is first
        assert provider.key_requests == 2
        with pytest.raises(TooManyRunsRefused) as exc:
            await workflow.start(
                app_settings.cases[0].sheet, 1, "token-another"
            )
        return first, exc.value

    first, error = asyncio.run(scenario())
    assert first.state == "complete"
    assert "The 1 hearings" in error.message
    assert provider.key_requests == 2
    assert len(provider.model_requests) == 7
    assert len(register) == 1


def test_every_start_refusal_has_its_own_type_and_reader_sentence(
    app_settings: Settings,
) -> None:
    """Gate 1: sheet, case, version, busy and calls each refuse with their own type."""
    base = app_settings.cases[0].sheet.model_dump(mode="json")

    bad_sheet = copy.deepcopy(base)
    bad_sheet.pop("question")
    unknown_case = copy.deepcopy(base)
    unknown_case["case_id"] = "TRB-JS-999"

    refusal_types = [
        SheetRefused,
        UnknownCaseRefused,
        UnknownVersionRefused,
        RunWorkingRefused,
        NotEnoughCreditRefused,
        CreditNotKnownRefused,
        TooManyRunsRefused,
    ]
    assert len(set(refusal_types)) == 7

    # Bad sheet, unknown case and unknown version send nothing at all.
    cases: list[tuple[Any, Any, float, type[Exception]]] = [
        (json.dumps(bad_sheet), 1, 5.0, SheetRefused),
        ("not json", 1, 5.0, SheetRefused),
        (json.dumps(unknown_case), 1, 5.0, UnknownCaseRefused),
        (json.dumps(base), 3, 5.0, UnknownVersionRefused),
        (json.dumps(base), 0, 5.0, UnknownVersionRefused),
        (json.dumps(base), "1", 5.0, UnknownVersionRefused),
    ]
    for index, (sheet, version, credit, expected) in enumerate(cases):
        provider = Provider(app_settings, credit=credit)
        workflow, register, _ = make_workflow(app_settings, provider)
        with pytest.raises(expected) as exc:
            asyncio.run(workflow.start(sheet, version, f"bad-{index}"))
        assert isinstance(exc.value, StartRefused)
        assert str(exc.value).strip()
        assert str(exc.value) == exc.value.message
        assert provider.requests == []
        assert len(register) == 0

    # Another run working refuses before asking OpenRouter anything.
    register = RunRegister()
    working = Run.create(
        version=1,
        snapshot={},
        role_ids=app_settings.roles.role_ids,
        now=0.0,
        run_id="working-run",
    )
    register.add(working, "old-token")
    provider = Provider(app_settings, credit=5.0)
    workflow, _, _ = make_workflow(app_settings, provider, register=register)
    with pytest.raises(RunWorkingRefused) as exc:
        asyncio.run(workflow.start(json.dumps(base), 1, "new-token"))
    assert str(exc.value) == exc.value.message
    assert "wait" in str(exc.value).lower()
    assert provider.requests == []
    assert len(register) == 1


def test_lim_3_at_most_four_calls_at_once_and_advocates_run_together(
    app_settings: Settings,
) -> None:
    """LIM-3 / architecture 2: 4 advocates at the same time, never more than 4."""

    async def scenario() -> tuple[Run, Provider, int]:
        gate = asyncio.Event()
        all_four = asyncio.Event()
        state = {"active": 0, "max": 0}

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id in ADVOCATE_IDS:
                async def slow() -> None:
                    state["active"] += 1
                    state["max"] = max(state["max"], state["active"])
                    if state["active"] == 4:
                        all_four.set()
                    await gate.wait()
                    state["active"] -= 1
                    return None

                return slow()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        workflow, _, _ = make_workflow(app_settings, provider)
        run = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-four-at-once"
        )
        await asyncio.wait_for(all_four.wait(), timeout=2.0)
        assert state["active"] == 4
        assert state["max"] == 4
        gate.set()
        await workflow.wait(run.id)
        return run, provider, state["max"]

    run, provider, peak = asyncio.run(scenario())
    assert run.state == "complete"
    assert peak == 4
    assert provider.role_calls == {role_id: 1 for role_id in ALL_IDS}


def test_lim_3_second_visitor_is_told_to_wait_then_can_start_later(
    app_settings: Settings,
) -> None:
    """LIM-3: one working run at a time; a second start is refused with 'wait'."""

    async def scenario() -> tuple[Run, Run, Provider, RunRegister]:
        gate = asyncio.Event()
        entered = asyncio.Event()

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow":
                async def wait() -> None:
                    entered.set()
                    await gate.wait()
                    return None

                return wait()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        workflow, register, _ = make_workflow(app_settings, provider)
        first = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-first"
        )
        await asyncio.wait_for(entered.wait(), timeout=2.0)
        before = len(provider.model_requests)
        with pytest.raises(RunWorkingRefused) as exc:
            await workflow.start(app_settings.cases[0].sheet, 1, "token-second")
        assert "wait" in str(exc.value).lower()
        assert len(provider.model_requests) == before
        assert provider.key_requests == 1
        assert len(register) == 1
        gate.set()
        await workflow.wait(first.id)
        assert first.state == "complete"
        second = await workflow.start(
            app_settings.cases[0].sheet, 1, "token-third"
        )
        await workflow.wait(second.id)
        return first, second, provider, register

    first, second, provider, register = asyncio.run(scenario())
    assert first.id != second.id
    assert first.state == "complete"
    assert second.state == "complete"
    assert provider.key_requests == 2
    assert provider.role_calls == {role_id: 2 for role_id in ALL_IDS}
    assert len(register) == 2
    assert register.working() is None


def test_lim_4_pressing_start_twice_with_same_token_gives_one_run(
    app_settings: Settings,
) -> None:
    """LIM-4: two starts at the same moment with one token give one run."""

    async def scenario() -> tuple[Run, Run, Provider, RunRegister]:
        gate = asyncio.Event()
        entered = asyncio.Event()

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow":
                async def wait() -> None:
                    entered.set()
                    await gate.wait()
                    return None

                return wait()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        workflow, register, _ = make_workflow(app_settings, provider)
        sheet = app_settings.cases[0].sheet
        first, second = await asyncio.gather(
            workflow.start(sheet, 1, "same-token"),
            workflow.start(sheet, 1, "same-token"),
        )
        assert first is second
        assert len(register) == 1
        assert provider.key_requests == 1
        await asyncio.wait_for(entered.wait(), timeout=2.0)
        gate.set()
        await workflow.wait(first.id)
        return first, second, provider, register

    first, second, provider, register = asyncio.run(scenario())
    assert first is second
    assert first.state == "complete"
    assert len(provider.model_requests) == 7
    assert provider.role_calls == {role_id: 1 for role_id in ALL_IDS}
    assert len(register) == 1


def test_lim_4_two_different_tokens_at_the_same_moment_give_one_run(
    app_settings: Settings,
) -> None:
    """LIM-3 / LIM-4: two starts at the same moment with different tokens: one run."""

    async def scenario() -> tuple[list[Any], Provider, RunRegister, Run]:
        gate = asyncio.Event()
        entered = asyncio.Event()

        def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
            if role_id == "jon-snow":
                async def wait() -> None:
                    entered.set()
                    await gate.wait()
                    return None

                return wait()
            return None

        provider = Provider(app_settings, behaviour=behaviour)
        workflow, register, _ = make_workflow(app_settings, provider)
        sheet = app_settings.cases[0].sheet
        results = await asyncio.gather(
            workflow.start(sheet, 1, "token-a"),
            workflow.start(sheet, 1, "token-b"),
            return_exceptions=True,
        )
        runs = [item for item in results if isinstance(item, Run)]
        errors = [item for item in results if isinstance(item, Exception)]
        assert len(runs) == 1
        assert len(errors) == 1
        assert isinstance(errors[0], RunWorkingRefused)
        await asyncio.wait_for(entered.wait(), timeout=2.0)
        gate.set()
        await workflow.wait(runs[0].id)
        return results, provider, register, runs[0]

    results, provider, register, run = asyncio.run(scenario())
    assert run.state == "complete"
    assert provider.key_requests == 1
    assert len(provider.model_requests) == 7
    assert provider.role_calls == {role_id: 1 for role_id in ALL_IDS}
    assert len(register) == 1
    assert sum(isinstance(item, Run) for item in results) == 1
    assert sum(isinstance(item, RunWorkingRefused) for item in results) == 1


def test_malformed_answer_keeps_first_2000_chars_and_retry_keeps_the_input(
    app_settings: Settings,
) -> None:
    """FAIL-1 / architecture 6: malformed answer kept to 2,000 chars; same input."""
    long_bad = "not json " + "x" * 3000

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-b":
            return completion(
                json.loads(request.content)["model"], role_id, content=long_bad
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-malformed-2000")
    assert run.state == "incomplete"
    assert provider.role_calls["judge-b"] == 2
    requests = provider.requests_for("judge-b")
    assert len(requests) == 2
    assert requests[0].content == requests[1].content
    entries = [item for item in run.attempts if item.role == "judge-b"]
    assert [item.outcome for item in entries] == ["malformed", "malformed"]
    for entry in entries:
        assert entry.raw_excerpt == long_bad[:2000]
        assert len(entry.raw_excerpt) == 2000
        assert entry.http_status == 200
        assert entry.provider_error is None
    exported = run.to_json()
    for item in entries:
        assert json.dumps(item.raw_excerpt, ensure_ascii=False)[1:-1] in exported


def test_malformed_excerpt_and_run_file_never_hold_the_key(
    app_settings: Settings,
) -> None:
    """LOG-3: even a malformed answer that repeats the key is redacted in the file."""
    bad_with_key = f"not json {KEY} " + "y" * 100

    def behaviour(role_id: str, count: int, request: httpx.Request) -> Any:
        if role_id == "judge-c":
            return completion(
                json.loads(request.content)["model"],
                role_id,
                content=bad_with_key,
            )
        return None

    provider = Provider(app_settings, behaviour=behaviour)
    workflow, _, _ = make_workflow(app_settings, provider)
    run = run_once_sync(workflow, app_settings, token="token-key-excerpt")
    entries = [item for item in run.attempts if item.role == "judge-c"]
    assert len(entries) == 2
    for entry in entries:
        assert entry.outcome == "malformed"
        assert entry.raw_excerpt == bad_with_key.replace(KEY, "[redacted]")[:2000]
        assert KEY not in (entry.raw_excerpt or "")
    assert KEY not in run.to_json()


def _load_run_once_tool() -> Any:
    path = Path(__file__).resolve().parents[1] / "tools" / "run_once.py"
    spec = importlib.util.spec_from_file_location("tribunal_run_once_tool", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def test_run_once_tool_prints_changes_writes_file_and_final_table(
    app_settings: Settings, tmp_path: Path
) -> None:
    """tools/run_once.py: same workflow, progress lines, JSON file and table."""
    tool = _load_run_once_tool()
    provider = Provider(app_settings)
    client = ModelClient(KEY, transport=httpx.MockTransport(provider))
    out_file = tmp_path / "run.json"
    args = tool.build_parser().parse_args(
        ["--version", "1", "--out", str(out_file)]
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
    printed = stdout.getvalue()
    assert KEY not in printed
    assert KEY not in stderr.getvalue()
    roles = app_settings.roles
    for role_id in roles.role_ids:
        assert f"{role_id}: working" in printed
        assert f"{role_id}: done" in printed
    assert "complete" in printed
    header = next(
        line
        for line in printed.splitlines()
        if line.startswith("role ") and "outcome of each attempt" in line
    )
    for column in ("role", "model", "outcome of each attempt", "seconds", "tokens"):
        assert column in header
    row = next(
        line for line in printed.splitlines() if line.startswith("jon-snow ")
    )
    model = app_settings.versions.resolve(1).role_models["jon-snow"]
    assert model in row
    assert "ok" in row
    assert "33" in row

    assert out_file.exists()
    text = out_file.read_text(encoding="utf-8")
    assert KEY not in text
    loaded = Run.from_json(text)
    assert loaded.state == "complete"
    assert loaded.id in printed
    assert len(loaded.attempts) == 7
    for role_id in roles.role_ids:
        assert loaded.roles[role_id].state == "done"
        assert loaded.roles[role_id].answer == answer_for(role_id)


def test_run_once_tool_sheet_option_uses_the_given_file(
    app_settings: Settings, tmp_path: Path
) -> None:
    """tools/run_once.py --sheet: the edited sheet is validated and sent."""
    tool = _load_run_once_tool()
    edited = copy.deepcopy(app_settings.cases[0].sheet.model_dump(mode="json"))
    edited["question"] = "A different question from an edited sheet?"
    sheet_path = tmp_path / "other.json"
    sheet_path.write_text(json.dumps(edited), encoding="utf-8")
    out_file = tmp_path / "edited-run.json"
    provider = Provider(app_settings)
    client = ModelClient(KEY, transport=httpx.MockTransport(provider))
    args = tool.build_parser().parse_args(
        [
            "--version",
            "1",
            "--sheet",
            str(sheet_path),
            "--out",
            str(out_file),
        ]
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
    loaded = Run.from_json(out_file.read_text(encoding="utf-8"))
    assert loaded.state == "complete"
    assert loaded.snapshot["sheet"]["question"] == edited["question"]
    assert KEY not in stdout.getvalue()
    assert KEY not in out_file.read_text(encoding="utf-8")
    for request in provider.model_requests:
        user = json.loads(request.content)["messages"][1]["content"]
        assert edited["question"] in user
        assert app_settings.cases[0].sheet.question not in user


def test_run_once_tool_refusal_prints_reason_and_returns_nonzero(
    app_settings: Settings, tmp_path: Path
) -> None:
    """tools/run_once.py: a refused start prints its sentence and writes no file."""
    tool = _load_run_once_tool()
    provider = Provider(app_settings, credit=0.1)
    client = ModelClient(KEY, transport=httpx.MockTransport(provider))
    out_file = tmp_path / "refused.json"
    args = tool.build_parser().parse_args(
        ["--version", "1", "--out", str(out_file)]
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
    assert (
        "The credit for new hearings is used up, so no run was started. "
        "You can still read the saved example."
    ) in stderr.getvalue()
    assert "0.1" not in stderr.getvalue()
    assert KEY not in stderr.getvalue()
    assert KEY not in stdout.getvalue()
    assert provider.model_requests == []
