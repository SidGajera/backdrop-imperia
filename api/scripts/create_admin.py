"""Bootstrap or update an admin user with Argon2id password and TOTP 2FA.

Usage:
    api/.venv/bin/python api/scripts/create_admin.py --email owner@example.com --name Owner
"""

import argparse
import getpass

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.security import build_totp_uri, generate_totp_secret, hash_password
from app.models.user import User
from sqlalchemy import select


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or reset an admin user with TOTP 2FA.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=("owner", "admin", "staff"), default="owner")
    parser.add_argument("--password", default=None, help="Optional; prompts securely if omitted.")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Admin password (min 12 chars recommended): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")

    settings = get_settings()
    email = args.email.strip().lower()
    secret = generate_totp_secret()
    pw_hash = hash_password(password)

    session_factory = get_session_factory()
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name=args.name.strip(),
                password_hash=pw_hash,
                role=args.role,
                status="active",
                totp_secret=secret,
                totp_enabled=True,
            )
            db.add(user)
            action = "Created"
        else:
            user.full_name = args.name.strip()
            user.password_hash = pw_hash
            user.role = args.role
            user.status = "active"
            user.totp_secret = secret
            user.totp_enabled = True
            user.failed_login_attempts = 0
            user.locked_until = None
            action = "Updated"
        db.commit()

    uri = build_totp_uri(secret, email, settings.admin_totp_issuer)
    print(f"{action} admin user '{email}' (role={args.role}).")
    print(f"TOTP Secret: {secret}")
    print(f"Authenticator URI: {uri}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
