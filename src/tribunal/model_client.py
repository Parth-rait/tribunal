"""All calls to OpenRouter: one attempt, one model, no retry."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from .versions import CallSettings, canonical_model_key

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_KEY_TIMEOUT_SECONDS = 10.0

OUTCOMES = (
    "ok",
    "timeout",
    "network",
    "busy",
    "refused",
    "wrong model",
    "empty",
    "malformed",
)
RETRYABLE_OUTCOMES = frozenset(
    outcome for outcome in OUTCOMES if outcome not in ("ok", "refused")
)


@dataclass(frozen=True)
class AttemptRecord:
    """What one attempt sent and what the provider reported."""

    model_asked: str
    model_reported: str | None
    company_reported: str | None
    request_id: str | None
    tokens_in: int | None
    tokens_out: int | None
    cost: float | None
    start: float
    end: float
    outcome: str

    @property
    def retryable(self) -> bool:
        """Whether a new attempt can help (FAIL-2: refused cannot)."""
        return self.outcome in RETRYABLE_OUTCOMES


def _redact(value: str, key: str) -> str:
    if key and key in value:
        return value.replace(key, "[redacted]")
    return value


def _text_or_none(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _int_or_none(value: Any) -> int | None:
    if type(value) is not int or value < 0:
        return None
    return value


def _cost_or_none(value: Any) -> float | None:
    if type(value) not in (int, float):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _error_code(error: Any) -> int | None:
    if not isinstance(error, Mapping):
        return None
    code = error.get("code")
    if type(code) is int:
        return code
    if isinstance(code, str) and code.strip().isdigit():
        return int(code.strip())
    return None


def _error_outcome(error: Any) -> str:
    code = _error_code(error)
    if code == 429 or (code is not None and 500 <= code <= 599):
        return "busy"
    return "refused"


def _status_outcome(status: int) -> str:
    if status == 429 or 500 <= status <= 599:
        return "busy"
    return "refused"


def _record(
    *,
    key: str,
    model_asked: str,
    start: float,
    end: float,
    outcome: str,
    model_reported: Any = None,
    company_reported: Any = None,
    request_id: Any = None,
    usage: Any = None,
) -> AttemptRecord:
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost: float | None = None
    if isinstance(usage, Mapping):
        tokens_in = _int_or_none(usage.get("prompt_tokens"))
        tokens_out = _int_or_none(usage.get("completion_tokens"))
        cost = _cost_or_none(usage.get("cost"))
    reported_text = _text_or_none(model_reported)
    company_text = _text_or_none(company_reported)
    request_text = _text_or_none(request_id)
    return AttemptRecord(
        model_asked=_redact(model_asked, key),
        model_reported=(
            None if reported_text is None else _redact(reported_text, key)
        ),
        company_reported=(
            None if company_text is None else _redact(company_text, key)
        ),
        request_id=None if request_text is None else _redact(request_text, key),
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost=cost,
        start=start,
        end=end,
        outcome=outcome,
    )


def _build_payload(
    model: str,
    messages: Sequence[Mapping[str, Any]],
    settings: CallSettings,
) -> dict[str, Any]:
    if not isinstance(model, str) or not model.strip():
        raise ValueError("call needs exactly one non-blank model name")
    if model.strip().lower().startswith("openrouter/"):
        raise ValueError("call needs one model, not an automatic router")
    if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)):
        raise TypeError("messages must be a sequence of messages")
    if not messages:
        raise ValueError("messages must not be empty")
    return {
        "model": model,
        "messages": [dict(message) for message in messages],
        "temperature": settings.temperature,
        "max_tokens": settings.max_output_tokens,
        "response_format": {"type": settings.response_format},
        "provider": {"require_parameters": settings.require_parameters},
        "usage": {"include": True},
    }


def _error_payload(body: Mapping[str, Any]) -> bool:
    return bool(body.get("error"))


class ModelClient:
    """Calls OpenRouter with one key. The key never appears in a repr or record."""

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        base_url: str = OPENROUTER_BASE_URL,
        key_timeout_seconds: float = DEFAULT_KEY_TIMEOUT_SECONDS,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("OPENROUTER_API_KEY is missing or blank")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be non-blank text")
        if (
            type(key_timeout_seconds) not in (int, float)
            or not math.isfinite(key_timeout_seconds)
            or key_timeout_seconds <= 0
        ):
            raise ValueError("key_timeout_seconds must be above 0")
        self._api_key = api_key.strip()
        self._transport = transport
        self._base_url = base_url.rstrip("/")
        self._key_timeout_seconds = float(key_timeout_seconds)

    def __repr__(self) -> str:
        return (
            f"ModelClient(base_url={self._base_url!r}, "
            f"api_key=<redacted>, transport={self._transport!r})"
        )

    def __str__(self) -> str:
        return self.__repr__()

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _attempt_record(
        self,
        *,
        model: str,
        start: float,
        end: float,
        outcome: str,
        body: Mapping[str, Any] | None = None,
    ) -> AttemptRecord:
        body = body or {}
        return _record(
            key=self._api_key,
            model_asked=model,
            start=start,
            end=end,
            outcome=outcome,
            model_reported=body.get("model"),
            company_reported=body.get("provider"),
            request_id=body.get("id"),
            usage=body.get("usage"),
        )

    async def call(
        self,
        model: str,
        messages: Sequence[Mapping[str, Any]],
        settings: CallSettings,
    ) -> tuple[str | None, AttemptRecord]:
        """Make one attempt on exactly one model. Never retries."""
        payload = _build_payload(model, messages, settings)
        limit = float(settings.timeout_seconds)
        start = time.time()
        try:
            async with asyncio.timeout(limit):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    timeout=httpx.Timeout(limit),
                ) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions",
                        json=payload,
                        headers=self._headers(),
                    )
        except (TimeoutError, httpx.TimeoutException):
            end = time.time()
            return None, self._attempt_record(
                model=model, start=start, end=end, outcome="timeout"
            )
        except httpx.HTTPError:
            end = time.time()
            return None, self._attempt_record(
                model=model, start=start, end=end, outcome="network"
            )

        end = time.time()
        status = response.status_code
        if not (200 <= status < 300):
            outcome = _status_outcome(status)
            try:
                body = response.json()
            except ValueError:
                body = None
            return None, self._attempt_record(
                model=model,
                start=start,
                end=end,
                outcome=outcome,
                body=body if isinstance(body, Mapping) else None,
            )

        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, Mapping):
            return None, self._attempt_record(
                model=model, start=start, end=end, outcome="malformed"
            )

        if _error_payload(body):
            outcome = _error_outcome(body.get("error"))
            return None, self._attempt_record(
                model=model, start=start, end=end, outcome=outcome, body=body
            )

        reported = _text_or_none(body.get("model"))
        if reported is None or canonical_model_key(reported) != canonical_model_key(model):
            return None, self._attempt_record(
                model=model, start=start, end=end, outcome="wrong model", body=body
            )

        choices = body.get("choices")
        first = (
            choices[0]
            if isinstance(choices, list)
            and choices
            and isinstance(choices[0], Mapping)
            else None
        )
        message = first.get("message") if isinstance(first, Mapping) else None
        content = message.get("content") if isinstance(message, Mapping) else None
        raw_text = content if isinstance(content, str) else None
        finish_reason = first.get("finish_reason") if isinstance(first, Mapping) else None

        if finish_reason == "length":
            return raw_text, self._attempt_record(
                model=model, start=start, end=end, outcome="malformed", body=body
            )
        if raw_text is None or not raw_text.strip():
            return raw_text, self._attempt_record(
                model=model, start=start, end=end, outcome="empty", body=body
            )
        return raw_text, self._attempt_record(
            model=model, start=start, end=end, outcome="ok", body=body
        )

    async def free_calls_left(self) -> int | None:
        """Ask OpenRouter how many free calls remain today; None if not known."""
        limit = self._key_timeout_seconds
        try:
            async with asyncio.timeout(limit):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    timeout=httpx.Timeout(limit),
                ) as client:
                    response = await client.get(
                        f"{self._base_url}/key",
                        headers=self._headers(),
                    )
            if response.status_code != 200:
                return None
            body = response.json()
        except Exception:
            return None
        if not isinstance(body, Mapping):
            return None

        containers: list[Mapping[str, Any]] = []
        data = body.get("data")
        if isinstance(data, Mapping):
            containers.append(data)
        containers.append(body)
        for container in containers:
            daily = container.get("free_model_daily_requests")
            if isinstance(daily, Mapping):
                remaining = daily.get("remaining")
                if type(remaining) is int and remaining >= 0:
                    return remaining
        return None
