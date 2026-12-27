"""Safety around every request: body size limit and response headers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urlsplit

MAX_REQUEST_BODY_BYTES = 100 * 1024
CROSS_SITE_MESSAGE = (
    "This request was refused because it did not come from this site."
)

SCOPE = dict[str, Any]
Receive = Callable[[], Awaitable[dict[str, Any]]]
Send = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[SCOPE, Receive, Send], Awaitable[None]]

CSP_VALUE = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self'; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "form-action 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "object-src 'none'"
)

SECURITY_HEADERS: tuple[tuple[str, str], ...] = (
    ("content-security-policy", CSP_VALUE),
    ("x-content-type-options", "nosniff"),
    ("x-frame-options", "DENY"),
    ("referrer-policy", "no-referrer"),
)


def _header(scope: SCOPE, name: str) -> str | None:
    target = name.lower().encode("latin-1")
    for key, value in scope.get("headers", []):
        if key.lower() == target:
            try:
                return value.decode("latin-1")
            except UnicodeDecodeError:
                return None
    return None


async def _refuse_body(send: Send) -> None:
    body = b"Request body is too large. The limit is 100 KB.\n"
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body, "more_body": False})


async def _refuse_cross_site(send: Send) -> None:
    body = (CROSS_SITE_MESSAGE + "\n").encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": 403,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body, "more_body": False})


def _origin_host(origin: str) -> str | None:
    try:
        parsed = urlsplit(origin.strip())
    except ValueError:
        return None
    if not parsed.scheme or not parsed.netloc:
        return None
    return parsed.netloc.lower()


def _same_origin_post(scope: SCOPE) -> bool:
    """Refuse a POST that another site could have started (CSRF protection)."""
    site = _header(scope, "sec-fetch-site")
    if site is not None:
        return site.strip().lower() in ("same-origin", "none")
    origin = _header(scope, "origin")
    if origin is None:
        return True
    host = _header(scope, "host")
    if host is None or not host.strip():
        return False
    origin_host = _origin_host(origin)
    if origin_host is None:
        return False
    return origin_host == host.strip().lower()


class CrossSitePostMiddleware:
    """Refuse cross-site POST requests with 403 and a plain sentence."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: SCOPE, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = str(scope.get("method", "GET")).upper()
        if method == "POST" and not _same_origin_post(scope):
            await _refuse_cross_site(send)
            return
        await self.app(scope, receive, send)


class BodyLimitMiddleware:
    """Refuse a request body above 100 KB before reading it whole."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_REQUEST_BODY_BYTES) -> None:
        if type(max_bytes) is not int or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: SCOPE, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = str(scope.get("method", "GET")).upper()
        has_body = method in ("POST", "PUT", "PATCH")
        raw_length = _header(scope, "content-length")
        if raw_length is not None:
            try:
                length = int(raw_length.strip())
            except ValueError:
                length = None
            if length is not None and length > self.max_bytes:
                await _refuse_body(send)
                return
        if not has_body:
            await self.app(scope, receive, send)
            return

        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > self.max_bytes:
                await _refuse_body(send)
                return
            if chunk:
                chunks.append(chunk)
            if not message.get("more_body", False):
                break
        full_body = b"".join(chunks)
        delivered = False

        async def replay_receive() -> dict[str, Any]:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {
                    "type": "http.request",
                    "body": full_body,
                    "more_body": False,
                }
            return await receive()

        await self.app(scope, replay_receive, send)


class SecurityHeadersMiddleware:
    """Set the content security policy and other safe headers on responses."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: SCOPE, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {key.lower() for key, _ in headers}
                for name, value in SECURITY_HEADERS:
                    if name.encode("latin-1") not in present:
                        headers.append((name.encode("latin-1"), value.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)
