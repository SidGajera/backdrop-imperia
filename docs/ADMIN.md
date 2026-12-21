# Admin Panel Guide (`docs/ADMIN.md`)

The Backdrop Imperia admin panel lives at `/admin` (configured via `admin_url()` / `ROUTES.admin`) under its own Next.js route group and layout. It is marked `noindex, nofollow`, disallowed in `robots.txt`, and excluded from `sitemap.xml`.

All admin API routes live under `/api/v1/admin` behind strict auth, double-submit CSRF verification (`bi_admin_csrf` cookie + `X-CSRF-Token` header), rate limiting, and role-based permissions.

## Creating the first Owner account

Use the CLI script (never commit credentials or recovery codes to Git):

```bash
# Linux / macOS
./scripts/create_owner --email owner@backdropimperia.com --name "Store Owner"

# Windows PowerShell
api\.venv\Scripts\python.exe scripts\create_owner.py --email owner@backdropimperia.com --name "Store Owner"
```

The script prints your Base32 TOTP secret, `otpauth://` URI, and **10 one-time recovery codes** (shown once, stored Argon2id-hashed in `admin_recovery_codes`).

## Roles & Permission Matrix

| Capability | owner | manager | support | content |
| :--- | :---: | :---: | :---: | :---: |
| Dashboard overview (`dashboard:read`) | Yes | Yes | Yes | Yes |
| Products read (`products:read`) | Yes | Yes | Yes | Yes |
| Products create/edit/bulk (`products:write`) | Yes | Yes | No | Yes |
| Media library read (`media:read`) | Yes | Yes | Yes | Yes |
| Media upload/edit (`media:write`) | Yes | Yes | No | Yes |
| Media delete (`media:delete`) | Yes | Yes | No | Yes |
| Collections read (`collections:read`) | Yes | Yes | Yes | Yes |
| Collections create/edit (`collections:write`) | Yes | Yes | No | Yes |
| Content (CMS) read (`cms:read`) | Yes | Yes | Yes | Yes |
| Content (CMS) create/edit/delete/restore (`cms:write`) | Yes | Yes | No | Yes |
| Orders read / CSV export (`orders:read`, `orders:export`) | Yes | Yes | Yes | No |
| Orders status/notes/resend invoice (`orders:write`) | Yes | Yes | Yes | No |
| Orders manual refund log (`orders:refund`) | Yes | Yes | No | No |
| Enquiries read/update (`enquiries:read`, `enquiries:write`) | Yes | Yes | Yes | No |
| Reviews read (`reviews:read`) | Yes | Yes | Yes | Yes |
| Reviews approve/hide (`reviews:write`) | Yes | Yes | No | Yes |
| Redirects read/write/CSV (`redirects:read`, `redirects:write`) | Yes | Yes | No | Yes |
| Coupons read/write (`coupons:read`, `coupons:write`) | Yes | Yes | No | No |
| Customers read (`customers:read`) | Unmasked | Masked | Masked | No |
| Site settings read (`settings:read`) | Yes | Yes | No | No |
| Site settings write (`settings:write`) | Yes | No | No | No |
| Admin users & 2FA reset (`users:read`, `users:write`) | Yes | No | No | No |
| Audit log read (`audit:read`) | Yes | Yes | No | No |

## Screens

- `/admin`: Dashboard (today & 7-day orders/revenue, pending orders, new enquiries, catalog health warnings)
- `/admin/products`, `/admin/products/new`, `/admin/products/[id]`: Keyset-paginated catalog with search, filters, bulk status, lookup-table occasion/style, rupee-to-paise pricing, SKU, stock, SEO fields, auto 301 redirect on slug change
- `/admin/media`: Drag-and-drop multi-file uploader with progress, EXIF GPS stripping, ClamAV hook, content-type/size/checksum validation, required alt text, primary toggle, sharded `/media` storage, delete from disk + DB together
- `/admin/collections`: CRUD for collection names, slugs, intro copy, SEO metadata, sort order
- `/admin/content`: Unified Step 30 CMS manager for Menus (header & footer), Homepage sections (order & show/hide), Banners & popups, FAQs (soft delete & restore), Guides, Pages (with version history & restore), Trust stats (with verification date), Message templates, and Feature flags (COD, bulk discount, popup, accounts, reviews)
- `/admin/orders`, `/admin/orders/[id]`: Filters, keyset pagination, CSV export, allowed state machine transitions only (`pending_payment/whatsapp_enquiry -> paid -> printing -> shipped -> delivered`, `cancelled` where permitted), internal notes, resend invoice, manual refund log, print packing slip and invoice PDF
- `/admin/enquiries`: Studio set, custom size, and contact leads (`new`, `quoted`, `won`, `lost`), notes, assignee, prefilled WhatsApp click-to-chat link
- `/admin/reviews`: Moderation queue for verified purchase reviews
- `/admin/redirects`: CRUD, hit counter, CSV import
- `/admin/coupons`: Percentage and flat INR coupons with min order, limits, validity
- `/admin/customers`: Read-only list/detail with privacy masking for non-owners
- `/admin/settings`: Seller legal name, address, GSTIN, grievance officer, contact, WhatsApp, announcement bar (exposed read-only via `GET /api/v1/site-settings`)
- `/admin/users`: Owner-only account management, role updates, disable, password reset, force 2FA reset
- `/admin/audit-log`: Read-only audit trail with `before_json`, `after_json` (secrets redacted), actor, entity, IP, keyset pagination
- `/admin/sessions`: Active session list, revoke single session, sign out everywhere, 2FA QR rotation

## Recovery Steps

- **Lost authenticator device:** Sign in using one of your 10 one-time recovery codes (`XXXX-XXXX`), then open **Security (`/admin/sessions`)** and rotate your 2FA QR code to receive 10 fresh codes.
- **Lost all recovery codes:** Another `owner` can click **Force 2FA reset** under `/admin/users`. If there is only one owner, run a manual DB reset on the server or create a new owner via `scripts/create_owner.py`.
- **Suspected compromised session:** Use **Sign out everywhere** on `/admin/sessions`. Refresh token reuse automatically revokes the entire token family and writes `refresh_reuse_detected` to `audit_log`.
- **Account locked out:** Repeated failures trigger exponential backoff (`1m`, `5m`, `15m`, `60m` after 5 attempts). Wait for the countdown shown in the error message, or ask an `owner` to reset the password.
