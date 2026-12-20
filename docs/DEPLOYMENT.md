# Deployment Guide (Native Linux, No Docker)

Backdrop Imperia runs natively on Ubuntu 22.04/24.04 LTS with zero containers:
- **MySQL 8.4** installed natively on the server (or managed MySQL 8.4)
- **API (`/api`)** via `systemd` running `gunicorn` with `uvicorn.workers.UvicornWorker`
- **Web (`/web`)** via `systemd` running the Next.js standalone Node server (`node server.js`; PM2 can be used instead if preferred)
- **Nginx** reverse proxy with TLS via `certbot`, HSTS/security headers, gzip/brotli compression, static asset caching
- **Media** in S3-compatible object storage (Cloudflare R2 or Backblaze B2) behind a cookieless CDN subdomain (`media.backdropimperia.com`)

---

## 1. Environments & server layout

| Environment | Domain | Directory | API Bind | Web Bind | Branch | Systemd Units |
| --- | --- | --- | --- | --- | --- | --- |
| Staging | `staging.backdropimperia.com` | `/srv/backdrop-imperia-staging` | `127.0.0.1:8001` | `127.0.0.1:3001` | `staging` | `backdrop-api-staging`, `backdrop-web-staging` |
| Production | `backdropimperia.com` | `/srv/backdrop-imperia` | `127.0.0.1:8000` | `127.0.0.1:3000` | `main` | `backdrop-api`, `backdrop-web` |

> **Pre-launch security reminder (passwords & secrets):** Do **not** copy your local `.env` to staging or production. Before launch, set fresh, strong, unique values for:
> - MySQL `root` password (local dev currently uses a weak password; never reuse it)
> - MySQL `backdrop_app` password (and a separate migration user for Alembic schema changes)
> - `JWT_SECRET`, `JWT_REFRESH_SECRET`, and `MEDIA_SIGNING_SECRET`
> - `BACKUP_PASSPHRASE` (stored separately in `/etc/backdrop-backup.env`, `chmod 600`)
> - `S3_ACCESS_KEY` / `S3_SECRET_KEY`, `RAZORPAY_*`, `SMTP_PASSWORD`, `TURNSTILE_SECRET_KEY`, `GA4_API_SECRET`, `META_CAPI_TOKEN`, and `SENTRY_DSN`

Create the unprivileged system user and directories:
```bash
sudo useradd --system --create-home --shell /bin/bash backdrop
sudo mkdir -p /srv/backdrop-imperia /srv/backdrop-imperia-staging /var/backups/backdrop-mysql
sudo chown -R backdrop:backdrop /srv/backdrop-imperia /srv/backdrop-imperia-staging
```

Clone the repository into each directory, copy `.env.example` to `.env`, set `chmod 600 .env`, and configure:
- `APP_ENV=production` (disables `/docs`, `/redoc`, `/openapi.json`, forces `Secure` cookies and HSTS)
- `SITE_URL=https://backdropimperia.com` (or `https://staging.backdropimperia.com` on staging)
- `API_URL=http://127.0.0.1:8000` (internal SSR base URL; `8001` on staging)
- `NEXT_PUBLIC_API_URL=https://backdropimperia.com` (public API URL via Nginx; `https://staging.backdropimperia.com` on staging)
- `CORS_ORIGINS=https://backdropimperia.com` (exact origin allowlist)
- `MEDIA_STORAGE_DRIVER=s3`
- `MEDIA_CDN_URL=https://media.backdropimperia.com`
- `S3_ENDPOINT`, `S3_REGION=auto`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`

---

## 2. Native MySQL 8.4 setup & least-privilege user

Install MySQL 8.4 natively, run `sudo mysql_secure_installation`, and create separate databases for production (`backdrop`) and staging (`backdrop_staging`):
```sql
CREATE DATABASE backdrop CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE backdrop_staging CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Runtime app user (no DROP, no GRANT, no ALTER)
CREATE USER 'backdrop_app'@'127.0.0.1' IDENTIFIED BY 'CHANGE_TO_STRONG_RANDOM_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON backdrop.* TO 'backdrop_app'@'127.0.0.1';

CREATE USER 'backdrop_staging_app'@'127.0.0.1' IDENTIFIED BY 'CHANGE_TO_DIFFERENT_STRONG_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON backdrop_staging.* TO 'backdrop_staging_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```
Use a dedicated migration credential (for example `backdrop_migrator` with DDL privileges on that database) when running `alembic upgrade head`, not the runtime user.

---

## 3. Media storage (S3-compatible + CDN at `media.backdropimperia.com`)

1. Create a bucket in Cloudflare R2 or Backblaze B2 (for example `backdrop-media`).
2. Attach custom domain `media.backdropimperia.com` with HTTPS enabled and **no cookies** set on the subdomain.
3. Configure bucket CORS to allow `PUT` and `GET` from `https://backdropimperia.com` and `https://staging.backdropimperia.com` for presigned uploads.
4. Set immutable cache headers on derived objects (`Cache-Control: public, max-age=31536000, immutable`). Keys follow `media/{type}/{yyyy}/{mm}/{asset_id}/{variant}.{ext}` so cache invalidation is unnecessary.
5. Enable bucket versioning or lifecycle backup rules as documented in [MEDIA.md](file:///c:/Users/Apple/Downloads/backdrop-imperia/docs/MEDIA.md).

---

## 4. Install systemd services

Production:
```bash
sudo cp infra/systemd/backdrop-api.service /etc/systemd/system/
sudo cp infra/systemd/backdrop-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now backdrop-api backdrop-web
sudo systemctl status backdrop-api backdrop-web
```

Staging:
```bash
sudo cp infra/systemd/backdrop-api-staging.service /etc/systemd/system/
sudo cp infra/systemd/backdrop-web-staging.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now backdrop-api-staging backdrop-web-staging
sudo systemctl status backdrop-api-staging backdrop-web-staging
```

Optional PM2 alternative for `/web` (if preferred over `systemd`):
```bash
cd /srv/backdrop-imperia/web/.next/standalone
PORT=3000 HOSTNAME=127.0.0.1 pm2 start server.js --name backdrop-web
pm2 save && pm2 startup
```

> **Single-process limitation:** Rate limiting (`api/app/core/rate_limit.py`) and caching (`api/app/core/cache.py`) currently use in-process memory backends behind Protocol interfaces. With `--workers 2`, each gunicorn worker keeps its own counters and cache entries. Set `--workers 1` if strict global rate limits are required before plugging in Redis.

---

## 5. Nginx & TLS (certbot)

```bash
sudo apt-get install -y nginx certbot python3-certbot-nginx

# Production
sudo cp infra/nginx/backdrop-imperia.conf /etc/nginx/sites-available/backdrop-imperia
sudo ln -s /etc/nginx/sites-available/backdrop-imperia /etc/nginx/sites-enabled/

# Staging
sudo cp infra/nginx/backdrop-imperia-staging.conf /etc/nginx/sites-available/backdrop-imperia-staging
sudo ln -s /etc/nginx/sites-available/backdrop-imperia-staging /etc/nginx/sites-enabled/

sudo nginx -t
sudo systemctl reload nginx

# Issue TLS certificates
sudo certbot --nginx -d backdropimperia.com -d www.backdropimperia.com
sudo certbot --nginx -d staging.backdropimperia.com
```

Verify automatic renewal: `sudo certbot renew --dry-run`.

Notes:
- Staging sets `X-Robots-Tag: noindex, nofollow` and includes optional HTTP Basic Auth lines.
- Static hashed assets under `/_next/static/` serve with `Cache-Control: public, max-age=31536000, immutable` and repeat required security headers.
- Brotli directives are included commented out; uncomment after installing `libnginx-mod-http-brotli-filter` if desired.

---

## 6. Deploy, health check, and rollback

```bash
chmod +x infra/scripts/deploy.sh

# Deploy staging (warns if [YOUR placeholders remain)
./infra/scripts/deploy.sh staging

# Deploy production (blocks deploy if any [YOUR placeholder remains)
./infra/scripts/deploy.sh production
```

`deploy.sh` performs:
1. Fast-forward pull of the target branch (`staging` or `main`).
2. Placeholder gate (`npm run check:placeholders`, blocking on production).
3. Secret scan (`scripts/secret_scan.py`).
4. API dependency install and `alembic upgrade head`.
5. Web `npm ci`, `npm run build`, and `npm run prepare:standalone`.
6. Service restart (`backdrop-api` + `backdrop-web`, or staging equivalents).
7. Health check polling on `/api/v1/health` and `/`.
8. Automatic rollback to `PREV_COMMIT`, rebuild, and restart if any step fails.

---

## 7. Daily encrypted MySQL backups & scheduled jobs

Store backup MySQL credentials in `/root/.my.cnf` (`chmod 600`) and `BACKUP_PASSPHRASE` in `/etc/backdrop-backup.env` (`chmod 600`).

Add cron jobs (`sudo crontab -e`):
```cron
# Daily AES-256 encrypted MySQL backup with 30-day retention
15 2 * * * . /etc/backdrop-backup.env && /srv/backdrop-imperia/infra/mysql/backup.sh >> /var/log/backdrop-backup.log 2>&1

# Daily review request automation (orders delivered >= 5 days ago with consent)
0 10 * * * cd /srv/backdrop-imperia/api && /srv/backdrop-imperia/api/.venv/bin/python -m app.tasks.review_requests >> /var/log/backdrop-reviews.log 2>&1
```

Test restore monthly into a separate database:
```bash
. /etc/backdrop-backup.env
MYSQL_DATABASE=backdrop_restore_test /srv/backdrop-imperia/infra/mysql/restore.sh /var/backups/backdrop-mysql/<file>.sql.gz.gpg
```

---

## 8. Release build check & CI

Copy or symlink `infra/ci/ci.yml` to `.github/workflows/ci.yml`.
- Every PR runs `ruff`, `mypy`, `pytest` (80% coverage minimum), `pip-audit`, `eslint`, `tsc`, `next build`, `npm audit`, `scripts/secret_scan.py`, Playwright E2E + axe WCAG 2.2 AA scans, and Lighthouse CI (failing below 90 on Performance, Accessibility, SEO, LCP > 2.5 s, or CLS > 0.1).
- On `main`, CI also runs `npm run check:placeholders`, which fails the build if any `[YOUR` placeholder remains in `web/src` or `web/public`.
- Local release build command: `cd web && npm run build:release`.
