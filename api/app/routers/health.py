import hmac
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.urls import media_url
from app.routers.admin import get_current_admin
from app.schemas.health import HealthResponse
from app.services.health import get_health_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    settings = get_settings()
    engine = get_engine()
    result = get_health_status(settings, engine)
    if result.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result


def _is_authorized_deep_health(request: Request) -> bool:
    settings = get_settings()
    configured = settings.health_deep_token.strip()
    if configured:
        header_token = request.headers.get("X-Health-Token", "").strip()
        auth_header = request.headers.get("Authorization", "").strip()
        bearer = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        candidate = header_token or bearer
        if candidate and hmac.compare_digest(candidate, configured):
            return True

    # Fall back to authenticated admin session check (cookie-based)
    try:
        from app.core.database import get_session_factory

        with get_session_factory()() as db:
            user = get_current_admin(request, db)
            return user is not None
    except Exception:
        return False


@router.get("/health/deep")
def health_deep_check(request: Request, response: Response) -> dict[str, Any]:
    """Protected deep deployment check: DB + TLS, sample media row, media HEAD probe."""
    if not _is_authorized_deep_health(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin session or valid health check token required.",
        )

    settings = get_settings()
    engine = get_engine()
    checks: dict[str, Any] = {
        "database": {"ok": False, "tls_active": False, "cipher": None, "error": None},
        "media_row": {"ok": False, "asset_count": 0, "sample_key": None, "error": None},
        "media_url_head": {"ok": False, "status": None, "host": None, "error": None},
    }

    sample_key: str | None = None
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            tls_cipher: str | None = None
            try:
                row = conn.execute(text("SHOW STATUS LIKE 'Ssl_cipher'")).fetchone()
                if row and len(row) >= 2 and str(row[1]).strip():
                    tls_cipher = str(row[1]).strip()
            except Exception:
                tls_cipher = None
            checks["database"] = {
                "ok": True,
                "tls_active": bool(tls_cipher),
                "cipher": tls_cipher,
                "error": None,
            }

            cnt_row = conn.execute(
                text("SELECT COUNT(*) FROM media_assets WHERE deleted_at IS NULL")
            ).fetchone()
            asset_count = int(cnt_row[0]) if cnt_row else 0
            sample_row = conn.execute(
                text(
                    "SELECT COALESCE(main_storage_key, storage_key, object_key) "
                    "FROM media_assets WHERE deleted_at IS NULL "
                    "ORDER BY id ASC LIMIT 1"
                )
            ).fetchone()
            sample_key = str(sample_row[0]).strip() if sample_row and sample_row[0] else None
            checks["media_row"] = {
                "ok": asset_count > 0 and bool(sample_key),
                "asset_count": asset_count,
                "sample_key": sample_key,
                "error": None if (asset_count > 0 and sample_key) else "no_media_assets_rows",
            }
    except Exception as exc:
        err_name = type(exc).__name__
        if not checks["database"]["ok"]:
            checks["database"]["error"] = err_name
        else:
            checks["media_row"]["error"] = err_name

    if sample_key:
        try:
            target_url = media_url(sample_key, settings)
            parsed = urlparse(target_url)
            checks["media_url_head"]["host"] = parsed.netloc
            req = urllib.request.Request(target_url, method="HEAD")
            with urllib.request.urlopen(req, timeout=5) as res:
                checks["media_url_head"]["status"] = int(res.status)
                checks["media_url_head"]["ok"] = 200 <= int(res.status) < 400
        except urllib.error.HTTPError as exc:
            checks["media_url_head"]["status"] = int(exc.code)
            checks["media_url_head"]["error"] = f"http_{exc.code}"
        except Exception as exc:
            checks["media_url_head"]["error"] = type(exc).__name__
    else:
        checks["media_url_head"]["error"] = "skipped_no_sample_key"

    all_ok = all(bool(item["ok"]) for item in checks.values())
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if all_ok else "error",
        "environment": settings.app_env,
        "storage_driver": settings.media_storage_driver,
        "checks": checks,
    }
