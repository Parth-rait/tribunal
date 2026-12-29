from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from typing import Any

import httpx
import pytest

from tribunal.model_client import (
    MAX_PROVIDER_ERROR_CHARS,
    OUTCOMES,
    ModelClient,
    _retry_after_seconds,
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
        "reasoning_effort": "low",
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
        "reasoning",
        "provider",
        "usage",
    }
    assert payload["model"] == ASKED
    assert payload["messages"] == MESSAGES
    assert payload["temperature"] == settings.temperature
    assert payload["max_tokens"] == settings.max_output_tokens
    assert payload["response_format"] == {"type": settings.response_format}
    assert payload["reasoning"] == {"effort": settings.reasoning_effort}
    assert payload["provider"] == {
        "require_parameters": settings.require_parameters
    }
    assert payload["usage"] == {"include": True}


@pytest.mark.parametrize("effort", ("low", "medium", "high"))
def test_reasoning_effort_is_sent_as_reasoning_effort_object(
    effort: str,
) -> None:
    """Every request sends reasoning_effort as reasoning.effort."""
    seen: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=completion())

    client = make_client(handler)
    settings = call_settings(reasoning_effort=effort)
    asyncio.run(client.call(ASKED, MESSAGES, settings))
    payload = json.loads(seen[0].content)
    assert payload["reasoning"] == {"effort": effort}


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


def test_lim_1_credit_left_reads_limit_remaining_from_key_endpoint() -> None:
    """LIM-1: credit_left reads data.limit_remaining from GET /key as dollars."""
    seen: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"data": {"limit": 5, "limit_remaining": 4.6, "usage": 0.4}},
        )

    client = make_client(handler)
    remaining = asyncio.run(client.credit_left())
    assert remaining == 4.6
    assert isinstance(remaining, float)
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/api/v1/key"
    assert seen[0].headers["authorization"] == f"Bearer {KEY}"


def test_lim_1_credit_left_zero_is_zero_not_none() -> None:
    """LIM-1: a limit_remaining value of 0 is returned as 0.0."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": {"limit": 5, "limit_remaining": 0, "usage": 5}},
        )

    client = make_client(handler)
    remaining = asyncio.run(client.credit_left())
    assert remaining == 0.0
    assert isinstance(remaining, float)


def test_lim_1_credit_left_negative_is_zero() -> None:
    """LIM-1: a negative limit_remaining is returned as 0.0."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": {"limit": 5, "limit_remaining": -0.25, "usage": 5.25}},
        )

    client = make_client(handler)
    remaining = asyncio.run(client.credit_left())
    assert remaining == 0.0
    assert isinstance(remaining, float)


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (200, {}),
        (200, {"data": {}}),
        (200, {"data": {"limit": 5, "usage": 0.4}}),
        (200, {"limit_remaining": 4.6}),
        (200, {"data": {"limit_remaining": None}}),
        (200, {"data": {"limit_remaining": True}}),
        (200, {"data": {"limit_remaining": False}}),
        (200, {"data": {"limit_remaining": "4.6"}}),
        (200, []),
        (500, {"error": {"code": 500}}),
        (429, {"error": {"code": 429}}),
        (401, {"error": {"code": 401}}),
    ],
)
def test_lim_1_credit_left_missing_or_failed_call_is_none(
    status: int, body: Any
) -> None:
    """LIM-1: missing, null, bool, text or failed key calls give None."""
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body)

    client = make_client(handler)
    assert asyncio.run(client.credit_left()) is None


def test_lim_1_credit_left_non_finite_values_are_none() -> None:
    """LIM-1: a limit_remaining that is not finite gives None."""
    for raw in (
        b'{"data": {"limit_remaining": NaN}}',
        b'{"data": {"limit_remaining": Infinity}}',
        b'{"data": {"limit_remaining": -Infinity}}',
        b'{"data": {"limit_remaining": 1e999}}',
    ):
        response = httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=raw,
        )
        client = make_client(lambda request, r=response: r)
        assert asyncio.run(client.credit_left()) is None


def test_lim_1_credit_left_network_timeout_and_any_error_are_none() -> None:
    """LIM-1: a key call that cannot answer or raises any error returns None."""
    async def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    client = make_client(failing)
    assert asyncio.run(client.credit_left()) is None

    async def broken(request: httpx.Request) -> httpx.Response:
        raise RuntimeError(f"unexpected error with {KEY}")

    client = make_client(broken)
    assert asyncio.run(client.credit_left()) is None

    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json={"data": {"limit_remaining": 4.6}})

    client = make_client(slow, key_timeout_seconds=0.05)
    assert asyncio.run(client.credit_left()) is None

    invalid = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        content=b"not json",
    )
    client = make_client(lambda request: invalid)
    assert asyncio.run(client.credit_left()) is None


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


def test_record_keeps_http_status_error_code_and_provider_message() -> None:
    """LOG-1: a failed HTTP answer keeps its status, error code and error text."""
    body = {
        "error": {
            "code": 503,
            "message": "No provider is free right now.",
            "metadata": {"raw": "upstream said overloaded"},
        }
    }
    text, record, _ = call_once(status=503, body=body)
    assert text is None
    assert record.outcome == "busy"
    assert record.http_status == 503
    assert record.error_code == 503
    assert record.provider_error == (
        "No provider is free right now. | upstream said overloaded"
    )
    assert record.retry_after_seconds is None


def test_http_status_is_kept_on_successful_and_refused_answers() -> None:
    """LOG-1: the HTTP status is recorded whenever a response was received."""
    _, ok_record, _ = call_once(body=completion())
    assert ok_record.outcome == "ok"
    assert ok_record.http_status == 200
    _, refused, _ = call_once(
        status=401, body={"error": {"code": 401, "message": "bad key"}}
    )
    assert refused.outcome == "refused"
    assert refused.http_status == 401
    assert refused.error_code == 401
    assert refused.provider_error == "bad key"


def test_error_inside_a_200_answer_keeps_http_status_and_error_code() -> None:
    """LOG-1: an error inside a 200 answer keeps both status 200 and its code."""
    _, record, _ = call_once(
        body={"error": {"code": "rate_limit_exceeded", "message": "slow down"}}
    )
    assert record.outcome == "refused"
    assert record.http_status == 200
    assert record.error_code == "rate_limit_exceeded"
    assert record.provider_error == "slow down"

    _, numeric, _ = call_once(body={"error": {"code": "429", "message": "wait"}})
    assert numeric.outcome == "busy"
    assert numeric.http_status == 200
    assert numeric.error_code == 429


def test_retry_after_header_is_read_in_seconds() -> None:
    """LOG-1: Retry-After is kept in seconds when the provider gives it."""
    body = {"error": {"code": 429, "message": "slow down"}}
    _, record, _ = call_once(
        status=429,
        body=body,
        response=httpx.Response(
            429, json=body, headers={"Retry-After": "17"}
        ),
    )
    assert record.retry_after_seconds == 17.0

    _, fractional, _ = call_once(
        response=httpx.Response(
            429,
            json=body,
            headers={"Retry-After": "2.5"},
        )
    )
    assert fractional.retry_after_seconds == 2.5


def test_retry_after_http_date_and_bad_values() -> None:
    """LOG-1: Retry-After as a date gives seconds; a bad value gives None."""
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    later = now + timedelta(seconds=42)
    response = httpx.Response(
        429, headers={"Retry-After": format_datetime(later, usegmt=True)}
    )
    assert _retry_after_seconds(response, now=now) == pytest.approx(42.0)
    past = httpx.Response(
        429,
        headers={
            "Retry-After": format_datetime(
                now - timedelta(seconds=5), usegmt=True
            )
        },
    )
    assert _retry_after_seconds(past, now=now) == 0.0
    for bad in ("soon", "-5", ""):
        response = httpx.Response(429, headers={"Retry-After": bad})
        assert _retry_after_seconds(response, now=now) is None
    assert _retry_after_seconds(httpx.Response(429), now=now) is None


def test_provider_error_uses_message_and_text_raw_only() -> None:
    """LOG-1: provider error text is error.message plus error.metadata.raw if text."""
    body = {
        "error": {
            "code": 400,
            "message": "bad request",
            "metadata": {"raw": 12345},
        }
    }
    _, record, _ = call_once(status=400, body=body)
    assert record.provider_error == "bad request"

    body["error"]["metadata"]["raw"] = {"not": "text"}
    _, record, _ = call_once(status=400, body=body)
    assert record.provider_error == "bad request"

    body["error"].pop("message")
    body["error"]["metadata"]["raw"] = "only raw text"
    _, record, _ = call_once(status=400, body=body)
    assert record.provider_error == "only raw text"

    _, record, _ = call_once(status=400, body={"error": {"code": 400}})
    assert record.provider_error is None


def test_provider_error_is_redacted_and_at_most_300_characters() -> None:
    """LOG-3: provider error text never contains the key and is cut at 300 chars."""
    long_text = f"{KEY} " + "x" * 500
    body = {"error": {"code": 400, "message": long_text}}
    _, record, _ = call_once(status=400, body=body)
    assert record.provider_error is not None
    assert KEY not in record.provider_error
    assert len(record.provider_error) <= MAX_PROVIDER_ERROR_CHARS
    assert MAX_PROVIDER_ERROR_CHARS == 300

    body = {
        "error": {
            "code": 400,
            "message": "m" * 250,
            "metadata": {"raw": "r" * 250},
        }
    }
    _, record, _ = call_once(status=400, body=body)
    assert record.provider_error is not None
    assert len(record.provider_error) == 300


def test_timeout_and_network_keep_unknown_answer_details_none() -> None:
    """LOG-2: no response means status, error code, Retry-After and text are None."""
    async def transport_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    _, record, _ = call_once(handler=transport_error)
    assert record.outcome == "network"
    assert record.http_status is None
    assert record.error_code is None
    assert record.retry_after_seconds is None
    assert record.provider_error is None

    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json=completion())

    _, record, _ = call_once(
        handler=slow, settings=call_settings(timeout_seconds=0.05)
    )
    assert record.outcome == "timeout"
    assert record.http_status is None
    assert record.error_code is None
    assert record.retry_after_seconds is None
    assert record.provider_error is None
