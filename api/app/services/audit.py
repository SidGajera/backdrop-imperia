from datetime import UTC, datetime
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.user import AuditLog, User

_SENSITIVE_SUBSTRINGS = ("password", "secret", "token", "totp", "code_hash", "recovery", "api_key")


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            lower_k = str(k).lower()
            if any(sub in lower_k for sub in _SENSITIVE_SUBSTRINGS):
                cleaned[str(k)] = "[REDACTED]"
            else:
                cleaned[str(k)] = _redact(v)
        return cleaned
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def client_ip_from_request(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def record_audit_log(
    db: Session,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    changes: dict[str, Any] | None = None,
    request: Request | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> AuditLog:
    safe_changes = _redact(changes) if changes is not None else None
    safe_before = _redact(before) if before is not None else None
    safe_after = _redact(after) if after is not None else None
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        before_json=safe_before,
        after_json=safe_after,
        changes_json=safe_changes if safe_changes is not None else safe_after,
        ip_address=client_ip_from_request(request) if request else None,
        user_agent=(request.headers.get("user-agent", "")[:255] if request else None),
        created_at=datetime.now(UTC),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
