"""Step 27 real-MySQL tests for customer accounts (/api/v1/account)."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from app.core.customer_auth import CUST_CSRF_COOKIE, CUST_CSRF_HEADER
from app.core.database import get_session_factory
from app.integrations.customer_mail import clear_dev_mail_sink, get_dev_mail_sink
from app.main import app
from app.models.catalog import Product
from app.models.customer import Customer, LoginCode
from app.models.order import Order
from fastapi.testclient import TestClient
from sqlalchemy import delete, select


def _cleanup_email(email: str) -> None:
    with get_session_factory()() as db:
        for c in db.scalars(select(Customer).where(Customer.email == email)).all():
            db.delete(c)
        db.execute(delete(LoginCode).where(LoginCode.email == email))
        db.execute(delete(Order).where(Order.customer_email == email))
        db.commit()


def _extract_code(email: str) -> str:
    msgs = get_dev_mail_sink(email)
    assert msgs, f"No dev mail sent to {email}"
    m = re.search(r"sign-in code is:\s*(\d{6})", msgs[0]["body"])
    assert m, f"Code not found in body: {msgs[0]['body']}"
    return m.group(1)


def _csrf_headers(client: TestClient) -> dict[str, str]:
    tok = client.cookies.get(CUST_CSRF_COOKIE, "")
    return {CUST_CSRF_HEADER: tok}


def test_account_full_lifecycle_otp_linking_isolation_export_delete() -> None:
    clear_dev_mail_sink()
    email_a = "qa-cust-a@backdrop-test.invalid"
    email_b = "qa-cust-b@backdrop-test.invalid"
    _cleanup_email(email_a)
    _cleanup_email(email_b)

    # Seed a guest order for email_a to verify auto-linking after email verification.
    with get_session_factory()() as db:
        sample_product = db.scalar(select(Product).limit(1))
        assert sample_product is not None
        sample_prod_id = int(sample_product.id)
        guest_order_num = "BI-QA-GUEST-27"
        db.execute(delete(Order).where(Order.order_number == guest_order_num))
        db.add(
            Order(
                order_number=guest_order_num,
                customer_id=None,
                customer_name="Guest Buyer A",
                customer_phone="+919876543210",
                customer_email=email_a,
                shipping_address_json={"city": "Surat", "state": "Gujarat", "pin_code": "395004"},
                status="pending",
                payment_method="razorpay",
                subtotal_paise=129900,
                total_paise=129900,
            )
        )
        db.commit()

    client_a = TestClient(app)
    client_b = TestClient(app)

    # 1. Enumeration safety: identical response for new vs existing emails.
    r_req_a = client_a.post("/api/v1/account/request-code", json={"email": email_a})
    r_req_b = client_b.post("/api/v1/account/request-code", json={"email": email_b})
    assert r_req_a.status_code == 200 and r_req_b.status_code == 200
    assert r_req_a.json()["message"] == r_req_b.json()["message"]

    # 2. Verify code signs in A, links guest order, returns separate customer cookies.
    code_a = _extract_code(email_a)
    r_ver_a = client_a.post(
        "/api/v1/account/verify-code",
        json={"email": email_a, "code": code_a, "marketing_consent": False},
    )
    assert r_ver_a.status_code == 200, r_ver_a.text
    prof_a = r_ver_a.json()
    assert prof_a["email"] == email_a
    assert prof_a["email_verified"] is True
    assert prof_a["marketing_consent"] is False
    assert prof_a["linked_orders_count"] >= 1
    assert "bi_cust_access" in client_a.cookies
    assert "bi_admin_access" not in client_a.cookies

    # 3. Single use: reusing the same OTP fails.
    r_reuse = client_a.post("/api/v1/account/verify-code", json={"email": email_a, "code": code_a})
    assert r_reuse.status_code == 400

    # 4. CSRF enforced on mutating routes.
    r_no_csrf = client_a.post(
        "/api/v1/account/addresses",
        json={
            "recipient_name": "Buyer A",
            "phone": "9876543210",
            "line1": "12 Ring Road",
            "city": "Surat",
            "state": "Gujarat",
            "pin_code": "395004",
        },
    )
    assert r_no_csrf.status_code == 403

    # 5. Create address for A with CSRF.
    r_addr = client_a.post(
        "/api/v1/account/addresses",
        headers=_csrf_headers(client_a),
        json={
            "recipient_name": "Buyer A",
            "phone": "9876543210",
            "line1": "12 Ring Road",
            "city": "Surat",
            "state": "Gujarat",
            "pin_code": "395004",
            "is_default": True,
        },
    )
    assert r_addr.status_code == 201
    addr_a_id = r_addr.json()["id"]

    # 6. Verify B and test strict ownership isolation (B cannot read A's order or delete A's addr).
    code_b = _extract_code(email_b)
    r_ver_b = client_b.post("/api/v1/account/verify-code", json={"email": email_b, "code": code_b})
    assert r_ver_b.status_code == 200
    assert client_b.get(f"/api/v1/account/orders/{guest_order_num}").status_code == 404
    assert (
        client_b.delete(
            f"/api/v1/account/addresses/{addr_a_id}",
            headers=_csrf_headers(client_b),
        ).status_code
        == 404
    )

    # 7. Shortlist add + public share view.
    sls = client_a.get("/api/v1/account/shortlists").json()
    sl_id = sls[0]["id"]
    r_add = client_a.post(
        f"/api/v1/account/shortlists/{sl_id}/items",
        headers=_csrf_headers(client_a),
        json={"product_id": sample_prod_id},
    )
    assert r_add.status_code == 200
    r_share = client_a.post(
        f"/api/v1/account/shortlists/{sl_id}/share",
        headers=_csrf_headers(client_a),
        json={"is_public": True},
    )
    share_token = r_share.json()["share_token"]
    assert share_token
    anon = TestClient(app)
    r_pub = anon.get(f"/api/v1/account/shortlists/public/{share_token}")
    assert r_pub.status_code == 200
    assert len(r_pub.json()["items"]) == 1

    # 8. Refresh rotation works.
    old_refresh = client_a.cookies.get("bi_cust_refresh")
    r_ref = client_a.post("/api/v1/account/refresh")
    assert r_ref.status_code == 200
    assert client_a.cookies.get("bi_cust_refresh") != old_refresh

    # 9. DPDP data export works.
    r_exp = client_a.post("/api/v1/account/export-data", headers=_csrf_headers(client_a))
    assert r_exp.status_code == 200
    assert r_exp.json()["data"]["profile"]["email"] == email_a

    # 10. Delete account anonymizes PII, revokes sessions, sends confirmation email.
    r_del = client_a.delete("/api/v1/account/me", headers=_csrf_headers(client_a))
    assert r_del.status_code == 200
    assert client_a.get("/api/v1/account/me").status_code == 401

    _cleanup_email(email_b)
    with get_session_factory()() as db:
        db.execute(delete(Order).where(Order.order_number == guest_order_num))
        db.execute(delete(Customer).where(Customer.email.like("deleted-%@removed.invalid")))
        db.execute(delete(LoginCode).where(LoginCode.email == email_a))
        db.commit()


def test_code_expiry_and_attempt_lockout() -> None:
    clear_dev_mail_sink()
    email = "qa-cust-lock@backdrop-test.invalid"
    _cleanup_email(email)
    client = TestClient(app)

    # 5 wrong attempts lock out the code with HTTP 429.
    assert client.post("/api/v1/account/request-code", json={"email": email}).status_code == 200
    code = _extract_code(email)
    wrong = "000000" if code != "000000" else "111111"
    statuses = [
        client.post("/api/v1/account/verify-code", json={"email": email, "code": wrong}).status_code
        for _ in range(5)
    ]
    assert statuses[:4] == [400, 400, 400, 400]
    assert statuses[4] == 429

    # Expired code rejected cleanly with 400.
    assert client.post("/api/v1/account/request-code", json={"email": email}).status_code == 200
    code2 = _extract_code(email)
    with get_session_factory()() as db:
        rec = db.scalar(
            select(LoginCode).where(LoginCode.email == email).order_by(LoginCode.id.desc())
        )
        assert rec is not None
        rec.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    r_exp = client.post("/api/v1/account/verify-code", json={"email": email, "code": code2})
    assert r_exp.status_code == 400
    assert "expired" in r_exp.json()["detail"].lower()
    _cleanup_email(email)
