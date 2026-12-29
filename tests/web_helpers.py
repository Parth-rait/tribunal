from __future__ import annotations

import copy
import inspect
import json
import re
from dataclasses import replace
from html.parser import HTMLParser
from typing import Any

import httpx

from tribunal.evidence import Event
from tribunal.model_client import ModelClient
from tribunal.settings import LoadedCase, Settings
from tribunal.web.app import create_app

KEY = "test-key-web-123"
ADVOCATE_IDS = ("jon-snow", "tyrion-lannister", "daenerys-targaryen", "grey-worm")
JUDGE_IDS = ("judge-a", "judge-b", "judge-c")
ALL_IDS = ADVOCATE_IDS + JUDGE_IDS
SIDE_LABELS = {"defence": "Defence", "prosecution": "Prosecution"}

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


def role_for_body(body: dict[str, Any], roles: Any) -> str:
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
    provider: str | None = "Provider One",
    content: str | None = None,
) -> httpx.Response:
    if content is None:
        content = json.dumps(answer_for(role_id) if answer is None else answer)
    body: dict[str, Any] = {
        "id": f"req-{role_id}",
        "model": model,
        "choices": [
            {
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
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


def make_client(settings: Settings, provider: Provider) -> ModelClient:
    return ModelClient(KEY, transport=httpx.MockTransport(provider))


def make_app(settings: Settings, provider: Provider) -> Any:
    return create_app(settings, make_client(settings, provider))


def sheet_text(settings: Settings, **changes: Any) -> str:
    data = copy.deepcopy(settings.cases[0].sheet.model_dump(mode="json"))
    data.update(changes)
    return json.dumps(data, ensure_ascii=False)


def sheet_dict(settings: Settings, **changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(settings.cases[0].sheet.model_dump(mode="json"))
    data.update(changes)
    return data


def with_event(settings: Settings, event: Event) -> Settings:
    loaded = settings.cases[0]
    custom = LoadedCase(
        case_id=loaded.case_id,
        sheet=loaded.sheet,
        events=tuple(
            item for item in loaded.events if item.approved
        )
        + (event,),
    )
    return replace(settings, cases=(custom,))


async def post_start(
    client: httpx.AsyncClient,
    settings: Settings,
    *,
    version: Any = 1,
    token: str = "token-1",
    sheet: str | None = None,
) -> httpx.Response:
    data = {
        "sheet": sheet_text(settings) if sheet is None else sheet,
        "version": str(version),
        "start_token": token,
    }
    return await client.post("/runs", data=data)


def run_id_from(response: httpx.Response) -> str:
    location = response.headers.get("location")
    assert location is not None
    prefix = "/runs/"
    assert location.startswith(prefix)
    return location[len(prefix) :].split("?")[0]


async def start_and_wait(
    app: Any,
    client: httpx.AsyncClient,
    settings: Settings,
    *,
    version: Any = 1,
    token: str = "token-1",
    sheet: str | None = None,
) -> tuple[str, Any]:
    response = await post_start(
        client, settings, version=version, token=token, sheet=sheet
    )
    assert response.status_code == 303
    run_id = run_id_from(response)
    await app.state.workflow.wait(run_id)
    run = app.state.workflow.register.get(run_id)
    assert run is not None
    return run_id, run


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip and data.strip():
            self.parts.append(data)


def visible_text(html: str) -> str:
    parser = _TextParser()
    parser.feed(html)
    return " ".join(" ".join(parser.parts).split())


def card_for(html: str, role_id: str) -> str:
    match = re.search(
        r'<article[^>]*data-role-id="' + re.escape(role_id) + r'"[^>]*>.*?</article>',
        html,
        re.DOTALL,
    )
    assert match is not None, f"no card for role {role_id}"
    return match.group(0)
