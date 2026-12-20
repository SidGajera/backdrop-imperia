"""Security headers, CSRF Origin check for cookie auth, and rate limiting middleware."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.cookies import CART_COOKIE_NAME
from app.core.rate_limit import get_rate_limiter
from app.core.security import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_PREFIXES = ("/api/v1/webhooks/",)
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
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Cross-origin state-changing request blocked (CSRF)."},
                )

        # 2. Global in-process rate limiting on login, cart, and catalog search.
        limiter = get_rate_limiter()
        if path == "/api/v1/admin/auth/login" and request.method == "POST":
            decision = limiter.check(f"login:{ip}", limit=10, window_seconds=60)
            if not decision.allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many login attempts. Please wait and try again."},
                    headers={"Retry-After": str(decision.retry_after_seconds)},
                )
        elif path.startswith("/api/v1/cart") and request.method in {"POST", "PATCH", "DELETE"}:
            decision = limiter.check(f"cart:{ip}", limit=60, window_seconds=60)
            if not decision.allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many cart requests."},
                    headers={"Retry-After": str(decision.retry_after_seconds)},
                )
        elif path == "/api/v1/products" and request.query_params.get("q"):
            decision = limiter.check(f"search:{ip}", limit=60, window_seconds=60)
            if not decision.allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many search requests."},
                    headers={"Retry-After": str(decision.retry_after_seconds)},
                )

        response = await call_next(request)

        # 3. Strict API security headers.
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
