# PROMPT.md: Backdrop Imperia master build instructions

Give this file to your coding agent. It contains the permanent rules (Part 1) and every build step as a paste-ready prompt (Part 2). Work one step at a time. After each step: run tests, review in the browser against the design PNG, commit, then continue.

---

# PART 1: PERMANENT RULES

## 1.1 Stack (strict)
- NO Shopify, NO WordPress, NO page builders, NO Docker, NO Redis or MinIO for now. Native setup only.
- Frontend: latest stable Next.js (App Router, TypeScript strict) in /web, latest stable Tailwind CSS.
- Backend: latest stable Python with FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2 in /api.
- Database: MySQL 8.4 LTS or newer, InnoDB, utf8mb4. Tests run against real MySQL, not SQLite.
- Media (images, videos) is separate from code. Real files live on the server (or S3 compatible storage later) outside the code tree. MySQL stores only RELATIVE storage keys, never full URLs and never file bytes.
- Storage adapter with two drivers chosen by env var: "local" (folder outside the code tree, default ../media-storage) and "s3" (any S3 compatible store).

## 1.2 Design
- Match design/screens/*.png EXACTLY (layout, spacing, type, color, copy structure). Tokens are in design/tokens.md.
- Logo files are in web/public/brand. Header uses logo-horizontal.png, dark footer uses logo-horizontal-light.png, favicons and OG image are there too.
- Real product photos only. Never use AI-drawn or SVG-drawn art as a photo. SVG is for icons only (lucide-react). Show a neutral grey block when a photo is missing.

## 1.3 Content and ethics
- No fake urgency, fake reviews, fake ratings, fake stock counts or fake timers. Reviews and ratings come only from verified purchases in the database.
- No em dashes in any website copy. Brand name in text is "Backdrop Imperia".
- Every [YOUR ...] placeholder lives in web/src/lib/site-config.ts only. The production build fails if any remain.

## 1.4 Single source of truth for URLs and APIs
- API: only api/app/core/config.py reads URL environment variables: SITE_URL, API_PUBLIC_URL, API_INTERNAL_URL, MEDIA_BASE_URL, ADMIN_URL, CORS_ORIGINS (derived from SITE_URL and ADMIN_URL, no wildcards). Validate at startup. In production, refuse to boot if any URL is missing, not https, or points to localhost.
- Web: only web/src/lib/env.ts (zod validated) reads NEXT_PUBLIC_SITE_URL, NEXT_PUBLIC_MEDIA_BASE_URL, NEXT_PUBLIC_API_URL, plus server only API_INTERNAL_URL. Build fails if invalid.
- All page routes live in web/src/lib/routes.ts and all API endpoints in web/src/lib/api-routes.ts as typed constants. All fetches use the single api-client.
- DEDICATED URL FILES: exactly two files are allowed to build URLs. API: api/app/core/urls.py with media_url(storage_key), site_url(path), api_url(path), admin_url(path), all reading base values only from config.py. Web: web/src/lib/urls.ts with the same functions, reading only from env.ts. Every other file (components, routers, services, emails, feeds, sitemap, JSON-LD, invoices) must call these functions. Never concatenate a base URL anywhere else. The CI hardcoded URL check also fails on any string concatenation of the base URL variables outside these two files.
- Separate env files per environment: .env.development, .env.staging, .env.production (.env.example documents all). Changing local to live must need only env changes.
- CI check fails if "http://", "https://", "localhost", "127.0.0.1" or "backdropimperia.com" appears in source outside config, tests and the docs allowlist.
- No secret may use a NEXT_PUBLIC_ prefix (check names containing SECRET, KEY, TOKEN, PASSWORD). Redirect and callback URLs are validated against an allowlist built from config.

## 1.5 Media rules
- media_assets stores a relative storage_key such as images/2026/12/<public_id>/original.jpg. A single helper builds URLs: media_url(key) = MEDIA_BASE_URL + "/" + key, in the API and in the web image loader. Changing MEDIA_BASE_URL (local, live domain, CDN) updates every image without touching the database.
- Never store Shopify CDN URLs. Import by downloading files to your own storage, because Shopify links die when the Shopify plan ends.
- EVERY stored file has its own database row with its own relative storage_key: originals, each image variant (every width and format), blur placeholders, video files, video posters, and generated documents such as invoice PDFs. No file may exist on disk without a row, and no row without a file.
- storage_key rules: lowercase, only a-z 0-9 - _ . and /, no spaces, no "..", no leading slash, max 255 chars, validated on write. Keys never contain a domain, protocol or port.
- Row fields per file: id, public_id (ULID), storage_key (unique), kind, mime, bytes, width, height, checksum_sha256, status, created_at.
- scripts/verify_media reconciles database against disk: reports rows with missing files, files with no row, checksum mismatches. Run it in CI on staging and after every import or deploy. Document in docs/MEDIA.md.
- Image tags always load from the built URL: <img src> uses media_url(storage_key), served by the media server (Nginx or the dev server) from MEDIA_ROOT.
- Variants (avif, webp widths 320, 640, 960, 1280, 1920, blur placeholder, video mp4 and poster) are generated by the media pipeline. Strip EXIF GPS, validate MIME by content, enforce size limits, scan uploads with ClamAV when available.
- Originals and derived files are never committed to git. Keep a second backup copy of originals elsewhere.

## 1.6 Database standards (built for growth)
- BIGINT UNSIGNED auto increment primary keys plus a public_id ULID (unique) for anything shown in URLs or APIs. Never expose auto increment ids.
- Money as integer paise. Status as small ENUM or lookup table. Occasion and style as lookup tables with foreign keys, not free text.
- Every foreign key declared and indexed. Composite indexes for real query patterns, for example products (status, collection_id, created_at), orders (customer_id, created_at), orders (status, created_at), order_items (order_id), media_variants (asset_id). Unique indexes on slug, sku, public_id, media checksum.
- Never SELECT *. No N+1 queries. Keyset pagination for large lists (orders, audit log, admin tables). Offset pagination only for shop pages with a depth cap.
- Denormalized counters for hot reads (review_count, rating_average, order_count) updated by background task.
- Append only high volume tables (audit_log, analytics_events, notifications) with created_at index, retention or archive job, and a plan for monthly partitions.
- FULLTEXT search tested on real MySQL. Cache hot reads with short TTL and invalidate on admin changes.
- All timestamps in UTC. Soft delete only where needed. Alembic migrations, reversible.
- scripts/explain_queries runs the 15 key queries on a seeded database of 50,000 products and 500,000 orders and fails on any full table scan or any query over 50 ms. Slow query log (200 ms) in staging. Document in docs/DATABASE.md with a Mermaid ER diagram.

## 1.7 SEO (built in)
- Metadata API per page with unique title, description, canonical, Open Graph. Product title pattern: [Theme] Photography Backdrop for [Occasion], Washable Fabric | Backdrop Imperia.
- sitemap.xml and robots.txt generated from the database. Filtered and sorted URLs are noindex with canonical to the clean collection URL. Paginated pages are self canonical.
- JSON-LD: Organization, LocalBusiness (Surat), WebSite with SearchAction, BreadcrumbList, Product with Offer, AggregateRating only from verified reviews, FAQPage.
- Clean slugs, redirect table in admin, custom 404, hreflang en-IN, collection intro copy fields, /guides section, llms.txt, RSS.
- Alt text required for every image in admin. Shop, collection, product and home pages cached with revalidation (ISR) and on demand revalidation on admin change, not rendered on every request.

## 1.8 Security (built in)
- HTTPS only, HSTS, strict CSP with nonces, security headers, CORS allowlist of exact origins, CSRF protection for cookie auth.
- Pydantic validation on every endpoint, parameterized queries only, rate limiting on login, forms, cart and search (in process behind an interface so Redis can be added later), lockout with backoff.
- Admin: argon2id passwords, TOTP 2FA required, JWT in httpOnly Secure SameSite=Strict cookie with refresh rotation, role permissions, audit log on every write.
- Secrets only from environment or a secret manager, never in the repo, logs or client bundle. Pre commit secret scan. Least privilege MySQL app user.
- Daily encrypted MySQL backups with a tested restore, 30 day retention. Sentry, uptime monitoring, dependency audits (npm audit, pip-audit) in CI.
- Privacy, Terms and Shipping and returns pages (lawyer reviewed), DPDP Act aware consent banner that blocks marketing tags until accepted.
- Remove dev only routes (such as /media-test) from production builds. The Razorpay test simulator must stay disabled in production.

## 1.9 Marketing (built in)
- Consent aware analytics: GA4, Meta Pixel plus Conversions API, Google Ads tag, Microsoft Clarity. Events: view_item, view_item_list, search, add_to_cart, begin_checkout, add_payment_info, purchase, generate_lead, whatsapp_click, with event_id deduplication.
- Google Merchant and Meta catalog XML feeds from the database. Capture UTM, fbclid, gclid and save on the order.
- WhatsApp click to chat with a prefilled message (product, size, URL).
- Review request 5 days after delivery. Abandoned cart reminder after 2 hours, only with consent.
- Studio funnel: enquiries saved as leads with status (new, quoted, won, lost) in admin. Coupons and first order incentive configurable in admin.

## 1.10 Quality bar
- Mobile LCP under 2.5 s, CLS under 0.1, INP under 200 ms, JS per route under 170 KB gzip. Lighthouse CI fails below 90 for performance, SEO and accessibility.
- WCAG 2.2 AA, 44 px touch targets, keyboard operable filters and gallery, reduced motion respected.
- Every step ends with lint, type check and tests passing, docs updated (section 1.13), and a short report: files changed, how to run, what is left. Commit small with clear messages.

## 1.11 User friendly standards (UX)
- Conflict rules between security and ease of use: no visible captcha anywhere in browsing or checkout (invisible Cloudflare Turnstile plus honeypot plus rate limits only, on forms). Guest checkout is the default, an account is optional after purchase. Mandatory 2FA applies to admin users only, never to shoppers. Rate limit messages must say how long to wait.
- Navigation: max 2 clicks from home to any product. Visible search on every page with suggestions. Breadcrumbs on shop, collection and product pages.
- Shop: filters open in a bottom sheet on mobile, show result counts, keep selections in the URL, and keep scroll position when the back button is used. Always show active filters as removable chips and a clear all action.
- Product page: large zoomable gallery, size selector with a size guide, price shown with taxes clearly stated, delivery estimate by PIN code, sticky Add to bag and WhatsApp buttons on mobile, real review summary only when real reviews exist.
- Cart and checkout: one page checkout, UPI first (India), address autofill and PIN code lookup, inline validation with plain language error messages next to the field, never lose entered data on error, clear order summary, total with GST before payment, a visible way to ask on WhatsApp.
- Feedback states everywhere: loading skeletons (no layout shift), empty states with a next action, friendly error pages with a way back, success confirmations, disabled buttons while submitting to prevent double orders.
- Content: short plain language, no jargon, readable sizes (body 16 px minimum), strong contrast, scannable layouts. Tap targets 44 px minimum.
- Language ready: structure copy for i18n so Gujarati and Hindi can be added later without rewriting components. English (en-IN) first.
- Floating WhatsApp button must not cover the cart button, consent banner or form fields.

## 1.12 Website standards
- Semantic HTML5 landmarks (header, nav, main, footer), one h1 per page, valid heading order, ARIA only where native HTML cannot do the job. Pages must pass W3C validation and axe with no serious issues.
- Browser support: last 2 versions of Chrome, Safari, Firefox, Edge, plus Android Chrome and iOS Safari. Test at 320 px width upward.
- Core content (products, prices, text) is server rendered so it works for crawlers and slow phones. Progressive enhancement for filters and gallery.
- HTTP: gzip or brotli, long cache for hashed assets, correct cache headers for HTML, HTTP/2 or 3, custom 404 and 500 pages, correct status codes (410 for removed products with a redirect to the collection when sensible).
- India e-commerce compliance: display seller legal name, address, GSTIN, contact and the name and contact of a grievance officer, clear return and refund policy before checkout, price inclusive of tax, no dark patterns (no pre ticked add ons, no fake countdowns, no hidden fees), invoice with GST details, DPDP Act aware privacy notice and consent.
- Observability: structured logs without personal data, error tracking with release tags, uptime checks, a status check endpoint, and an alert when checkout or payment webhooks fail.
- Print friendly invoice page. Email and WhatsApp templates in plain language with order details and support contact.

## 1.13 Documentation rule (keep files current)
- Every step and every change request must update, in the same commit: README.md (what changed, how to run), the Change log at the bottom of PROMPT.md (date, what, why), the relevant docs/ file, and .env.example when variables change.
- A step is not done until those files are updated. List the updated docs in the step report.
- If a rule in Part 1 conflicts with new instructions, the newest instruction wins and Part 1 is edited to match, with a change log entry.

---

# PART 2: STEP PROMPTS (paste one at a time)

## Start of every new agent session
```
Read PROMPT.md, README.md, design/tokens.md, docs/ARCHITECTURE.md, docs/LOCAL_SETUP.md and look at design/screens and design/brand. Follow Part 1 rules strictly. Confirm in 5 lines what is already built, then wait for my step.
```

## Step 1: Frontend scaffold
```
STEP 1. In /web, Next.js latest stable (App Router, TypeScript strict, Tailwind, ESLint, src dir). next/font for Cormorant Garamond and Hanken Grotesk. Tailwind theme from design/tokens.md. Logo component using /public/brand files. site-config.ts holds every [YOUR ...] placeholder. Header, Footer, announcement bar, root layout with metadata and icons, shared UI components (Button, Input, Badge, Eyebrow, Container). lucide-react for icons only. Done when lint, typecheck and build pass.
```

## Step 2: Backend scaffold (native MySQL, no Docker)
```
STEP 2. In /api, latest stable Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, pytest, ruff, mypy. No Docker. Models and first migration for users, products, product_variants, collections, product_collections, media_assets, customers, addresses, carts, cart_items, orders, order_items, payments, coupons, reviews, studio_set_enquiries, custom_enquiries, contact_messages, redirects, audit_log with indexes. /api/v1/health. scripts/setup and scripts/dev for Windows and Unix. Done when migrations apply on local MySQL, health returns OK, pytest passes.
```

## Step 3: Media pipeline
```
STEP 3. Storage adapter in /api with "local" and "s3" drivers (env var). /media/processing: Python tool that reads media/originals and writes AVIF and WebP at 320, 640, 960, 1280, 1920, a blur placeholder, and for video an H.264 MP4 (CRF 23, preset veryfast) plus poster. Strip EXIF GPS, validate MIME by content, enforce size limits. Keys: images/{yyyy}/{mm}/{public_id}/{variant}.{ext}. Register assets in MySQL as RELATIVE keys only. Signed upload endpoints. next/image loader using the media base URL helper. Document in docs/MEDIA.md. Done when one dropped photo appears in all sizes on a test page.
```

## Step 4: Catalog API and seed
```
STEP 4. Products, variants (sizes 5x7, 6x8, 8x8, 8x10 with prices), collections (Newborn, Birthday, Maternity, Festival), filters (occasion, style, price, size), MySQL FULLTEXT search, sorting, server side pagination with totals. Seed 12 sample products with neutral placeholder media. Generate a typed OpenAPI client for /web. Done when pytest on real MySQL covers list, filter, search, pagination and detail.
```

## Step 5: Home and Shop pages
```
STEP 5. Build Home and Shop matching design/screens/Home.png, Shop.png and Homepage mobile.png exactly. Shop: search, sidebar filters (Occasion, Style, Price, Size), sort, active filter chips, 6 per page pagination in the URL, empty state. Server Components with data from the API, Client Components only for filters. Filtered URLs noindex. Cached with revalidation. Done when pages match the screens at 1360 and 390 widths and Lighthouse mobile performance is 90 or higher.
```

## Step 6: Product, cart, checkout, payments, orders
```
STEP 6. Product, Cart, Checkout and Order confirmed pages matching design/screens. Guest cart with signed cookie, checkout, orders, Razorpay order creation, signature verification, webhook with idempotency, GST invoice PDF (GSTIN, HSN, CGST/SGST/IGST), order status. "Confirm on WhatsApp" as an enquiry, not a payment. Razorpay test mode. Done when a test order completes end to end, the webhook marks it paid, the invoice downloads, tests cover the flow.
```

## Step 7: Info pages and forms
```
STEP 7. Studio sets, Custom size, About, Contact, FAQ, Policies and 404 matching design/screens. Forms (contact, custom brief, studio enquiry) validate with Pydantic, use honeypot, rate limit and Cloudflare Turnstile, save to MySQL, notify the owner by email and WhatsApp link. Policy content from one editable source. Done when every form submits, saves and notifies.
```

## Step 8: Admin panel with 2FA
```
STEP 8. /admin with argon2 login and TOTP 2FA, httpOnly Secure SameSite=Strict cookie with refresh rotation, role permissions, audit log on every write. Screens: products and variants, collections, media upload with required alt text, orders with status changes, enquiries (new, quoted, won, lost), review moderation, redirects. Done when I can add a product with photos, see it live on the shop, and change an order status, all logged.
```

## Step 9: SEO
```
STEP 9. Implement section 1.7: Metadata API, sitemap and robots from the database, canonical rules, JSON-LD (Organization, LocalBusiness Surat, WebSite SearchAction, BreadcrumbList, Product, FAQPage, AggregateRating only from verified reviews), redirects, hreflang en-IN, collection intro fields, /guides. Done when Google's Rich Results Test passes on a product and a collection page.
```

## Step 10: Security hardening
```
STEP 10. Implement section 1.8: HSTS, CSP with nonces, headers, CORS allowlist, rate limiting behind an interface, CSRF, least privilege MySQL user, secret scanning, Sentry, dependency audits in CI, encrypted daily backups with a tested restore, ClamAV hook. docs/SECURITY.md. Done when header checks pass, OWASP ZAP baseline shows no high findings, and a restore has been tested.
```

## Step 11: Marketing and consent
```
STEP 11. Implement section 1.9: consent banner blocking marketing tags until accepted, GA4, Meta Pixel plus Conversions API, Google Ads tag, Clarity, the full event list with event_id deduplication, UTM and click IDs on orders, Merchant and Meta feeds, review request automation. Done when events appear in GA4 DebugView and Meta Test Events with matching event_ids and no tag fires before consent.
```

## Step 12: Tests, performance, accessibility
```
STEP 12. Playwright end to end tests (browse, filter, paginate, add to cart, checkout in Razorpay test mode, confirmation, admin login with 2FA), axe checks, Lighthouse CI failing below 90. Fix every failure. Done when the full suite and CI pass, mobile LCP under 2.5 s, CLS under 0.1.
```

## Step 13: Deployment and launch (no Docker)
```
STEP 13. docs/DEPLOYMENT.md and infra files: systemd services (api with gunicorn plus uvicorn workers, web with node or pm2), nginx with certbot TLS, security headers and caching, staging and production environments, native MySQL with daily encrypted backups, media served from the media base URL, deploy script with health check and rollback. docs/CHECKLIST.md. Build fails if any "[YOUR" placeholder remains. Done when staging is live over HTTPS and the checklist is complete.
```

## Step 14: Single source URLs, media URLs, database standards
```
STEP 14. Implement sections 1.4, 1.5 and 1.6 completely. (A) Central URL and API configuration: config.py, env.ts, routes.ts, api-routes.ts, per environment env files, startup validation, CI check for hardcoded URLs and for secrets in NEXT_PUBLIC. (B) Media: media_assets plus media_variants plus product_media, plus a row for every file (originals, every variant, posters, videos, PDFs), relative storage_key validated by rule, checksum, the two dedicated URL files (api/app/core/urls.py and web/src/lib/urls.ts) as the only place URLs are built, scripts/verify_media, files stored outside the code tree. Write media/processing/import_shopify.py that reads https://backdropimperia.com/products.json (all pages), downloads each image to MEDIA_ROOT, runs the pipeline, computes checksum, de-duplicates, creates the product (title, handle as slug, price, collection from the code prefix: XM=Christmas, KD or KB=Kids, BL or BA=Balloon, BD or BN=Birthday, LX=Luxury, BH=Boho, CT=Curtain, VT=Vintage, WG=Wings, TX=Texture, MT=Maternity, JM=Janmashtami) and links media. Resumable, rate limited, idempotent, logs failures, never stores a Shopify CDN URL. (C) MySQL standards: public_id ULIDs, lookup tables for occasion and style, composite indexes, keyset pagination, denormalized counters, retention for append only tables, FULLTEXT on real MySQL, reversible Alembic migrations with data migration, scripts/explain_queries on 50,000 products and 500,000 orders failing on full scans or over 50 ms, slow query log config, docs/DATABASE.md with Mermaid ER diagram. Tests run on real MySQL 8.4. Deliver changed files, the migration, explain results, hardcoded URL check results and exact test output.
```

## Audit fixes prompt (after any "all done" claim)
```
AUDIT FIXES. 1) Run the API test suite against real MySQL 8.4 and make every test pass, including FULLTEXT search. 2) Cache shop, collection, product, home and policy pages with revalidation and on demand revalidation. 3) Remove /media-test and any dev only pages from production. 4) Compare every page to design/screens at 1360 and 390 widths with Playwright screenshots, list differences, fix them. 5) Report exact command output for tests, lint, typecheck and build.
```

## If a step drifts from the design
```
This does not match design/screens/<NAME>.png. List every difference (layout, spacing, type, color, copy), then fix all of them before moving on.
```

## Final review prompt (UX, security, standards)
```
FINAL REVIEW. Audit the whole project against PROMPT.md sections 1.7 to 1.13. For each section list: passed, failed, or not verified, with evidence (command output, screenshots, file paths). Include: usability walk through of browse, filter, product, cart, guest checkout and order confirmation on a 390 px phone and a desktop; axe and Lighthouse results; security headers and OWASP ZAP baseline; hardcoded URL check; MySQL explain results; compliance checklist for India (seller details, grievance officer, GST invoice, consent). Fix every failure, then update README.md and the Change log.
```

---

# CHANGE LOG
- 2026-12-20: Implemented `stored_files` table (Alembic `0003_stored_files_and_key_rules`), `api/app/core/storage_keys.py`, dedicated `api/app/core/urls.py` & `web/src/lib/urls.ts`, `scripts/verify_media`, `infra/nginx/media-server.conf`, enhanced hardcoded-URL/concatenation CI check, and `MediaImage` missing-file fallback.
- 2026-12-20: Every stored file gets a database row with a relative storage_key; two dedicated URL files (api urls.py, web urls.ts) are the only place URLs are built; added scripts/verify_media reconciliation.
- 2026-12-20: Added sections 1.11 (user friendly UX standards, security versus usability rules), 1.12 (website standards, India e-commerce compliance, observability), 1.13 (documentation rule), and the final review prompt.
- 2026-12-20: Added Step 14, single source for URLs and APIs, relative media paths, MySQL growth standards, Shopify import.
- 2026-12-20: Removed Docker, Redis and MinIO. Native setup, storage adapter (local or s3).
- 2026-12-20: Added audit fixes prompt (tests on real MySQL, page caching, remove dev routes, design comparison).
- 2026-12-20: Initial master prompt with 13 steps.