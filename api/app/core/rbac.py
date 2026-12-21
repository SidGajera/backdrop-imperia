"""Admin RBAC permission matrix and order state machine (Step 8 / docs/ADMIN.md)."""

from __future__ import annotations

ADMIN_ROLES = ("owner", "manager", "support", "content")

PERMISSION_MATRIX: dict[str, frozenset[str]] = {
    "owner": frozenset(
        {
            "dashboard:read",
            "products:read",
            "products:write",
            "media:read",
            "media:write",
            "media:delete",
            "collections:read",
            "collections:write",
            "cms:read",
            "cms:write",
            "orders:read",
            "orders:write",
            "orders:refund",
            "orders:export",
            "enquiries:read",
            "enquiries:write",
            "reviews:read",
            "reviews:write",
            "redirects:read",
            "redirects:write",
            "coupons:read",
            "coupons:write",
            "customers:read",
            "settings:read",
            "settings:write",
            "users:read",
            "users:write",
            "audit:read",
        }
    ),
    "manager": frozenset(
        {
            "dashboard:read",
            "products:read",
            "products:write",
            "media:read",
            "media:write",
            "media:delete",
            "collections:read",
            "collections:write",
            "cms:read",
            "cms:write",
            "orders:read",
            "orders:write",
            "orders:refund",
            "orders:export",
            "enquiries:read",
            "enquiries:write",
            "reviews:read",
            "reviews:write",
            "redirects:read",
            "redirects:write",
            "coupons:read",
            "coupons:write",
            "customers:read",
            "settings:read",
            "audit:read",
        }
    ),
    "support": frozenset(
        {
            "dashboard:read",
            "products:read",
            "media:read",
            "collections:read",
            "cms:read",
            "orders:read",
            "orders:write",
            "orders:export",
            "enquiries:read",
            "enquiries:write",
            "reviews:read",
            "customers:read",
        }
    ),
    "content": frozenset(
        {
            "dashboard:read",
            "products:read",
            "products:write",
            "media:read",
            "media:write",
            "media:delete",
            "collections:read",
            "collections:write",
            "cms:read",
            "cms:write",
            "reviews:read",
            "reviews:write",
            "redirects:read",
            "redirects:write",
        }
    ),
}

ALLOWED_ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending_payment": ("paid", "cancelled"),
    "whatsapp_enquiry": ("paid", "cancelled"),
    "paid": ("printing", "cancelled"),
    "printing": ("shipped", "cancelled"),
    "shipped": ("delivered",),
    "delivered": (),
    "cancelled": (),
}


def has_permission(role: str, permission: str) -> bool:
    perms = PERMISSION_MATRIX.get(role)
    return bool(perms and permission in perms)


def permissions_for_role(role: str) -> list[str]:
    return sorted(PERMISSION_MATRIX.get(role, frozenset()))


def allowed_next_order_statuses(current: str) -> list[str]:
    return list(ALLOWED_ORDER_TRANSITIONS.get(current, ()))


def is_valid_order_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in ALLOWED_ORDER_TRANSITIONS.get(current, ())
