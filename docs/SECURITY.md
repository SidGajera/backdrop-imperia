# Security Controls

## Edge & Browser Security
- **HTTPS & HSTS:** Enforced at Nginx (`infra/nginx/backdrop-imperia.conf`), `web/src/proxy.ts`, and API production responses (`max-age=63072000; includeSubDomains; preload`).
- **Strict CSP with per-request nonces:** Generated in `web/src/proxy.ts` (`script-src 'self' 'nonce-...' 'strict-dynamic'`, `frame-ancestors 'none'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, explicit `img-src` and `connect-src` origins).
- **Security headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Cache-Control: no-store` on `/api/v1/admin`, `/api/v1/cart`, `/api/v1/checkout`, `/api/v1/orders`.
- **CORS:** Exact allowlist via `CORS_ORIGINS` (never wildcard `*` with credentials).

## Authentication, Authorization & CSRF
- **Admin passwords:** Argon2id (`argon2-cffi`).
- **2FA:** TOTP required on every admin login (`pyotp`, 6 digits).
- **Sessions:** Short-lived JWT access token (`15 min`) + refresh token rotation (`7 days`, old `jti` revoked) in `HttpOnly`, `SameSite=Strict`, `Secure` (production) cookies.
- **Account lockout:** Locks admin accounts for 15 minutes (`423 Locked`) after 5 consecutive failed login attempts.
- **RBAC:** `owner`, `admin`, `staff` role checks on every admin endpoint.
- **CSRF protection:** `SameSite=Strict` cookies plus Origin-allowlist check in `SecurityMiddleware` on all state-changing cookie requests (webhooks exempted because they verify HMAC signatures).
- **Audit trail:** Every admin write logs to `audit_log` with actor ID, action, entity, changes, IP, and user agent.

## Rate Limiting (Single-Process Caveat)
- Implemented behind the `RateLimiter` Protocol in `api/app/core/rate_limit.py`.
- Limits: login (`10/min/IP`), public enquiry forms (`5/min/IP` per form), cart writes (`60/min/IP`), catalog search (`60/min/IP`).
- **Limitation:** The in-memory implementation tracks counters inside a single Python process. When scaling to multiple gunicorn workers or multiple hosts, plug in a Redis-backed `RateLimiter` without changing callers.

## Input, Database & Uploads
- **Input validation:** Strict Pydantic v2 schemas on every endpoint; SQLAlchemy parameterized queries only.
- **Least-privilege MySQL user:** Runtime user `backdrop_app` has no `DROP`, `GRANT`, `SUPER`, or `FILE` privileges; use a separate migration user for schema changes in production.
- **Secrets:** Environment variables only; never committed. `.pre-commit-config.yaml` runs `gitleaks` and `scripts/secret_scan.py`.
- **Uploads:** Signed direct upload URLs (`local` HMAC / `s3` presigned PUT), content magic-byte MIME validation, size limits, EXIF/GPS stripping, and optional ClamAV scan hook (`CLAMAV_SCAN=true`) before saving in both `PUT /api/v1/media/upload` and `media/processing/process_media.py`.

## Logging, Monitoring & Dependency Audits
- **Structured logging without PII:** `api/app/core/logging.py` redacts `password`, `token`, `secret`, `email`, `phone`, `totp_code`, `authorization`, and `cookie`.
- **Sentry:** Env-gated hook in `api/app/core/monitoring.py` (`send_default_pii=False`, activates when `SENTRY_DSN` is set and `sentry-sdk` is installed).
- **CI audits:** `infra/ci/ci.yml` runs `pip-audit -r requirements.txt` and `npm audit --audit-level=high`.

## Encrypted MySQL Backups & Restore
- Daily cron runs `infra/mysql/backup.sh` (`mysqldump --single-transaction | gzip -9 | gpg --symmetric --cipher-algo AES256`, 30-day retention).
- Restore via `infra/mysql/restore.sh`.
- Local Windows restore verification tested via `mysqldump.exe` -> `gzip` -> `cryptography.fernet` encrypted archive -> decrypt -> restore into `backdrop_restore_test` -> table/row count parity check -> cleanup.

## Compliance & Privacy
- Privacy policy covers India DPDP Act rights (access, correction, deletion via owner email).
- Pre-launch password reminder is tracked in [DEPLOYMENT.md](DEPLOYMENT.md).
