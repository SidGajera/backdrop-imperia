# Launch Checklist

Use this checklist before pointing DNS to production. Items marked `[x]` are implemented and verified locally; items marked `[ ]` require owner content, real credentials, or the live Linux server.

## 1. Placeholders, copy, and content
- [ ] Replace every `[YOUR ...]` placeholder in [site-config.ts](file:///c:/Users/Apple/Downloads/backdrop-imperia/web/src/lib/site-config.ts) (phone, WhatsApp, email, address, GSTIN, legal name, policies, delivery copy, social handles).
- [ ] Run `cd web && npm run check:placeholders` and confirm exit code `0` (`0 "[YOUR" placeholders remaining`).
- [ ] Run `cd web && npm run build:release` cleanly.
- [x] Zero em dashes in storefront copy, API messages, and docs.
- [x] No fake urgency, timers, stock counts, ratings, or reviews (`AggregateRating` renders only from real verified DB reviews).

## 2. Media & CDN
- [ ] Provision S3-compatible bucket (Cloudflare R2 or Backblaze B2) and attach cookieless subdomain `https://media.backdropimperia.com`.
- [ ] Process and upload real product, hero, workshop, and studio photography via `/media/processing/process_media.py` (with `MEDIA_STORAGE_DRIVER=s3`).
- [ ] Remove synthetic Step 3 test asset (`media/originals/pipeline-test.jpg` and DB row `id=1` in `media_assets`).
- [ ] Confirm required alt text is set on every product image in `/admin`.
- [ ] Re-run Lighthouse CI after real images are live to confirm mobile LCP stays under 2.5 s and CLS under 0.1.

## 3. Security & secrets
- [ ] Rotate local MySQL `root` password and generate fresh unique production passwords for `root`, `backdrop_app`, and migration user (do not copy local `.env`).
- [ ] Generate fresh random `JWT_SECRET`, `JWT_REFRESH_SECRET`, `MEDIA_SIGNING_SECRET`, and `BACKUP_PASSPHRASE` (`chmod 600` on `.env` and `/etc/backdrop-backup.env`).
- [ ] Configure `APP_ENV=production` (confirms `/docs`, `/redoc`, and `/openapi.json` return `404`).
- [ ] Configure `CORS_ORIGINS` to exact production origin(s) only.
- [ ] Enable Cloudflare Turnstile (`TURNSTILE_SECRET_KEY`), Sentry (`SENTRY_DSN`), and ClamAV (`clamscan`) hook on upload host.
- [x] Pre-commit/CI secret scan passes (`scripts/secret_scan.py`: `0 findings`).
- [x] Strict CSP with per-request nonces, HSTS, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and CSRF Origin allowlist verified.
- [ ] Run OWASP ZAP baseline scan against staging HTTPS URL and resolve any high findings.
- [ ] Confirm Redis migration plan if scaling API beyond 1 worker process (current in-memory rate limiter/cache works per single process only).

## 4. Database & backups
- [x] Alembic migrations apply cleanly to MySQL with `utf8mb4` and FULLTEXT search index.
- [x] Encrypted backup and restore scripts tested locally.
- [ ] Install daily `infra/mysql/backup.sh` cron job on server (30-day retention, AES-256 `gpg`).
- [ ] Test one full restore on the staging server (`infra/mysql/restore.sh`).

## 5. Payments, GST, and notifications
- [ ] Switch `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` from test mode to live keys.
- [ ] Register live Razorpay webhook URL (`https://backdropimperia.com/api/v1/webhooks/razorpay`) and confirm signature verification + idempotency.
- [ ] Verify seller legal name, address, state, and GSTIN (`SELLER_*`) produce accurate CGST/SGST (Gujarat) and IGST (inter-state) PDF invoices.
- [ ] Configure SMTP (`SMTP_*`), `OWNER_EMAIL`, and `OWNER_WHATSAPP_NUMBER`; test all 3 enquiry forms (studio, custom size, contact).
- [ ] Create real owner admin account with strong Argon2id password + TOTP 2FA (`api/scripts/create_admin.py`) and remove any test/E2E admin accounts.

## 6. SEO, marketing, and consent
- [x] `sitemap.xml`, `robots.txt`, `llms.txt`, `/guides/feed.xml`, `/feeds/google-merchant.xml`, `/feeds/meta-catalog.xml` implemented.
- [x] Consent banner verified to block GA4, Meta Pixel, Google Ads, and Clarity tags until accepted.
- [ ] Set real `NEXT_PUBLIC_GA4_MEASUREMENT_ID`, `GA4_API_SECRET`, `NEXT_PUBLIC_META_PIXEL_ID`, `META_CAPI_TOKEN`, `NEXT_PUBLIC_GOOGLE_ADS_ID`, `NEXT_PUBLIC_CLARITY_ID`.
- [ ] Allow marketing `connect-src`/`img-src` origins in [proxy.ts](file:///c:/Users/Apple/Downloads/backdrop-imperia/web/src/proxy.ts) when those IDs are enabled.
- [ ] Verify test events arrive in GA4 DebugView and Meta Test Events with matching `event_id` values.
- [ ] Submit sitemap and XML product feeds to Google Search Console, Google Merchant Center, and Meta Commerce Manager.
- [ ] Run Google Rich Results Test on one live product page and one collection page.
- [ ] Enable daily cron for `python -m app.tasks.review_requests` (5 days post-delivery).

## 7. Automated QA (Step 12)
- [x] `api`: `ruff`, `mypy`, `pytest --cov=app` passing (`41 passed`, `84%` coverage).
- [x] `web`: `eslint`, `tsc --noEmit`, `next build` passing.
- [x] Playwright E2E storefront flow passing (browse, filter, paginate, cart, Razorpay test checkout, order confirmation, GST invoice link).
- [x] Playwright admin 2FA login passing (Argon2id + TOTP).
- [x] `axe` WCAG 2.2 AA scans passing (`11/11` routes, zero serious/critical violations).
- [x] Lighthouse CI mobile assertions passing (`5/5` routes, Performance 96-100, Accessibility 99-100, SEO 100, LCP 613-919 ms, CLS 0).
- [ ] Copy `infra/ci/ci.yml` to `.github/workflows/ci.yml` and confirm first green GitHub Actions run.

## 8. Staging HTTPS & production cutover
- [ ] Provision Linux VPS/server and configure DNS for `staging.backdropimperia.com` and `backdropimperia.com`.
- [ ] Install `systemd` units, Nginx configs, and `certbot` TLS certificates per [DEPLOYMENT.md](file:///c:/Users/Apple/Downloads/backdrop-imperia/docs/DEPLOYMENT.md).
- [ ] Deploy staging (`./infra/scripts/deploy.sh staging`) and verify live HTTPS, security headers, API health, admin 2FA login, and test order.
- [ ] Deploy production (`./infra/scripts/deploy.sh production`) after placeholder check passes.
- [ ] Set up external uptime monitoring on `https://backdropimperia.com/` and `https://backdropimperia.com/api/v1/health`.
