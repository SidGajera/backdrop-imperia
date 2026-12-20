"""Security headers, CSRF Origin check for cookie auth, and rate limiting middleware."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.cookies import CART_COOKIE_NAME
from app.core.errors import (
    REQUEST_ID_HEADER,
    build_problem_response,
    request_id_var,
    resolve_request_id,
)
from app.core.rate_limit import get_rate_limiter
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    verify_csrf_token,
)

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_PREFIXES = ("/api/v1/webhooks/",)
ADMIN_CSRF_EXEMPT_PATHS = frozenset(
    {
        "/api/v1/admin/auth/login",
        "/api/v1/admin/auth/refresh",
    }
)
NO_STORE_PREFIXES = (
    "/api/v1/admin",
    "/api/v1/cart",
    "/api/v1/checkout",
    "/api/v1/orders",
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        settings = get_settings()
        path = request.url.path
        ip = _client_ip(request)
        req_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
        request.state.request_id = req_id
        token = request_id_var.set(req_id)

        try:
            # 1. CSRF Origin allowlist check for state-changing requests carrying auth/cart cookies.
            if (
                request.method not in SAFE_METHODS
                and not path.startswith(CSRF_EXEMPT_PREFIXES)
                and (
                    ACCESS_COOKIE_NAME in request.cookies
                    or REFRESH_COOKIE_NAME in request.cookies
                    or CART_COOKIE_NAME in request.cookies
                )
            ):
                origin = request.headers.get("origin")
                if origin and origin.rstrip("/") not in {
                    o.rstrip("/") for o in settings.cors_origin_list
                }:
                    return build_problem_response(
                        status_code=403,
                        detail="Cross-origin state-changing request blocked (CSRF).",
                        request_id=req_id,
                        code="csrf_origin_blocked",
                    )

            # 1b. Double-submit CSRF token check for every mutating admin endpoint.
            if (
                request.method not in SAFE_METHODS
                and path.startswith("/api/v1/admin/")
                and path not in ADMIN_CSRF_EXEMPT_PATHS
                and (
                    ACCESS_COOKIE_NAME in request.cookies
                    or REFRESH_COOKIE_NAME in request.cookies
                )
                and not verify_csrf_token(
                    request.cookies.get(CSRF_COOKIE_NAME),
                    request.headers.get(CSRF_HEADER_NAME),
                )
            ):
                return build_problem_response(
                    status_code=403,
                    detail="Missing or invalid CSRF token.",
                    request_id=req_id,
                    code="csrf_invalid",
                )

            # 2. Global in-process rate limiting on login, 2FA, cart, and catalog search.
            limiter = get_rate_limiter()
            if path in {"/api/v1/admin/auth/login", "/api/v1/admin/auth/refresh"} and (
                request.method == "POST"
            ):
                decision = limiter.check(f"login:{ip}", limit=15, window_seconds=60)
                if not decision.allowed:
                    return build_problem_response(
                        status_code=429,
                        detail=(
                            f"Too many sign-in attempts. Please wait "
                            f"{decision.retry_after_seconds} seconds and try again."
                        ),
                        request_id=req_id,
                        code="rate_limited",
                        headers={"Retry-After": str(decision.retry_after_seconds)},
                    )
            elif path.startswith("/api/v1/admin/auth/2fa/") and request.method == "POST":
                decision = limiter.check(f"2fa:{ip}", limit=10, window_seconds=60)
                if not decision.allowed:
                    return build_problem_response(
                        status_code=429,
                        detail=(
                            f"Too many 2FA attempts. Please wait "
                            f"{decision.retry_after_seconds} seconds and try again."
                        ),
                        request_id=req_id,
                        code="rate_limited",
                        headers={"Retry-After": str(decision.retry_after_seconds)},
                    )
            elif path.startswith("/api/v1/cart") and request.method in {"POST", "PATCH", "DELETE"}:
                decision = limiter.check(f"cart:{ip}", limit=60, window_seconds=60)
                if not decision.allowed:
                    return build_problem_response(
                        status_code=429,
                        detail="Too many cart requests.",
                        request_id=req_id,
                        code="rate_limited",
                        headers={"Retry-After": str(decision.retry_after_seconds)},
                    )
            elif path == "/api/v1/products" and request.query_params.get("q"):
                decision = limiter.check(f"search:{ip}", limit=60, window_seconds=60)
                if not decision.allowed:
                    return build_problem_response(
                        status_code=429,
                        detail="Too many search requests.",
                        request_id=req_id,
                        code="rate_limited",
                        headers={"Retry-After": str(decision.retry_after_seconds)},
                    )

            response = await call_next(request)

            # 3. Strict API security headers + request ID correlation header.
            response.headers[REQUEST_ID_HEADER] = req_id
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            response.headers.setdefault(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=()",
            )
            if settings.is_production:
                response.headers.setdefault(
                    "Strict-Transport-Security",
                    "max-age=63072000; includeSubDomains; preload",
                )
            if path.startswith(NO_STORE_PREFIXES):
                response.headers["Cache-Control"] = "no-store"

            return response
        finally:
            request_id_var.reset(token)
