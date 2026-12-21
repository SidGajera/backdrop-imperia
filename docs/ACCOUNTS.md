# Customer Accounts (`PROMPT.md` 1.26, Step 27)

Customer accounts are completely optional (guest checkout remains the default) and strictly isolated from `/admin` accounts, cookies, JWT audiences, and tables.

## Database Schema (Migration `0008_customer_accounts`)
- `customers` (extended): nullable `phone` (email-first passwordless signup), `email_verified_at`, `marketing_consent_at`, `consent_version`, `failed_login_attempts`, `locked_until`.
- `customer_sessions`: server-side refresh sessions with `token_family_id` reuse detection, `device_label`, `ip_address`, `user_agent`, `revoked_at`.
- `login_codes`: HMAC-SHA256 hashed 6-digit OTP & magic-link tokens (`10 min` expiry, single use, `5` attempt lockout).
- `shortlists` & `shortlist_items`: saved backdrops with optional read-only public share link (`/shortlist/[token]`).
- `back_in_stock_requests`: email restock alert requests.
- `data_export_requests`: DPDP Act JSON export snapshots.
- `customer_security_events`: append-only customer security audit trail (separate from admin `audit_log`).

## Security Isolation
- **Cookies:** `bi_cust_access` (15m, `httpOnly`, `SameSite=Lax`, `Secure` in prod), `bi_cust_refresh` (30d, scoped to `/api/v1/account`), `bi_cust_csrf` (double-submit `X-Customer-CSRF-Token`). Never shares cookies or signing secret derivation (`customer-jwt-v1:`) with admin (`bi_admin_*`).
- **Enumeration safety:** `/request-code` returns the identical response for new and existing emails; password login equalizes timing with a dummy Argon2id verify.
- **Guest order linking:** On email verification (code or magic link), any `orders` row with matching `customer_email` and `customer_id IS NULL` is linked and emailed.
- **Dev/test mail sink:** `GET/DELETE /api/v1/account/_test/mail-sink` is strictly disabled (`404`) when `APP_ENV=production`.

## Endpoints (`/api/v1/account`)
- Auth: `POST /request-code`, `POST /verify-code`, `POST /verify-magic-link`, `POST /login-password`, `POST /refresh`, `POST /logout`, `POST /logout-all`
- Sessions: `GET /sessions`, `DELETE /sessions/{public_id}`
- Profile & Privacy: `GET /me`, `PATCH /me`, `POST /password`, `POST /export-data`, `GET /export-data`, `DELETE /me`
- Addresses: `GET /addresses`, `POST /addresses`, `PATCH /addresses/{id}`, `DELETE /addresses/{id}`
- Orders: `GET /orders`, `GET /orders/{order_number}`, `GET /orders/{order_number}/invoice.pdf`
- Shortlists: `GET /shortlists`, `POST /shortlists`, `DELETE /shortlists/{id}`, `POST /shortlists/{id}/items`, `DELETE /shortlists/{id}/items/{product_id}`, `POST /shortlists/{id}/share`, `GET /shortlists/public/{share_token}`
- Restock: `POST /back-in-stock`, `GET /back-in-stock`

## Web Routes
- `/account/login` (email + 6-digit code, 60s resend timer, separate unticked marketing consent, magic link, optional password)
- `/account` (profile, optional password, orders + GST invoice PDF download, addresses CRUD, shortlist + share toggle, active devices, DPDP data export, delete account with confirmation)
- `/shortlist/[token]` (read-only shared shortlist view, `noindex`)
- All `/account` and `/shortlist` paths are `noindex` and disallowed in `robots.txt`.

## Email Templates (`api/app/integrations/customer_mail.py`)
1. Sign-in 6-digit code + magic link
2. New device login notice
3. Guest order(s) linked confirmation
4. Account deletion confirmation
