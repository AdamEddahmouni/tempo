"""Request-scoped middleware: request ids, size limits and structured logs."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.contracts import ErrorResponse

logger = logging.getLogger("adi.request")

_BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})


class RequestContextMiddleware:
    """Pure ASGI middleware that attaches request ids, enforces body size limits
    for both declared Content-Length and streamed/chunked bodies, and logs one safe line.

    Bodies, headers and query values are never logged, so deal communications
    and provider credentials cannot leak into logs.
    """

    def __init__(self, app: ASGIApp, *, max_request_bytes: int) -> None:
        self.app = app
        self.max_request_bytes = max_request_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_headers = scope.get("headers") or []
        request_id = self._header_first(raw_headers, b"x-request-id") or uuid.uuid4().hex[:12]
        scope.setdefault("state", {})["request_id"] = request_id

        method = str(scope.get("method", "GET")).upper()
        path = str(scope.get("path", "/"))
        started = time.perf_counter()

        content_lengths = self._header_all(raw_headers, b"content-length")
        if content_lengths:
            parsed_lengths: list[int] = []
            for raw_value in content_lengths:
                cleaned = raw_value.strip()
                if not cleaned or not cleaned.isascii() or not cleaned.isdigit():
                    await self._send_error(
                        scope,
                        receive,
                        send,
                        response=self._bad_content_length(
                            request_id, "Malformed Content-Length header."
                        ),
                        request_id=request_id,
                        method=method,
                        path=path,
                        started=started,
                    )
                    return
                parsed_lengths.append(int(cleaned))
            if len(set(parsed_lengths)) > 1:
                await self._send_error(
                    scope,
                    receive,
                    send,
                    response=self._bad_content_length(
                        request_id, "Conflicting Content-Length headers."
                    ),
                    request_id=request_id,
                    method=method,
                    path=path,
                    started=started,
                )
                return
            if parsed_lengths[0] > self.max_request_bytes:
                await self._send_error(
                    scope,
                    receive,
                    send,
                    response=self._too_large(request_id, self.max_request_bytes),
                    request_id=request_id,
                    method=method,
                    path=path,
                    started=started,
                )
                return

        has_transfer_encoding = bool(self._header_all(raw_headers, b"transfer-encoding"))
        should_read_body = (
            method in _BODY_METHODS or bool(content_lengths) or has_transfer_encoding
        )

        app_receive: Receive = receive
        if should_read_body:
            chunks: list[bytes] = []
            received_bytes = 0
            disconnected = False
            while True:
                message = await receive()
                msg_type = message.get("type")
                if msg_type == "http.disconnect":
                    disconnected = True
                    break
                if msg_type == "http.request":
                    chunk = message.get("body", b"")
                    if chunk:
                        received_bytes += len(chunk)
                        if received_bytes > self.max_request_bytes:
                            await self._send_error(
                                scope,
                                receive,
                                send,
                                response=self._too_large(request_id, self.max_request_bytes),
                                request_id=request_id,
                                method=method,
                                path=path,
                                started=started,
                            )
                            return
                        chunks.append(chunk)
                    if not message.get("more_body", False):
                        break

            buffered = b"".join(chunks)
            sent_body = False

            async def replay_receive() -> Message:
                nonlocal sent_body
                if not sent_body:
                    sent_body = True
                    if disconnected and not buffered:
                        return {"type": "http.disconnect"}
                    return {"type": "http.request", "body": buffered, "more_body": False}
                return await receive()

            app_receive = replay_receive

        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = [
                    (k, v)
                    for k, v in (message.get("headers") or [])
                    if k.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, app_receive, send_wrapper)
        finally:
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "request_id=%s method=%s path=%s status=%s duration_ms=%s",
                request_id,
                method,
                path,
                status_code,
                duration_ms,
            )

    @staticmethod
    def _header_all(headers: list[tuple[bytes, bytes]], name: bytes) -> list[str]:
        target = name.lower()
        return [
            value.decode("latin-1")
            for key, value in headers
            if key.lower() == target
        ]

    @classmethod
    def _header_first(cls, headers: list[tuple[bytes, bytes]], name: bytes) -> str | None:
        values = cls._header_all(headers, name)
        return values[0] if values else None

    @staticmethod
    async def _send_error(
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        response: JSONResponse,
        request_id: str,
        method: str,
        path: str,
        started: float,
    ) -> None:
        await response(scope, receive, send)
        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s",
            request_id,
            method,
            path,
            response.status_code,
            duration_ms,
        )

    @staticmethod
    def _bad_content_length(request_id: str, message: str) -> JSONResponse:
        payload: dict[str, Any] = ErrorResponse(
            code="bad_request",
            message=message,
            details={"header": "content-length"},
        ).model_dump(mode="json")
        return JSONResponse(
            status_code=400,
            content=payload,
            headers={"x-request-id": request_id},
        )

    @staticmethod
    def _too_large(request_id: str, limit: int) -> JSONResponse:
        payload = ErrorResponse(
            code="payload_too_large",
            message=f"The request body exceeds the {limit} byte limit.",
            details={"limit_bytes": limit},
        )
        return JSONResponse(
            status_code=413,
            content=payload.model_dump(mode="json"),
            headers={"x-request-id": request_id},
        )
