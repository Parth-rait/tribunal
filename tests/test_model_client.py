from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from typing import Any

import httpx
import pytest

from tribunal.model_client import (
    OUTCOMES,
    ModelClient,
    _status_outcome,
)
from tribunal.versions import CallSettings

KEY = "test-key-123"
ASKED = "fake/model-a"
OTHER = "fake/model-b"
MESSAGES = [{"role": "user", "content": "hello"}]
MISSING = object()


def call_settings(**overrides: Any) -> CallSettings:
    values: dict[str, Any] = {
        "temperature": 0.7,
        "max_output_tokens": 6000,
        "timeout_seconds": 1.0,
        "attempts": 2,
        "response_format": "json_object",
        "require_parameters": True,
    }
    values.update(overrides)
    return CallSettings(**values)


def completion(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "req-1",
        "model": ASKED,
        "provider": "Provider One",
        "choices": [
            {
                "message": {"role": "assistant", "content": '{"ok": true}'},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 11,
            "completion_tokens": 22,
            "cost": 0.0015,
        },
    }
    for name, value in overrides.items():
        if value is MISSING:
            body.pop(name, None)
        else:
            body[name] = value
    return body


def make_client(handler: Any, **kwargs: Any) -> ModelClient:
    return ModelClient(KEY, transport=httpx.MockTransport(handler), **kwargs)


def call_once(
    response: httpx.Response | None = None,
    *,
    body: Any = None,
    status: int = 200,
    settings: CallSettings | None = None,
    handler: Any = None,
) -> tuple[str | None, Any, int]:
    calls = {"count": 0}

    async def default_handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if response is not None:
            return response
        return httpx.Response(status, json=body)

    client = make_client(handler or default_handler)
    result = asyncio.run(
        client.call(ASKED, MESSAGES, settings or call_settings())
    )
    return result[0], result[1], calls["count"]


def test_model_client_call_sends_one_model_shared_settings_and_returns_ok() -> None:
    """Model client: one POST with one model and the shared call settings."""
    seen: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=completion())

    client = make_client(handler)
    settings = call_settings()
    text, record = asyncio.run(client.call(ASKED, MESSAGES, settings))

    assert text == '{"ok": true}'
    assert record.outcome == "ok"
    assert record.model_asked == ASKED
    assert record.model_reported == ASKED
    assert record.company_reported == "Provider One"
    assert record.request_id == "req-1"
    assert record.tokens_in == 11
    assert record.tokens_out == 22
    assert record.cost == 0.0015
    assert record.start <= record.end
    assert record.retryable is False
    assert len(seen) == 1

    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == "/api/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert request.headers["content-type"].startswith("application/json")
    payload = json.loads(request.content)
    assert set(payload) == {
        "model",
        "messages",
        "temperature",
        "max_tokens",
        "response_format",
        "provider",
        "usage",
    }
    assert payload["model"] == ASKED
    assert payload["messages"] == MESSAGES
    assert payload["temperature"] == settings.temperature
    assert payload["max_tokens"] == settings.max_output_tokens
    assert payload["response_format"] == {"type": settings.response_format}
    assert payload["provider"] == {
        "require_parameters": settings.require_parameters
    }
    assert payload["usage"] == {"include": True}


def test_log_2_missing_provider_values_are_none_never_zero() -> None:
    """LOG-2: values the provider did not give are None, never 0."""
    body = completion()
    for field in ("usage", "provider", "id"):
        body.pop(field)
    text, record, _ = call_once(body=body)
    assert text == '{"ok": true}'
    assert record.outcome == "ok"
    assert record.company_reported is None
    assert record.request_id is None
    assert record.tokens_in is None
    assert record.tokens_out is None
    assert record.cost is None

    partial = completion(usage={"prompt_tokens": 5})
    _, record, _ = call_once(body=partial)
    assert record.tokens_in == 5
    assert record.tokens_out is None
    assert record.cost is None

    bad = completion(
        usage={
            "prompt_tokens": True,
            "completion_tokens": -1,
            "cost": -0.1,
        }
    )
    _, record, _ = call_once(body=bad)
    assert record.tokens_in is None
    assert record.tokens_out is None
    assert record.cost is None


def test_log_2_zero_given_by_provider_is_kept_as_zero() -> None:
    """LOG-2: a zero the provider actually gives is stored as zero, not unknown."""
    body = completion(
        usage={"prompt_tokens": 0, "completion_tokens": 0, "cost": 0}
    )
    _, record, _ = call_once(body=body)
    assert record.tokens_in == 0
    assert record.tokens_out == 0
    assert record.cost == 0.0
    assert record.tokens_in is not None
    assert record.tokens_out is not None
    assert record.cost is not None


def test_ver_6_reported_different_or_missing_model_is_wrong_model() -> None:
    """VER-6: a different or missing reported model rejects the answer."""
    for body in (
        completion(model=OTHER),
        completion(model=MISSING),
    ):
        text, record, _ = call_once(body=body)
        assert text is None
        assert record.outcome == "wrong model"
        assert record.retryable is True
        assert record.model_reported != ASKED


@pytest.mark.parametrize(
    ("asked", "reported"),
    [
        ("fake/model-a", "fake/model-a"),
        ("fake/model-a:free", "fake/model-a"),
        ("fake/model-a", "fake/model-a:free"),
        ("fake/model-a", "fake/model-a-2026-12-26"),
        ("fake/model-a:free", "FAKE/MODEL-A-2026-12-26:free"),
    ],
)
def test_ver_6_date_or_free_suffix_does_not_make_a_different_model(
    asked: str, reported: str
) -> None:
    """VER-6: a date or :free at the end of a reported name is the same model."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=completion(model=reported))

    client = make_client(handler)
    text, record = asyncio.run(client.call(asked, MESSAGES, call_settings()))
    assert text == '{"ok": true}'
    assert record.outcome == "ok"
    assert record.model_asked == asked
    assert record.model_reported == reported


def test_ver_7_company_reported_is_recorded_for_every_attempt() -> None:
    """VER-7: OpenRouter may use another company; it is recorded and allowed."""
    body = completion(provider="Company Two")
    text, record, _ = call_once(body=body)
    assert text == '{"ok": true}'
    assert record.outcome == "ok"
    assert record.company_reported == "Company Two"


def test_ver_6_call_refuses_a_model_list_router_or_blank() -> None:
    """VER-6: a call names one model, never a list, a router or blank text."""
    calls = {"count": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(200, json=completion())

    client = make_client(handler)
    for bad_model in ("openrouter/auto", "", "   "):
        with pytest.raises(ValueError):
            asyncio.run(client.call(bad_model, MESSAGES, call_settings()))
    with pytest.raises(ValueError):
        asyncio.run(
            client.call([ASKED], MESSAGES, call_settings())  # type: ignore[arg-type]
        )
    assert calls["count"] == 0


@pytest.mark.parametrize(
    ("status", "expected", "retryable"),
    [
        (400, "refused", False),
        (401, "refused", False),
        (403, "refused", False),
        (404, "refused", False),
        (422, "refused", False),
        (429, "busy", True),
        (500, "busy", True),
        (502, "busy", True),
        (503, "busy", True),
    ],
)
def test_fail_2_http_status_outcomes_and_retryability(
    status: int, expected: str, retryable: bool
) -> None:
    """FAIL-2: 429 and 5xx are busy; other errors are refused and not retried."""
    body = {"error": {"code": status, "message": f"problem {KEY}"}}
    text, record, _ = call_once(status=status, body=body)
    assert text is None
    assert record.outcome == expected
    assert record.retryable is retryable
    assert KEY not in repr(record)


@pytest.mark.parametrize(
    ("code", "expected", "retryable"),
    [
        (429, "busy", True),
        (500, "busy", True),
        (503, "busy", True),
        ("429", "busy", True),
        (400, "refused", False),
        (401, "refused", False),
        (404, "refused", False),
        (None, "refused", False),
    ],
)
def test_busy_error_inside_a_200_answer_is_treated_by_its_code(
    code: Any, expected: str, retryable: bool
) -> None:
    """FAIL-2: an OpenRouter error inside a 200 answer is classified by its code."""
    error: dict[str, Any] = {"message": f"provider said {KEY}"}
    if code is not None:
        error["code"] = code
    text, record, _ = call_once(body={"error": error})
    assert text is None
    assert record.outcome == expected
    assert record.retryable is retryable
    assert KEY not in repr(record)


def test_network_error_is_network_and_retryable() -> None:
    """FAIL-2: a transport fault is network and a new attempt can help."""
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    text, record, _ = call_once(handler=handler)
    assert text is None
    assert record.outcome == "network"
    assert record.retryable is True


def test_timeout_from_provider_read_is_timeout_and_retryable() -> None:
    """Time limit: an httpx timeout is recorded as timeout, and is retryable."""
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timed out", request=request)

    text, record, _ = call_once(handler=handler)
    assert text is None
    assert record.outcome == "timeout"
    assert record.retryable is True


def test_time_limit_covers_a_slow_call() -> None:
    """Time limit: a call that hangs times out at the short limit."""
    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json=completion())

    _, record, _ = call_once(
        handler=handler, settings=call_settings(timeout_seconds=0.05)
    )
    assert record.outcome == "timeout"
    assert record.retryable is True
    assert record.end - record.start < 0.5


class DripStream(httpx.AsyncByteStream):
    def __init__(self, chunks: list[bytes], delay: float) -> None:
        self.chunks = chunks
        self.delay = delay
        self.sent = 0

    async def __aiter__(self) -> Any:
        for chunk in self.chunks:
            await asyncio.sleep(self.delay)
            self.sent += 1
            yield chunk

    async def aclose(self) -> None:
        return None


def test_time_limit_covers_the_whole_attempt_when_answer_drips() -> None:
    """Time limit: a total limit catches chunks that keep arriving too slowly."""
    state: dict[str, Any] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        stream = DripStream(
            [b'{"id":"req",'] + [b" "] * 19 + [b"}"],
            delay=0.02,
        )
        state["stream"] = stream
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            stream=stream,
        )

    _, record, _ = call_once(
        handler=handler, settings=call_settings(timeout_seconds=0.05)
    )
    assert record.outcome == "timeout"
    assert record.retryable is True
    assert state["stream"].sent < 21
    assert record.end - record.start < 0.4


@pytest.mark.parametrize(
    "choices",
    [
        [{"message": {"content": ""}, "finish_reason": "stop"}],
        [{"message": {"content": "   "}, "finish_reason": "stop"}],
        [{"message": {"content": None}, "finish_reason": "stop"}],
        [{"message": {}, "finish_reason": "stop"}],
        [],
    ],
)
def test_empty_answer_is_empty_and_retryable(choices: list[Any]) -> None:
    """Model client: a missing or blank content is empty and a new attempt can help."""
    _, record, _ = call_once(body=completion(choices=choices))
    assert record.outcome == "empty"
    assert record.retryable is True


def test_answer_cut_off_at_token_limit_is_malformed() -> None:
    """Model client: finish_reason length is malformed, not ok."""
    partial = '{"verdict": "NOT'
    body = completion(
        choices=[
            {
                "message": {"content": partial},
                "finish_reason": "length",
            }
        ]
    )
    text, record, _ = call_once(body=body)
    assert text == partial
    assert record.outcome == "malformed"
    assert record.retryable is True


def test_invalid_json_envelope_is_malformed() -> None:
    """Model client: a 200 answer that is not a JSON object is malformed."""
    response = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        content=b"not json",
    )
    text, record, _ = call_once(response=response)
    assert text is None
    assert record.outcome == "malformed"
    assert record.retryable is True


def test_call_never_retries_by_itself() -> None:
    """Model client: one call makes one attempt, never a retry."""
    calls = {"count": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(429, json={"error": {"code": 429}})

    client = make_client(handler)
    _, record = asyncio.run(client.call(ASKED, MESSAGES, call_settings()))
    assert record.outcome == "busy"
    assert calls["count"] == 1


def test_all_seven_failure_outcomes_and_ok_are_known() -> None:
    """Model client: the outcome names are exactly the architecture's list."""
    assert set(OUTCOMES) == {
        "ok",
        "timeout",
        "network",
        "busy",
        "refused",
        "wrong model",
        "empty",
        "malformed",
    }


def test_free_calls_left_reads_remaining_from_key_endpoint() -> None:
    """LIM-1: free_calls_left reads free_model_daily_requests.remaining."""
    seen: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "data": {
                    "free_model_daily_requests": {
                        "limit": 1000,
                        "remaining": 14,
                    }
                }
            },
        )

    client = make_client(handler)
    assert asyncio.run(client.free_calls_left()) == 14
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/api/v1/key"
    assert seen[0].headers["authorization"] == f"Bearer {KEY}"


def test_free_calls_left_zero_is_zero_not_none() -> None:
    """LIM-1: a remaining value of 0 is returned as 0."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "free_model_daily_requests": {"remaining": 0}
                }
            },
        )

    client = make_client(handler)
    assert asyncio.run(client.free_calls_left()) == 0


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (200, {}),
        (200, {"data": {}}),
        (200, {"data": {"free_model_daily_requests": {}}}),
        (
            200,
            {"data": {"free_model_daily_requests": {"remaining": None}}},
        ),
        (
            200,
            {"data": {"free_model_daily_requests": {"remaining": "14"}}},
        ),
        (500, {"error": {"code": 500}}),
        (429, {"error": {"code": 429}}),
    ],
)
def test_free_calls_left_missing_or_failed_call_is_none(
    status: int, body: dict[str, Any]
) -> None:
    """LIM-1: a missing remaining value or failed call returns None."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body)

    client = make_client(handler)
    assert asyncio.run(client.free_calls_left()) is None


def test_free_calls_left_network_and_timeout_failures_are_none() -> None:
    """LIM-1: a key call that cannot answer returns None."""
    async def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    client = make_client(failing)
    assert asyncio.run(client.free_calls_left()) is None

    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json={"data": {}})

    client = make_client(slow, key_timeout_seconds=0.05)
    assert asyncio.run(client.free_calls_left()) is None


def test_log_3_key_never_appears_in_record_repr_or_provider_error() -> None:
    """LOG-3: the key is not in a record, a repr or a provider message."""
    body = {
        "error": {"code": 401, "message": f"bad key {KEY}"},
        "id": f"id-{KEY}",
        "provider": f"provider-{KEY}",
        "model": f"fake/{KEY}",
    }
    text, record, _ = call_once(body=body)
    assert text is None
    assert record.outcome == "refused"
    client = make_client(lambda request: httpx.Response(200, json=body))
    representations = [
        repr(record),
        str(record),
        repr(asdict(record)),
        repr(vars(record)),
        repr(client),
        str(client),
    ]
    for representation in representations:
        assert KEY not in representation


def test_log_3_key_never_appears_on_http_error_or_transport_error() -> None:
    """LOG-3: a key repeated in an error body or transport error stays out."""
    async def http_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            json={"error": {"code": 429, "message": f"slow down {KEY}"}},
        )

    text, record, _ = call_once(handler=http_error)
    assert text is None
    assert record.outcome == "busy"
    assert KEY not in repr(record)

    async def transport_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach with {KEY}", request=request)

    text, record, _ = call_once(handler=transport_error)
    assert text is None
    assert record.outcome == "network"
    assert KEY not in repr(record)


def test_status_outcome_helper_matches_http_classes() -> None:
    """Model client: status classes map to busy or refused."""
    assert _status_outcome(429) == "busy"
    assert _status_outcome(500) == "busy"
    assert _status_outcome(503) == "busy"
    assert _status_outcome(400) == "refused"
    assert _status_outcome(401) == "refused"
    assert _status_outcome(404) == "refused"
