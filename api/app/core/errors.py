"""RFC 9457 problem details error handling, request ID context, and rolling error alerts."""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from contextvars import ContextVar
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_CONTENT_TYPE = "application/problem+json"
REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQ_ID = re.compile(r"^[a-zA-Z0-9._-]{8,64}$")

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
logger = logging.getLogger("app.errors")

STATUS_META: dict[int, tuple[str, str]] = {
    400: ("Bad Request", "bad_request"),
    401: ("Unauthorized", "unauthorized"),
    403: ("Forbidden", "forbidden"),
    404: ("Not Found", "not_found"),
    405: ("Method Not Allowed", "method_not_allowed"),
    409: ("Conflict", "conflict"),
    410: ("Gone", "gone"),
    413: ("Payload Too Large", "payload_too_large"),
    415: ("Unsupported Media Type", "unsupported_media_type"),
    422: ("Validation Error", "validation_error"),
    429: ("Too Many Requests", "rate_limited"),
    500: ("Internal Server Error", "internal_error"),
    503: ("Service Unavailable", "service_unavailable"),
}


def resolve_request_id(raw: str | None) -> str:
    if raw and _VALID_REQ_ID.match(raw.strip()):
        return raw.strip()
    return uuid4().hex


def current_request_id(request: Request | None = None) -> str:
    if request is not None:
        state_id = getattr(request.state, "request_id", None)
        if isinstance(state_id, str) and state_id:
            return state_id
    ctx_id = request_id_var.get()
    return ctx_id or uuid4().hex


class _RollingCounter:
    """In-process rolling window counter for 5xx / media-404 spike alerts."""

    def __init__(self, name: str, window_seconds: int = 60, threshold: int = 10) -> None:
        self.name = name
        self.window_seconds = window_seconds
        self.threshold = threshold
        self._events: deque[float] = deque()
        self._lock = Lock()
        self._last_alert_at = 0.0

    def record(self, request_id: str, context: str = "") -> int:
        now = time.monotonic()
        with self._lock:
            cutoff = now - self.window_seconds
            while self._events and self._events[0] < cutoff:
                self._events.popleft()
            self._events.append(now)
            count = len(self._events)
            if count >= self.threshold and (now - self._last_alert_at) >= self.window_seconds:
                self._last_alert_at = now
                logger.warning(
                    "ALERT spike=%s count=%d window_s=%d request_id=%s context=%s",
                    self.name,
                    count,
                    self.window_seconds,
                    request_id,
                    context,
                )
            return count

    def count(self) -> int:
        now = time.monotonic()
        with self._lock:
            cutoff = now - self.window_seconds
            while self._events and self._events[0] < cutoff:
                self._events.popleft()
            return len(self._events)


MEDIA_404_COUNTER = _RollingCounter("media_404", window_seconds=60, threshold=10)
SERVER_5XX_COUNTER = _RollingCounter("api_5xx", window_seconds=60, threshold=5)


def get_alert_summary() -> dict[str, Any]:
    return {
        "media_404_last_60s": MEDIA_404_COUNTER.count(),
        "media_404_threshold": MEDIA_404_COUNTER.threshold,
        "api_5xx_last_60s": SERVER_5XX_COUNTER.count(),
        "api_5xx_threshold": SERVER_5XX_COUNTER.threshold,
    }


def _plain_validation_message(err: dict[str, Any]) -> str:
    msg = str(err.get("msg") or "Invalid value.")
    # Strip Pydantic internal prefix when present.
    if msg.startswith("Value error, "):
        msg = msg[len("Value error, ") :]
    return msg


def build_problem_response(
    *,
    status_code: int,
    detail: str,
    request_id: str,
    code: str | None = None,
    title: str | None = None,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    default_title, default_code = STATUS_META.get(
        status_code,
        ("Request Error", f"http_{status_code}"),
    )
    resolved_code = code or default_code
    body: dict[str, Any] = {
        "type": f"urn:backdrop:error:{resolved_code}",
        "title": title or default_title,
        "status": status_code,
        "detail": detail,
        "code": resolved_code,
        "request_id": request_id,
    }
    if errors:
        body["errors"] = errors

    resp_headers = dict(headers or {})
    resp_headers[REQUEST_ID_HEADER] = request_id
    return JSONResponse(
        status_code=status_code,
        content=body,
        media_type=PROBLEM_CONTENT_TYPE,
        headers=resp_headers,
    )


class ProblemDetailError(Exception):
    """Domain exception translated directly into RFC 9457 problem details."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        *,
        code: str | None = None,
        title: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
        self.title = title
        self.headers = headers


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ProblemDetailError)
    async def handle_problem_error(request: Request, exc: ProblemDetailError) -> JSONResponse:
        req_id = current_request_id(request)
        if exc.status_code >= 500:
            SERVER_5XX_COUNTER.record(req_id, request.url.path)
        return build_problem_response(
            status_code=exc.status_code,
            detail=exc.detail,
            request_id=req_id,
            code=exc.code,
            title=exc.title,
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = current_request_id(request)
        raw_detail = exc.detail
        if isinstance(raw_detail, dict):
            detail = str(raw_detail.get("detail") or raw_detail.get("message") or "Request failed.")
            code = str(raw_detail["code"]) if raw_detail.get("code") else None
        else:
            detail = str(raw_detail) if raw_detail else "Request failed."
            code = None

        headers = dict(exc.headers or {})
        if exc.status_code == 404 and request.url.path.startswith("/api/v1/media/files/"):
            code = code or "media_not_found"
            headers.setdefault("Cache-Control", "public, max-age=60")
            MEDIA_404_COUNTER.record(req_id, request.url.path)

        if exc.status_code >= 500:
            SERVER_5XX_COUNTER.record(req_id, request.url.path)
            logger.error(
                "HTTP %d path=%s request_id=%s code=%s",
                exc.status_code,
                request.url.path,
                req_id,
                code or "http_error",
            )
            detail = "The service encountered an unexpected error. Please try again."

        return build_problem_response(
            status_code=exc.status_code,
            detail=detail,
            request_id=req_id,
            code=code,
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        req_id = current_request_id(request)
        field_errors: list[dict[str, str]] = []
        for err in exc.errors():
            loc_parts = [str(p) for p in err.get("loc", ())]
            field = ".".join(loc_parts) if loc_parts else "request"
            field_errors.append(
                {
                    "field": field,
                    "message": _plain_validation_message(err),
                    "type": str(err.get("type") or "invalid"),
                }
            )
        return build_problem_response(
            status_code=422,
            detail="Please check the highlighted fields and try again.",
            request_id=req_id,
            code="validation_error",
            errors=field_errors,
        )

    @app.exception_handler(OperationalError)
    async def handle_db_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
        req_id = current_request_id(request)
        SERVER_5XX_COUNTER.record(req_id, request.url.path)
        logger.error(
            "Database unavailable path=%s request_id=%s error_type=%s",
            request.url.path,
            req_id,
            type(exc).__name__,
        )
        return build_problem_response(
            status_code=503,
            detail="The store database is temporarily unavailable. Please try again shortly.",
            request_id=req_id,
            code="service_unavailable",
            headers={"Retry-After": "10"},
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        req_id = current_request_id(request)
        SERVER_5XX_COUNTER.record(req_id, request.url.path)
        logger.exception(
            "Database error path=%s request_id=%s error_type=%s",
            request.url.path,
            req_id,
            type(exc).__name__,
        )
        return build_problem_response(
            status_code=500,
            detail="We could not complete your request right now. Please try again.",
            request_id=req_id,
            code="internal_error",
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        req_id = current_request_id(request)
        SERVER_5XX_COUNTER.record(req_id, request.url.path)
        logger.exception(
            "Unhandled error path=%s request_id=%s error_type=%s",
            request.url.path,
            req_id,
            type(exc).__name__,
        )
        return build_problem_response(
            status_code=500,
            detail="An unexpected error occurred. Please try again with the reference ID.",
            request_id=req_id,
            code="internal_error",
        )
