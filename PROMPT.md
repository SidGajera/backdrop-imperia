# MASTER PROMPT (paste into your coding agent, run from the project root)

You are a senior full-stack engineer. Build the Backdrop Imperia e-commerce website in THIS repository, following the folder structure already created. Work in the phases below and stop for my review at the end of each phase. Do not skip phases.

## 0. Rules (strict)
- NO Shopify, NO WordPress, NO page builders. Custom code only.
- Frontend: latest stable Next.js (App Router, TypeScript strict) in /web. Latest stable Tailwind CSS.
- Backend: latest stable Python with FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, in /api.
- Database: latest stable MySQL (8.4 LTS or newer) with utf8mb4. Only metadata and media KEYS/URLs live in MySQL, never files.
- Media (images, videos) is fully SEPARATE from code: /media has its own processing scripts and storage config. Files live outside the code tree in a local folder (`../media-storage`) during local dev, and in S3-compatible object storage (Cloudflare R2 or Backblaze B2) behind a CDN on a separate subdomain (media.backdropimperia.com) in production. /media/originals and /media/derived are gitignored.
- DESIGN: match the screens in /design/screens EXACTLY (layout, spacing, copy structure, colors, type). Tokens are in /design/tokens.md. Read every screen PNG before writing each page.
- IMAGES: use real product photos only, loaded from the media service. Never use AI-drawn, SVG-drawn or illustrated artwork as a photo substitute. SVG is allowed ONLY for icons (use one icon set, e.g. Lucide, inlined or sprite). Until real photos exist, show a neutral grey placeholder block, not generated art.
- No em dashes in any copy. Bracketed placeholders like [YOUR NUMBER] stay in a single config file /web/src/lib/site-config.ts so I fill them once.
- No fake urgency, no fake reviews, no fake stock counts or timers. Ratings and reviews come from the database only.
- Every task ends with: lint, type check, tests passing. Commit small, with clear messages.

## 1. Phase 1: Foundation
1. Initialize /web (create-next-app, TypeScript, ESLint, Tailwind, src dir, App Router). Fonts: Cormorant Garamond (display) and Hanken Grotesk (body) via next/font, self-hosted, display swap.
2. Initialize /api (FastAPI, uv or pip with pinned requirements, ruff, mypy, pytest). Layered structure already in /api/app: routers -> services -> repositories -> models.
3. Native setup (no Docker): Node LTS, Python latest stable, and MySQL 8.4 installed natively. Add scripts/setup.{sh,ps1}, scripts/dev.{sh,ps1}, and docs/LOCAL_SETUP.md. .env.example documents every variable. Never commit real secrets.
4. Alembic baseline migration. Tables: users, products, product_variants (size, price, sku), collections, product_collections, media_assets (key, type, width, height, alt, product_id, sort), customers, addresses, carts, cart_items, orders, order_items, payments, coupons, reviews (verified purchase only), studio_set_enquiries, custom_enquiries, contact_messages, redirects, audit_log. Add indexes on slug, sku, status, created_at.
5. CI in /infra/ci (GitHub Actions): lint, type check, tests, build, dependency audit (npm audit, pip-audit), secret scan.

## 2. Phase 2: Backend API (/api)
- REST under /api/v1 with OpenAPI docs disabled in production.
- Products and collections with filtering (occasion, style, price, size), full text search (MySQL FULLTEXT first), sorting, server-side pagination (page, page_size, total).
- Cart (guest cart by signed cookie, merge on login), checkout, orders, order status, GST-compliant invoice PDF (GSTIN, HSN, CGST/SGST/IGST split, invoice number series).
- Payments: Razorpay (orders, signature verification, webhooks with idempotency keys). Add "confirm on WhatsApp" flow as an enquiry, not a payment.
- Forms: contact, custom size brief, studio set enquiry, each with validation, spam protection (honeypot plus rate limit plus Cloudflare Turnstile), and email plus WhatsApp notification to the owner.
- Admin API: CRUD for products, variants, collections, orders, reviews moderation, redirects, media registration. Admin auth: argon2 password hashing, JWT in httpOnly Secure SameSite=Strict cookie, short access token plus refresh rotation, TOTP 2FA required, role based permissions, audit log for every write.
- Media endpoints: storage adapter with `local` (signed upload endpoint to ../media-storage) and `s3` (presigned upload URLs straight to object storage, never through the API), register the asset, trigger processing, return media URLs.
- Reviews: only customers with a delivered order can post, with moderation.
- Marketing server events: Meta Conversions API and GA4 Measurement Protocol sent from the backend with event_id deduplication against browser events.
- Tests: pytest for every router and service, payment webhook tests, 80 percent coverage minimum.

## 3. Phase 3: Media service (/media)
- Python script or worker (Pillow or pyvips, ffmpeg) that takes originals and produces: AVIF and WebP at widths 320, 640, 960, 1280, 1920; a 20 px blur placeholder; for video, MP4 H.264 (CRF 23, -preset veryfast) plus a poster image and optional HLS.
- Naming: media/{type}/{yyyy}/{mm}/{asset_id}/{variant}.{ext}. Manifests written to /media/manifests and registered in MySQL.
- Strip EXIF GPS data. Validate MIME by content, not extension. Max sizes enforced. Antivirus scan hook (ClamAV) before publishing.
- Serve from CDN with immutable cache headers (1 year) on hashed paths. Document backup and lifecycle rules in /docs/MEDIA.md.

## 4. Phase 4: Frontend (/web)
Build pages in this order, each matching its PNG in /design/screens: Home, Shop (search box, sidebar filters, sort, active filter chips, pagination, empty state), Product, Studio sets, Custom size, Cart, Checkout, Order confirmed, About, Contact, FAQ, Policies, 404, plus the mobile layouts.
- Server Components by default, Client Components only for interaction. Data fetched from the API with typed clients generated from OpenAPI.
- Use next/image with the CDN loader, correct sizes and priority only on the above-the-fold hero. Reserve space to avoid layout shift.
- Accessibility: WCAG 2.2 AA, 44 px touch targets, visible focus, labels on every input, correct heading order, keyboard operable filters and gallery, prefers-reduced-motion respected.
- Performance budget: mobile LCP under 2.5 s, CLS under 0.1, INP under 200 ms, JS per route under 170 KB gzip. Fail the build if Lighthouse CI falls below 90 on performance, SEO and accessibility.

## 5. SEO (build it in, not later)
- Next.js Metadata API: unique title, description, canonical and Open Graph per page. Product title pattern: [Theme] Photography Backdrop for [Occasion], Washable Fabric | Backdrop Imperia.
- sitemap.xml and robots.txt generated from the database. Filtered or sorted URLs get noindex plus canonical to the clean collection URL. Paginated pages are self-canonical.
- JSON-LD: Organization, LocalBusiness (Surat), WebSite with SearchAction, BreadcrumbList, Product with Offer and AggregateRating (only from real verified reviews), FAQPage.
- Clean slugs, 301 redirect table managed in admin, custom 404, trailing slash rule, hreflang en-IN.
- Collections get real intro copy fields editable in admin. Blog or guides section at /guides for buyer questions.
- Image alt text is a required field in admin. Add llms.txt and RSS for guides.

## 6. Security (build it in)
- HTTPS only, HSTS preload, strict Content-Security-Policy with nonces, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, frame-ancestors none, CORS allowlist of exact origins.
- Input validation on every endpoint (Pydantic), parameterized queries only (SQLAlchemy), output encoding, CSRF protection for cookie auth, rate limiting (in-process interface now, single server process only, swappable to Redis later) on login, forms, cart and search, account lockout with backoff.
- Secrets only from environment or a secret manager. No secrets in the repo, logs or client bundle. Pre-commit secret scan.
- Passwords argon2id. PII minimized. Database user for the app has least privilege (no DROP, no GRANT). Daily encrypted MySQL backups, tested restore, 30 day retention, documented in /docs/DEPLOYMENT.md.
- Uploads: presigned, size and type limited, scanned, served from a separate cookieless domain.
- Structured logging without personal data, Sentry for errors, uptime monitoring, dependency updates via Dependabot or Renovate.
- Compliance pages: Privacy (India DPDP Act aware), Terms, Shipping and returns, consent banner that actually blocks marketing tags until accepted.

## 7. Marketing (build it in)
- Consent-aware analytics: GA4, Meta Pixel plus Conversions API, Google Ads tag, Microsoft Clarity. Events: view_item, view_item_list, search, add_to_cart, begin_checkout, add_payment_info, purchase, generate_lead (forms), whatsapp_click. Deduplicate with event_id.
- Product feeds: Google Merchant Center XML and Meta catalog feed generated from the database at /feeds/*.xml.
- UTM and click ID capture (fbclid, gclid) stored on the order for attribution.
- WhatsApp: click-to-chat with a prefilled message including product name, size and URL.
- Email or WhatsApp automations queue: order confirmation, shipped, delivered plus review request after 5 days, abandoned cart reminder after 2 hours (only with consent).
- Studio funnel: Studio sets page captures enquiries to a lead table with status (new, quoted, won, lost) visible in admin.
- Coupons and referral codes, first-order incentive, all configurable in admin.

## 8. Phase 5: QA and launch
- Unit, integration and Playwright end-to-end tests: browse, filter, paginate, add to cart, checkout with Razorpay test mode, order confirmation, admin login with 2FA.
- Run Lighthouse, axe, OWASP ZAP baseline scan, and fix every high issue.
- Deployment (document in /docs/DEPLOYMENT.md): native Linux deployment with systemd services (`web` with Node server, `api` with gunicorn + uvicorn workers) behind Nginx with certbot TLS, native MySQL 8.4 with daily encrypted backups, media on local folder (dev) or object storage plus CDN (prod), staging and production environments, deploy health check and rollback steps.
- Launch checklist in /docs/CHECKLIST.md. Search the final build for any remaining "[YOUR" placeholder and fail if found.

## Output format for every phase
1. What you built (files). 2. How to run and test it. 3. What is left and any decision you need from me. Then wait.
