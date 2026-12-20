#!/usr/bin/env python3
"""Create the first owner admin user with Argon2id password, TOTP 2FA, and 10 recovery codes.

Usage:
    api/.venv/bin/python scripts/create_owner.py --email owner@example.com --name "Store Owner"
    (Prompts securely for password if --password is omitted.)
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.security import (
    build_totp_uri,
    generate_recovery_codes,
    generate_totp_secret,
    hash_password,
    hash_recovery_code,
)
from app.models.user import AdminRecoveryCode, User
from app.services.audit import record_audit_log


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an owner admin account with TOTP 2FA.")
    parser.add_argument("--email", required=True, help="Owner email address.")
    parser.add_argument("--name", required=True, help="Owner full name.")
    parser.add_argument(
        "--password",
        default=None,
        help="Password (omit to enter interactively).",
    )
    args = parser.parse_args()

    email = args.email.strip().lower()
    password = args.password or getpass.getpass("Owner password (min 12 chars): ")
    if len(password) < 12:
        print("ERROR: Password must be at least 12 characters.")
        return 1

    settings = get_settings()
    totp_secret = generate_totp_secret()
    totp_uri = build_totp_uri(totp_secret, email, settings.admin_totp_issuer)
    recovery_codes = generate_recovery_codes()

    with get_session_factory()() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            print(f"ERROR: A user with email {email} already exists.")
            return 1

        user = User(
            email=email,
            full_name=args.name.strip(),
            password_hash=hash_password(password),
            role="owner",
            status="active",
            totp_secret=totp_secret,
            totp_enabled=True,
        )
        db.add(user)
        db.flush()

        for code in recovery_codes:
            db.add(
                AdminRecoveryCode(
                    user_id=user.id,
                    code_hash=hash_recovery_code(code),
                )
            )
        db.commit()
        db.refresh(user)
        record_audit_log(
            db,
            user,
            "create_owner_cli",
            "user",
            user.id,
            after={"email": email, "role": "owner"},
        )

    print("\nOWNER ACCOUNT CREATED")
    print(f"Email       : {email}")
    print("Role        : owner")
    print(f"TOTP Secret : {totp_secret}")
    print(f"TOTP URI    : {totp_uri}")
    print("\nSave these 10 one-time recovery codes securely (shown ONCE):")
    for idx, code in enumerate(recovery_codes, start=1):
        print(f"  {idx:2d}. {code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
