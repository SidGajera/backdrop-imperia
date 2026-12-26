# PROMPT.md: Backdrop Imperia master build instructions

Give this file to your coding agent. It contains the permanent rules (Part 1) and every build step as a paste-ready prompt (Part 2). Work one step at a time. After each step: run tests, review in the browser against the design PNG, commit, then continue.

---

# PART 1: PERMANENT RULES

## 1.1 Stack (strict)
- NO Shopify, NO WordPress, NO page builders, NO Docker, NO Redis or MinIO for now. Native setup only.
- Frontend: latest stable Next.js (App Router, TypeScript strict) in /web, latest stable Tailwind CSS.
- Backend: latest stable Python with FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2 in /api.
- Database: MySQL 8.4 LTS or newer, InnoDB, utf8mb4. Tests run against real MySQL, not SQLite.
- Media (images, videos, documents) is separate from code. All media lives in the single /media folder at the project root (git ignored, details in 1.15), served separately from the app. MySQL stores only RELATIVE storage keys, never full URLs and never file bytes.
- Storage adapter with two drivers chosen by env var: "local" (the single /media folder, MEDIA_ROOT default ./media relative to the project root) and "s3" (any S3 compatible store).

## 1.2 Design
- Match design/screens/*.png EXACTLY (layout, spacing, type, color, copy structure). Tokens are in design/tokens.md.
- Logo files are in web/public/brand. Header uses logo-horizontal.png, dark footer uses logo-horizontal-light.png, favicons and OG image are there too.
- Real product photos only. Never use AI-drawn or SVG-drawn art as a photo. SVG is for icons only (crafted icon system in 1.20, lucide-react only for small UI controls). A missing photo is never shown to customers: the product is hidden until it has a photo (see 1.16). A neutral block is allowed only in admin and development.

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
- media_assets stores a relative storage_key such as products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/original/cute-teddy-kids-boho-backdrop-01-original.jpg. A single helper builds URLs: media_url(key) = MEDIA_BASE_URL + "/" + key, in the API and in the web image loader. Changing MEDIA_BASE_URL (local, live domain, CDN) updates every image without touching the database.
- Never store Shopify CDN URLs. Import by downloading files to your own storage, because Shopify links die when the Shopify plan ends.
- EVERY stored file has its own database row with its own relative storage_key: originals, the main and thumb image files (1.23), preview JPEGs, video files, video posters, and generated documents such as invoice PDFs. No file may exist on disk without a row, and no row without a file.
- storage_key rules: lowercase, only a-z 0-9 - _ . and /, no spaces, no "..", no leading slash, max 255 chars, validated on write. Keys never contain a domain, protocol or port.
- Row fields per file: id, public_id (ULID), storage_key (unique), kind, mime, bytes, width, height, checksum_sha256, status, created_at.
- scripts/verify_media reconciles database against disk: reports rows with missing files, files with no row, checksum mismatches. Run it in CI on staging and after every import or deploy. Document in docs/MEDIA.md.
- Image tags always load from the built URL: <img src> uses media_url(storage_key), served by the media server (Nginx or the dev server) from MEDIA_ROOT.
- Delivered files per photo (see 1.23): one main WebP and one thumb WebP only. Generated by the media pipeline. Strip EXIF GPS, validate MIME by content, enforce size limits, scan uploads with ClamAV when available.
- Originals and derived files are never committed to git. Keep a second backup copy of originals elsewhere.

## 1.6 Database standards (built for growth)
- BIGINT UNSIGNED auto increment primary keys plus a public_id ULID (unique) for anything shown in URLs or APIs. Never expose auto increment ids.
- Money as integer paise. Status as small ENUM or lookup table. Occasion and style as lookup tables with foreign keys, not free text.
- Every foreign key declared and indexed. Composite indexes for real query patterns, for example products (status, collection_id, created_at), orders (customer_id, created_at), orders (status, created_at), order_items (order_id), product_media (product_id, sort_order), media_assets (product_id, kind). Unique indexes on slug, sku, public_id, media checksum.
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

## 1.14 Runtime verification rule (nothing is "done" until it runs in a browser)
- A step is not complete until the site is started (MySQL, API, media server, web) and the automated site crawl passes: every route and every product, collection and guide link returns 200 (or the intended redirect), with zero console errors, zero failed network requests, zero broken images (naturalWidth above 0) and the logo visible on every page.
- The dev script (scripts/dev) must start every dependency including the media server, and fail loudly with a clear message if MySQL, the API or the media server is unreachable.
- Every route segment has a loading state (loading.tsx with skeletons matching the layout), an error boundary (error.tsx) and a not-found page. A global-error.tsx exists. Errors show a friendly message and a retry button, log the error digest, and never expose stack traces or internals.
- The API client distinguishes 404 (show not found), 4xx (show the problem), and 5xx or network failure (show a "temporarily unavailable, try again" page with retry, and log it). Pages must render safely when optional data is missing (no variants, no media, no description).
- Every user action shows feedback: buttons show a spinner and are disabled while working, navigation shows a top progress bar, images show a blur or skeleton placeholder, forms show success and error states.

## 1.15 Media folder inside the project (one folder, readable names, searchable)
- Media lives in one top-level folder `/media` at the project root, a sibling of `/web` and `/api`. It is never inside `/web/public`, `/web/src` or `/api/app`, so code builds, deploys and git never touch it. `MEDIA_ROOT` env var points to it (default `./media` relative to the project root), so it can move to another disk or a bucket later without code changes.
- Git ignores everything under `/media` except `.gitkeep` files and `README.md`. Media is backed up separately (rsync or a scheduled copy), not through git.
- Layout (readable names, max depth 4, max 1,000 entries per folder). Every folder name is `<code>--<name>--<yyyy-mm-dd>`, so a person can identify it at a glance:
  - Products: `media/products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/`, for example `media/products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/`. `<product_code>` is the SKU or code printed on the product (BN-7C, MT-67), lowercased; if a product has no code, use the last 8 characters of its public_id. The date is the day the product folder was created and never changes. The slug part is capped at 60 characters.
  - Inside a product folder: `original/` (the untouched source file, never served) and `derived/` (the delivered files from 1.23: main WebP, thumb WebP and, for the primary photo only, the preview JPEGs from 1.22). Nothing else.
  - If a month folder passes 1,000 product folders, the next ones go to `<yyyy-mm>-02`, `<yyyy-mm>-03` and so on, so no folder is ever heavy to open.
  - Collections: `media/collections/<slug>--<yyyy-mm-dd>/`. Guides: `media/guides/<slug>--<yyyy-mm-dd>/`. Site (hero, banners, brand): `media/site/<yyyy-mm>/`. Videos: `media/videos/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/`. Documents (size charts, invoices): `media/documents/<yyyy-mm>/<name>--<id>--<yyyy-mm-dd>.pdf`, where id is the order number for invoices.
  - `media/import/` for staging bulk imports and `media/tmp/` for work in progress, cleaned by a scheduled job.
  - There is exactly ONE media folder in the project, `/media`. No other media, storage, uploads or images folders anywhere (not in /web/public, /api, or the project root). Backups copy this one folder manually.
- File names are lowercase, hyphenated and readable: `<slug>-<seq>-original.<ext>`, `<slug>-<seq>-main.webp`, `<slug>-<seq>-thumb.webp`, and for previews `<slug>-og.jpg` and `<slug>-feed.jpg` (for example `cute-teddy-kids-boho-backdrop-01-main.webp`). The unique `storage_key` in MySQL is the full relative path. Renaming a product or its slug never forces a folder move: the folder name is a label, the database row is the truth.
- The database is the only search index. Never scan the disk to find a file. `media_assets` has indexes on `storage_key` (unique), `product_id`, `kind`, `status`, `created_at`. `scripts/media_find` queries MySQL by product slug, SKU, kind, or filename fragment and prints the path and public URL.
- Moving or renaming a file is done only by `scripts/media_move`, which updates the database row and disk in one transaction and keeps a redirect or alias row for the old key.
- Serving: nginx serves `/media/` directly from `MEDIA_ROOT` with long immutable cache headers, `X-Content-Type-Options: nosniff`, no directory listing, no path traversal, and only allowed extensions. Uploads are validated by content type and size, then renamed by the server; the client never chooses the path.
- `scripts/verify_media` also checks folder health: no folder above 1,000 files, no files outside the layout, no orphan files without a DB row, no DB rows without a file. It fails CI on any problem.

## 1.16 No blank space, no empty image slots (fill rules)
- No product card, gallery, hero, banner or section may ever show a grey "photo pending" block or an empty gap to a customer. A product without at least one live image is not shown in the shop, related products, search, feeds or sitemap (status stays draft until a photo exists). The admin shows a "missing photo" warning instead.
- Product images are the owner's own photos only (imported from the old site, uploaded in admin, or from the supplier). Never use stock, AI or another product's photo as a product image.
- Non-product areas (hero, About, Studios, guides, category banners, empty states) may use free commercial-use photos (Unsplash, Pexels, Pixabay, or similar) chosen to match the brand tokens. They are downloaded into `media/site/` by the media pipeline, never hotlinked, and every one gets a `media_credits` row (author, source URL, license, date downloaded) so the license can be proven.
- Every image URL always comes from MySQL (`storage_key` through `media_url()`), never from a hardcoded path. Pages read the database at build or revalidation time (ISR with on demand revalidation on admin change), not once per image per visitor.
- Layout: every section uses the shared Container (centered, max width from tokens, equal side padding at every viewport from 320 px to 2560 px). Grids fill their row, cards have a fixed aspect ratio, titles truncate cleanly, and no section leaves an empty strip on either side or a half empty row (3 columns means 3 cards, otherwise hide the row).
- A Playwright test checks at 390, 768, 1360, 1920 and 2560 px: no horizontal scroll, content centered within 2 px, no element with a "pending" placeholder class visible, no image with naturalWidth 0.

## 1.17 Conversion standards (ethical, measurable)
- Every claim on the site is true and provable: badges (Bestseller, New) come from real database data (order counts, created_at) and are hidden when there is no data. No fake urgency, stock, timers, reviews or discounts.
- Shop listing: 24 products per page desktop (12 on mobile), "Showing 1 to 24 of 593" count, windowed pagination (Previous, 1, ellipsis, current minus 2 to plus 2, ellipsis, last, Next), never more than 9 page buttons; mobile shows "Page 6 of 25" with Previous and Next and a "Load more" button. Links are real anchors with the page in the URL, focus and scroll restored on back, scroll to top of the grid on page change, skeletons while loading.
- Home: one clear value promise and one primary action above the fold, a trust strip with only verified facts (15 years, 50,000+ deliveries, 2,500+ studios), shop by occasion, best sellers from real data, how it works in 3 steps (choose, size, delivered), real reviews only, FAQ, WhatsApp help.
- Product page: price with tax stated, size selector with guide, delivery estimate by PIN code, returns and washing care summary, payment methods shown, shipping cost clear before cart, sticky Add to bag on mobile, real photos including in-use or room shots where the owner has them, related products that always have photos.
- Cart and checkout: guest checkout, UPI first, one page, address autofill and PIN lookup, inline plain language errors, order summary with total and GST before payment, trust cues (secure payment, returns, WhatsApp support), save progress, abandoned cart reminder only with consent.
- Search: suggestions as you type, tolerant of typos, zero result page that offers popular collections and WhatsApp help.
- Friction removal: no forced account, no popups on first load, one consent banner, fast mobile (1.10), readable forms, clear error recovery.
- Measurement: events from 1.9 power a funnel (view product, add to cart, begin checkout, add payment, purchase) with drop off per step, plus search usage, zero result searches, WhatsApp clicks, and conversion rate by source and device. Admin dashboard shows these. Microsoft Clarity enabled with consent.
- Testing: simple feature flags and an A/B test helper (consent aware, no flicker) so headlines, CTAs and layouts can be tested one at a time. Change one thing per test and keep a log in docs/CRO.md of hypothesis, result and decision.

## 1.18 Responsive and device standards
- Mobile first. Breakpoints in tokens: 320, 360, 390, 430 (phones), 600, 768, 834 (tablets), 1024, 1280, 1440, 1920, 2560 (laptops, desktops, large screens). Layout must be correct at every width from 320 to 2560 px, not only at the breakpoints.
- Test matrix (Playwright projects): iPhone SE (375x667), iPhone 14 (390x844), Pixel 7 (412x915), Galaxy Fold folded (280x653), iPad portrait (768x1024), iPad landscape (1024x768), laptop (1366x768), desktop (1920x1080), ultrawide (2560x1080). Browsers: Chromium, WebKit (Safari), Firefox. Both orientations on phones and tablets.
- Rules: no horizontal scroll at any width, no text smaller than 16 px for body, tap targets 44 px minimum with spacing, no hover only actions (touch alternatives for everything), sticky bars must not cover content or inputs (use safe area insets and dvh units, not 100vh), images use fixed aspect ratios with width and height set, the thumb for cards and the main for galleries (1.23), no srcset or extra widths, fluid type with clamp, containers centered with equal padding, grids that reflow (never fixed pixel widths), tables turn into cards or scroll inside their own container.
- Inputs: correct input types and inputmode (tel, email, numeric for PIN), autocomplete attributes, no zoom on focus in iOS (16 px inputs), keyboard does not hide the submit button.
- Navigation: mobile menu is a full height drawer with focus trap, search reachable in one tap, bag always visible, no desktop mega menu on touch.
- Also support: browser zoom to 200 percent, text size increase, dark mode not required, reduced motion, landscape phones, slow 4G (Lighthouse mobile), notched phones (safe areas), print styles for invoices.
- Visual regression: Playwright screenshots of key pages for every project in the matrix, stored as baselines, and a failing test when layout shifts by more than a small threshold.

## 1.19 Quality gate, assets and errors
- Resolution is the top priority. Originals are never modified, never deleted, never re-encoded and never served to the public. Delivered copies never upscale. Delivered files follow 1.23 (one main WebP, one thumb WebP).
- Format: WebP only for delivered images (single format, see 1.23). Quality target WebP quality 88 to 92, method 6, sRGB profile embedded, EXIF GPS and private metadata stripped, orientation correct.
- Automatic quality gate: for the main WebP compute SSIM (and PSNR) against the original resized to the same width. If SSIM is below 0.985, re-encode at higher quality until it passes, and record the final quality and SSIM in the database row. A file that cannot pass is flagged for review.
- Link previews, feeds and emails follow 1.22 and 1.23 (JPEG previews on primary photos only, no product photos in emails). Test with the Facebook Sharing Debugger, WhatsApp, LinkedIn Post Inspector and the Rich Results Test.
- Images are rendered by one shared Image component (1.23) that builds every URL with media_url(). The Next.js image optimizer is not used for media. Always set width, height, alt, blur placeholder, lazy loading (priority only for the LCP image), decoding async, and a fixed aspect ratio so nothing shifts.
- Asset management: fonts self hosted as woff2 with font-display swap and preload for the two used weights; icons as an SVG sprite (1.20) or lucide imports; favicons and manifest icons generated from the logo; every static asset has a hashed filename and immutable cache headers; one asset manifest (docs/ASSETS.md) lists every non media asset, its source, license and size. Budgets (CI warns, owner reviews): thumb WebP under 60 KB, main WebP under 900 KB, hero main under 400 KB.
- Error standard, API: every error returns RFC 9457 problem details JSON (type, title, status, detail, code, request_id), with stable machine readable codes, correct status codes (400, 401, 403, 404, 409, 410, 422, 429, 500, 503), no stack traces or SQL in responses, a request id in every response header and log line, and a central exception handler. Validation errors list each field with a plain message.
- Error standard, web: one error mapping layer from API errors to user messages, error boundaries per route, not found pages, friendly offline and retry states, a request id shown on 500 pages so support can find the log, errors sent to Sentry with release tag and no personal data.
- Error standard, media pipeline: every job is idempotent and resumable. Write to a temp file, verify, then atomic rename. Failures go to a media_jobs table (status, attempts, error code, message, last_attempt) with retries and backoff, then to a quarantine state visible in admin. Corrupt, truncated, wrong MIME, too large or too small files are rejected with a clear code. A failed derivative never leaves a half written file or a database row pointing to nothing. Missing media at serve time returns 404 with a short cache, the page shows a neutral placeholder only in admin and a hidden product on the storefront (1.16).
- Monitoring: log and alert on pipeline failure rate, 5xx rate, 404 spikes on /media, checkout and webhook failures.

## 1.20 Crafted icon system (SVG only, never a substitute for product photos)
- Icons are inline or sprite SVG, never PNG or AI generated bitmaps. They follow one style: duotone (a bottle green #12241D stroke with a soft gold #B08A4A or linen fill accent), 1.75 px stroke on a 48 px grid, rounded joins, consistent corner radius and optical size, colors from design tokens through currentColor and CSS variables so they work on light and dark backgrounds.
- Use cases: occasion and style categories, trust points, how it works steps, empty states, feature rows, footer and contact. They are decorative where a label sits next to them (aria-hidden) and labelled when they carry meaning.
- Sources: base icons from free MIT or similar licensed sets (Phosphor Duotone, Tabler, Lucide) recolored to the tokens, plus original hand built SVGs for brand specific subjects. Every icon is listed in docs/ICONS.md with name, source, license and date. No icon from an unknown or non commercial source. No copyrighted characters or brand logos as icons.
- Delivery: one SVG sprite (or a typed React component set) generated by a script from /web/src/icons/source, optimized with SVGO, under 40 KB total gzip, no external requests, with a preview page in development at /dev/icons (removed from production).
- Product photos, gallery and hero images stay real photographs (1.2 and 1.16). Icons never stand in for a missing product photo.

## 1.21 Media database performance (keeps queries fast as media grows)
- `storage_key` is VARCHAR(255) with an ASCII binary collation (ascii_bin) and a unique index, so the index is small and comparisons are fast. Keys are validated to a-z, 0-9, hyphen, underscore, dot and slash only. Slug parts are capped at 60 characters so keys stay under about 180 characters.
- Lookups never use LIKE or scan: media is fetched by `product_id` (indexed foreign key) or exact `storage_key`. `product_media` has a composite index (product_id, sort_order). Products keep a denormalized `primary_media_id` so list pages (shop, related, search) get their card image without joining the whole media table.
- Shop and listing queries select only the columns they need and only the primary image thumb (through primary_media_id). Product pages fetch the full gallery with one query. No N+1, no per image queries.
- The app never lists or scans folders at runtime. Nginx serves files straight from MEDIA_ROOT. Only scripts/verify_media and scripts/media_reorganize walk the disk.
- scripts/explain_queries includes the media queries (primary image by product list, gallery by product, asset by key) and fails on full scans or over 50 ms on a seeded database of 50,000 products and 500,000 media rows.
- Folder health: scripts/verify_media fails when any folder has more than 1,000 entries, when a name does not match the naming pattern, when a second media folder exists in the project, or when a file and its database row disagree.

## 1.22 Link previews for every URL and the WhatsApp number
- Every indexable and shareable URL has a preview image and complete social tags: og:title, og:description, og:url, og:type, og:site_name, og:locale (en_IN), og:image (absolute https URL from media_url()), og:image:width 1200, og:image:height 630, og:image:type image/jpeg, og:image:alt, twitter:card summary_large_image, twitter:image, twitter:image:alt. Noindex and filtered or paginated URLs reuse the preview of their canonical page.
- Preview source by page type: product (primary photo, cropped on the subject, name and price strip, logo), collection (best seller photo or collection cover with title), guide (cover or first photo with title), home, shop, studios, custom size, about, contact, FAQ, policies, cart, checkout, 404 and admin (a branded card with logo, page title and tagline, in the brand tokens). Each has its own file, no page may fall back to a missing image.
- Format and size: JPEG, exactly 1200x630, sRGB, progressive, under 300 KB, text inside the safe area (centered 1000x500), readable at thumbnail size. Generated by the media pipeline from the original photo (never from the delivered WebP, to avoid a second lossy pass) as rows with storage_keys, never at request time. Regenerated automatically when a product photo, name, price or collection changes, and by an admin "Regenerate previews" action. The 1200x1200 feed JPEG follows the same rules.
- WhatsApp: the business WhatsApp number is 9818535326 (country code 91, wa.me/919818535326). It lives only in web/src/lib/site-config.ts (display format +91 98185 35326, digits-only 919818535326) and in the API settings table seeded from the same value, editable in admin. Every WhatsApp link (header button, floating button, product enquiry, cart help, footer, contact page, studio enquiry, JSON-LD telephone, order notifications) is built by one helper whatsappLink(message) using wa.me with an encoded prefilled message including the product name, size and page URL. No other file contains the number.
- Share buttons on product and guide pages: WhatsApp share (wa.me text with the page URL), copy link. The shared link must show the page preview.
- Test: crawl every URL in sitemap.xml plus the static routes and assert each has all tags above, the image returns 200, content type image/jpeg, 1200x630, under 300 KB, and a unique image for each product and collection page.

## 1.23 One image, one format (no duplicate copies)
- Every photo has exactly these files, nothing more: (1) `original/` the untouched source, archived and never served; (2) `main` WebP at the original's native width, capped at 2560 px, never upscaled, quality gate from 1.19; (3) `thumb` WebP at 480 px wide for cards, lists, admin tables and fast preview. A tiny blur placeholder is stored as a base64 text column in MySQL, not as a file.
- No AVIF, no JPEG and no extra width variants of the same photo are created for delivery. Different sizes are allowed only as the single thumb and the single main. The pipeline refuses to write a second format of the same photo (a test enforces this).
- Pages use <img> with the thumb for listings and cards, the main for the product gallery and zoom. No <picture> with multiple formats. Always set width, height, alt, lazy loading (priority only for the LCP image).
- Link preview and feed exceptions are defined in 1.22: only the primary photo of each live product, collection and guide gets a JPEG preview (1200x630) and a feed JPEG (1200x1200), plus branded page cards. They are cropped, different images under 300 KB, not copies of the main file, and the only JPEGs on the site. Everything else is WebP.
- Emails do not embed product photos (Outlook cannot show WebP). Invoices and order emails show text and a link.
- Videos keep one MP4 (H.264) and one WebP poster. Logos and icons stay SVG or PNG as designed.
- scripts/verify_media checks that every photo has exactly original, main and thumb, that no duplicate format exists, and reports the disk saved. Folder naming and database rules stay as in 1.15 and 1.21.
- If a future need appears (for example AVIF for speed), it replaces WebP everywhere through one migration, never added next to it.

## 1.24 Forms, API calls and functional correctness
- Every browser call to the API goes through the single api-client (typed, with the error mapper in lib/error-map.ts). No component may call fetch() on an API route directly, and no component may ever display a raw response body, JSON, status text, stack trace or request id as a field message. A lint rule or CI check fails the build on `fetch(` to API routes outside api-client and on `.text()` or `.json()` results rendered to the UI.
- Error display: a 422 shows a plain sentence per field next to that field (red border, aria-invalid, aria-describedby, focus moves to the first invalid field) plus one short summary; other errors use the friendly message from error-map; 429 says how long to wait; 5xx shows "something went wrong, try again" with the request id in small print only for 5xx. Data typed by the customer is never lost on error.
- Validation lives in one shared schema per form (zod on the web, Pydantic on the API) with the same rules and messages, checked on the client before submit and again on the server. Phone: Indian mobile numbers, accept +91, 91, 0 or plain 10 digits with spaces or dashes, normalize to +91XXXXXXXXXX before sending, never submit the bare "+91" prefix. Email, PIN code (6 digits, lookup), width and height (positive numbers, sensible limits), shoot date (date picker, not past), message length limits.
- Submit button states: idle, loading (spinner, disabled, no double submit), success (clear confirmation and next step), error. Success redirects or shows a confirmation, and the WhatsApp message link opens with the brief prefilled only after the enquiry saved.
- Every feature must work end to end with real data, not only render. A feature is done only when a Playwright test drives it through the UI on real MySQL, including its failure paths (invalid input, API down, slow API, duplicate submit).

## 1.25 Sharing standards (clickable https links with a working preview)
- One share module (web/src/lib/share.ts) builds every share URL. Page URLs come from siteUrl() with the canonical path only: always https, canonical host (one of www or non-www, matching the redirect rule), no query string, no hash, no tracking parameters. In production a non https or localhost URL throws at build time. HTTP always redirects once (301) to https with HSTS (1.8).
- Share targets: native Web Share (navigator.share with title, text and url) shown first on devices that support it, then WhatsApp, Facebook, Telegram, X, Pinterest (product and collection pages only, using the JPEG preview as the image), Email, and Copy link. Plain links only, no third party SDK or widget scripts (privacy, speed, no consent needed).
- WhatsApp share uses `https://wa.me/?text=<encoded message>` with NO phone number, so the customer chooses who receives it. It must never use whatsappLink(), which opens a chat with the store's own number. Message format: a short sentence, then a blank line, then the full https URL alone on the last line (no trailing punctuation or text after it) so every app turns it into a clickable link and shows the preview card. Same layout for SMS and Email bodies. The store contact buttons keep using whatsappLink().
- Copy link: navigator.clipboard with a fallback (hidden input and execCommand, or a selectable field) for non secure contexts and old browsers, an aria-live "Link copied" or "Could not copy, press and hold to copy" message, copies the plain https URL only.
- Preview image: the shared URL's page must serve the full tag set from 1.22 in server rendered HTML (first 100 KB of the response), with an absolute https og:image JPEG 1200x630 under 300 KB, fetchable without cookies, a redirect or login. robots.txt, WAF and bot protection must allow facebookexternalhit, WhatsApp, Twitterbot, LinkedInBot, TelegramBot and Slackbot to fetch both the page and the /media preview image; response time under 3 seconds.
- Where: product, collection, guide and confirmation (order) pages. The order page shares the store, never customer data. No share buttons on cart, checkout, admin or noindex pages.
- Accessibility and UX: buttons are 44 px, keyboard operable, labelled ("Share Cute Teddy Backdrop on WhatsApp"), open external targets in a new tab with rel noopener noreferrer, never navigate away from checkout or lose data. Hidden or disabled with a developer warning when the site URL is not a public https URL (previews cannot work on localhost).
- Tracking: a `share` analytics event with method and content type, consent aware, no personal data. External share endpoints (wa.me, facebook.com/sharer, t.me/share, x.com/intent) are constants in one file that the hardcoded URL check allowlists.
- Share panel: before sharing, the panel shows a preview card with the page's preview image (the 1200x630 JPEG from 1.22), title, short description and the clickable https URL as a real link, so the customer sees what friends will see. If the title, description, preview image or https URL is missing, the panel is not rendered. Share text is built only from real data (title, size and price when present); missing parts are omitted, never printed as undefined, null, empty brackets or double spaces.
- No dummy or blank content anywhere: scripts/check_no_dummy fails CI on the strings lorem, undefined, null, NaN, TODO, dummy, example.com, placeholder and [YOUR in source and in crawled HTML, and on href="#", empty href, javascript: links, empty or missing image src, and content images without alt text (decorative images use alt="").
- Tests: unit tests for URL building (https only, canonical, encoding, URL on its own last line, no store number in the WhatsApp share), a Playwright test that each share link opens the right target with the right encoded text, the copy fallback works, and a crawl that fetches each shareable URL as WhatsApp and Facebook user agents and checks status 200, og tags and the JPEG preview.

## 1.26 Customer accounts (optional, passwordless first)
- Guest checkout stays the default. An account is optional, offered after a purchase and in the header, never forced.
- Sign in and registration are one flow: enter email, receive a 6 digit code or magic link, done. A password is optional in the profile. A Google sign in can be added later. No visible captcha: invisible Turnstile, honeypot and rate limits.
- Security: codes hashed, 10 minute expiry, single use, 5 attempts then lockout with backoff, limits per email, IP and device, identical responses for existing and new emails (no account enumeration), cookie session (httpOnly, Secure, SameSite=Lax) with rotation, CSRF on writes, logout everywhere, session list, email notice on a new device login.
- Privacy and consent (DPDP Act): clear notice at sign up, a separate unticked marketing consent, no bundled consent, data export and account deletion in the account area, consent logged with time and version.
- Account area: orders with status and invoice download, addresses (several, default), Shortlist, recently viewed (only shown when it has items), back in stock requests, reviews for purchased items, profile, communication preferences, delete account.
- Guest orders link to an account after the email is verified. Phone numbers are verified only through a real OTP provider chosen by the owner (Indian SMS needs DLT registration, WhatsApp OTP needs approved templates), so v1 verifies email and treats phone as contact only.
- Plain language errors, loading states and mobile friendly forms as in 1.11, 1.14 and 1.24. Customer accounts never share code paths or cookies with admin accounts.

## 1.27 Original identity when reviewing other sites
- A competitor review is for features and workflow only. Never copy another site's text, images, layout, section names, colors, icons, code or product photos. Every feature gets our own wording, structure and visual treatment from our brand tokens, and a written note in docs/COMPETITOR_REVIEW.md (feature, their approach, our different approach).
- Never copy their faults either (visible template errors, zero or blank prices, empty modules, sold out items filling grids, claims we cannot prove). Never claim certificates, awards, numbers or reviews we do not have.
- Cash on delivery and tiered bulk discounts are business decisions: build them behind admin switches that are off by default.

## 1.28 Everything customers read is managed from admin
- Rule of thumb: content and business settings live in the database and are edited in admin; layout, brand tokens, legal logic and security stay in code. Admin manages: site settings (store name, phone, WhatsApp number, email, address, social links, GST and business details, shipping and return windows, free shipping threshold), header menu and mega menu, footer columns and links, homepage sections (order, show or hide, text, images, links), banners and the promo bar (with start and end dates), collections and categories, products (all fields, photos, sizes, prices, stock, badges, SEO), shoot types and Shoot Planner rules, FAQs, policy and static pages (rich text with versions), guides and blog posts, reviews (approve, reply, hide), coupons and discounts, testimonials, trust numbers (15 years, 50,000+ deliveries, 2,500+ studios, stored as values with a "last verified" date), email and WhatsApp message templates, redirects, SEO defaults, and feature switches (COD, bulk discount, popup, accounts).
- One content model for all of it: a content type has fields, validation, a draft and published state, a preview, a version history with restore, who changed what and when (audit log), and a scheduled publish. Nothing a customer reads is hardcoded in components except labels of fixed UI (buttons like "Add to bag", error text). Seed data comes from a migration or seed script, never from component files.
- Admin usability standard: every list has search, filters, sort, pagination, bulk actions and a status column; every form has inline validation, autosave of drafts, unsaved changes warning, image picker from the media library with alt text required, and a "view on site" and "preview" button; add, edit, duplicate, archive and delete are available everywhere they make sense. Deleting asks for confirmation and is a soft delete with restore for 30 days (hard delete only for owner role, never for products with orders). Drag and drop ordering for menus, sections, FAQs and images. Role permissions (1.8) apply per content type.
- Public site reads content through cached API calls with tag based revalidation, so an admin save shows on the site within seconds without a rebuild, and a cache miss or empty content never shows blank sections (1.25). If a required setting is missing, the site falls back to the last published value, never to dummy text.
- Every admin save validates server side with the same schemas as the form, returns friendly errors (1.24), writes an audit entry and clears the right cache tags.

## 1.29 No regression, every step must add value
- Additive only: a step may add features and fix bugs but must not remove, hide, rename or weaken an existing feature, route, API field, database column, setting or test unless the step says so and the reason is written in the change log. Schema changes are backward compatible (add columns and tables, never drop in the same release), and every Alembic migration has a tested downgrade.
- Regression gate: before a step starts, run the full suite and save the result as the baseline (docs/QA_BASELINE.json: test counts, route list, API endpoint list, page screenshots at 390 and 1360 px, bundle sizes, Lighthouse manual scores when available). After the step, run the same suite and compare. The step is rejected if any test that passed before now fails, any route or endpoint disappeared, any screenshot changed unintentionally beyond a set tolerance, JS bundle per page grew more than 10 percent without a reason, or an image, share, form or admin flow broke.
- A step's report must include: baseline vs after table (tests, routes, endpoints, pages crawled, console errors, broken images, broken links), a "what got better" list with measured numbers, and an "existing features rechecked" list. A step with nothing measurably better than before is not finished.
- Permanent smoke tests that run in every step and in CI: home, shop with filters and pagination, product page and add to bag, cart, checkout with test payment, order confirmation, share, search, custom order form, contact form, studio enquiry, account sign in, admin login with 2FA, admin edit then public page updates, media upload, sitemap and robots, preview tags. These live in tests/smoke and can never be deleted or skipped; a flaky test is fixed, not disabled.
- Never mark a step done from reading code. Done means commands were run and their output is in the report.

## 1.30 Hero slider standard (manual first, buttons inside every slide)
- Purpose: let the visitor browse featured backdrops in the hero and act on any of them without leaving the page. The slider replaces the single hero image card and keeps the current layout (text left, image card right on desktop, stacked on mobile), the starting price tag, and the occasion chips, which become the slider tabs.
- Content comes from admin (1.28), never hardcoded: table hero_slides (media asset id, product or collection link, title, short line, occasion label for the chip, price source, CTA set, start and end dates, sort order, visible). Default source is featured products in stock with a primary photo, so an empty hero_slides table still works. Price and stock are read live from the product, never typed into the slide. A slide whose product is archived, out of stock or has no photo is skipped automatically. 3 to 6 slides; with fewer than 2, hide arrows, dots and chips and show a single image card.
- Buttons inside each slide (all real, no dummy): primary "View backdrop" to the product page, secondary "Quick add" that opens the size picker and adds to bag with a visible confirmation, and "Ask on WhatsApp" using whatsappLink() with a message that names the backdrop and includes the canonical https product URL (1.22 and 1.25). Optional save to Shortlist when accounts exist. Labels are single line (no wrapping, arrow inside the button), buttons are at least 44 px high, and each has a clear aria-label naming the backdrop. On mobile the buttons sit under the title on a solid or gradient panel, never covering the subject.
- Behaviour: swipe and drag, arrow buttons, dots or chips, keyboard (arrow keys, Home, End), scroll snap, smooth but short transitions (200 to 350 ms), loop off at the ends or loop with correct aria. Chips are the tabs: the active chip matches the visible slide. Auto advance is OFF by default; when switched on in admin it pauses on hover, focus and touch, has a visible pause and play button, stops after one full loop, and is disabled under prefers-reduced-motion (WCAG 2.2.2).
- Accessibility (WAI-ARIA carousel pattern): region with aria-roledescription="carousel" and a label, each slide role="group" aria-roledescription="slide" with "n of total" label, inactive slides aria-hidden and their buttons not focusable, live region politeness off while auto advance runs, visible focus rings, contrast at least 4.5:1 for text over images using a scrim, never text baked into the image.
- Performance: slide 1 image is eager with fetchpriority high and is the LCP element; other slides lazy load and preload only the next one after the first interaction or idle. Use the WebP main and thumb from 1.23 with fixed aspect ratio (4:5) and explicit width and height so there is zero layout shift (CLS 0). No heavy slider library: use Embla Carousel (about 3 KB) or native CSS scroll-snap with a small component. The slider adds no more than 15 KB gzipped JS and does not delay LCP or increase it versus the current hero. Server render the first slide's HTML.
- Analytics (consent aware, no personal data): hero_slide_view (slide id, index), hero_cta_click (slide id, button), hero_chip_click. Used to keep or drop slides by real click data.
- Never remove existing hero content (headline, intro, both buttons, trust numbers, price tag). Admin can switch the slider off, which restores the single card.

## 1.31 Hero slider v2: the whole hero block is the slide
- Supersedes the "only the image card slides" part of 1.30. Everything else in 1.30 (buttons, accessibility, performance, analytics, admin source) stays. The slide is the whole hero: eyebrow line, headline (with one italic accent word), supporting paragraph, primary and secondary buttons, the image card with price tag and caption, and the occasion chips. Left text and right image change together, one slide at a time. The site-level trust stats (15+ years, 50,000+ deliveries) stay outside the slider and never change between slides.
- Slide fields (admin, hero_slides, all optional except the image and one link): eyebrow, headline, accent word (must be a word inside the headline), description, primary button label and link, secondary button label and link, quick add on or off, WhatsApp button on or off, image (media asset id), image caption, product or collection link for live price and stock, chip label, schedule, sort order, visible. Missing text fields hide that element, never show dummy text (1.25). Links can point to a product, a collection, a page or an anchor and are validated (internal path or https only).
- Button rule: buttons sit inside the slide text column on desktop and under the text on mobile, they are real links or buttons (never one big link wrapping the slide, because nested links break accessibility). Max 2 text buttons plus an optional "Ask on WhatsApp" icon button. Single line labels, 44 px high, visible focus.
- Layout without jumping: all slides sit in one CSS grid stack so the tallest slide sets the height (no layout shift when changing slides); desktop is a 2 column grid (text 6 columns, image 6 columns), mobile stacks image first then text then buttons. Text may transition with a short fade and 8 px rise (200 to 300 ms), the image with a fade or slide, never both heavy. prefers-reduced-motion removes movement.
- SEO and accessibility: only the first slide's headline is the page h1 (server rendered); other slides use h2 or a paragraph with the same styling. Hidden slides are aria-hidden, inert, and their buttons are not focusable. Controls: previous and next arrows, dots or chips, pause when auto advance is on, swipe, keyboard. Slide label "n of total". No text baked into images.
- Performance: slide 1 text and image are server rendered, image eager with fetchpriority high (LCP). Slides 2 and up lazy load their image and fonts are already loaded, so no extra font requests. No increase of CLS (must stay 0) and LCP must not get worse than the Step 29 baseline.
- Content fallback: with zero admin slides the site shows the current hero (the existing headline and featured product image) as slide 1, so the home page never goes blank. Default copy for that fallback comes from admin settings, not code.

## 1.32 Work records and maintenance log
- Maintain a permanent, chronological record of **all work** in `docs/WORK_LOG.md` (newest entry at the top), alongside the short summary in the `PROMPT.md` Change log and `README.md` Change log.
- Every step, bug fix, copy change, migration, or change request MUST append an entry in `docs/WORK_LOG.md` in the same commit with: date (YYYY-MM-DD), step or area name, what changed (including anything intentionally skipped and why), key files and migration revision, exact verification command results (pass/fail counts, bundle/LCP/CLS numbers when measured), commit hash, and push status.
- Never delete or rewrite past entries. If a rule, layout, or feature is replaced later, mark the earlier entry as superseded and point to the new entry.
- Never record secrets, passwords, API keys, tokens, or personal customer data in `docs/WORK_LOG.md`, `PROMPT.md`, or `README.md`.
- At the start of every new session, read the top 5 entries of `docs/WORK_LOG.md` together with `PROMPT.md` so work resumes accurately with zero lost context or repeated mistakes.

## Recommended run order (read this first)
Steps 1 to 14 are the base build. After that, run in this order so no step builds something a later step removes:
1. Step 15 (diagnose and fix: product page error, logo, loaders).
2. Step 22 (readable media folders, one /media folder, fast media queries).
3. Step 24 (single format images, quality gate, pipeline jobs).
4. Step 17 (fill every image slot, remove blank space, import photos).
5. Step 23 (link previews for every URL, WhatsApp number).
6. Step 18 (conversion pass and pagination), then Step 19 (responsive), then Step 21 (icons), then Step 20 (assets and errors).
7. Audit fixes, then Final review.
Step 25 (full functional QA and bug fix) runs right after Step 15 and again before launch, because every later step can break a feature. Then Step 26 (share and no dummy content), Step 27 (customer accounts), Step 28 (competitor gap review and original features). Then Step 29 (regression baseline, run before any further feature work) and Step 30 (admin content management). From now on every step starts and ends with the baseline comparison from 1.29. Then Step 31 (hero slider with action buttons). Then Step 32 (hero slider v2: whole hero block slides). Step 8 (admin) can be run or rebuilt at any point after Step 15. Step 16 is superseded by Step 22 and must not be run.
Which rule wins: image formats and sizes (1.23, Step 24), folder names and layout (1.15, Step 22), database speed (1.21, Step 22), previews and WhatsApp (1.22, Step 23), assets and errors (1.19, Step 20).


## Start of every new agent session
```
Read PROMPT.md, docs/WORK_LOG.md (top 5 entries), README.md, design/tokens.md, docs/ARCHITECTURE.md, docs/LOCAL_SETUP.md and look at design/screens and design/brand. Follow Part 1 rules strictly. Confirm in 5 lines what is already built, then wait for my step.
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
STEP 3. Storage adapter in /api with "local" and "s3" drivers (env var). Media pipeline (Python tool in /api or /media tooling, not inside the /media data folder) that reads each original and writes exactly one main WebP (native width, capped at 2560, never upscaled), one thumb WebP (480 px wide), a blur placeholder stored as a base64 column in MySQL, and for video an H.264 MP4 (CRF 23, preset veryfast) plus a WebP poster. Layout and names follow 1.15 and 1.23. Strip EXIF GPS, validate MIME by content, enforce size limits. Register assets in MySQL as RELATIVE keys only. Signed upload endpoints. Image component using the media base URL helper. Document in docs/MEDIA.md. Done when one dropped photo appears as main and thumb on a test page. (Later steps refine this: 22 layout and database, 24 formats and quality gate.)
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
STEP 8: ADMIN PANEL. Read PROMPT.md sections 1.4, 1.5, 1.6, 1.8, 1.11, 1.13, 1.14 and 1.15 first. The admin must not slow the storefront: it lives under its own route group in /web with its own layout, and storefront JS budgets (1.10) must still pass.

1. AUTH AND SECURITY
- Admin at the path from admin_url() (config), noindex, disallowed in robots.txt, never in the sitemap. API under /api/v1/admin, separate router, every route behind an auth dependency.
- Argon2id passwords. TOTP 2FA mandatory (setup with QR, 10 one-time recovery codes stored hashed). JWT in httpOnly Secure SameSite=Strict cookie, short access token, refresh rotation with reuse detection, logout everywhere, session list.
- CSRF token on every write, rate limit and lockout with backoff on login and 2FA, generic error messages, no user enumeration. Password reset only by a super admin in v1.
- Roles: owner, manager, support, content. Permission matrix enforced on the API (not only hidden in the UI). Document it in docs/ADMIN.md.
- Audit log on every write: who, what, entity, before and after (no secrets), IP, time. Read only audit log screen with filters and keyset pagination.

2. SCREENS (desktop first, usable on a phone, matching the storefront brand tokens)
- Dashboard: today and 7 day orders, revenue, pending orders, new enquiries, low data warnings (products without photos, alt text or SEO fields).
- Products and variants: list with search, filters, bulk status change, keyset pagination; create and edit with name, slug, description, occasion and style (lookup tables), collections, sizes with price in rupees (stored as paise), SKU, stock, SEO title and description, status (draft, live, archived). Slug uniqueness check and auto redirect on slug change.
- Media library and uploader: drag and drop, multiple files, progress, server side validation (content type, size, checksum, EXIF GPS stripped, ClamAV hook), required alt text, sort order and primary image per product. Files are written by the media pipeline into the 1.15 layout and only the relative storage_key is saved. Show thumbnails via media_url(). Deleting a file removes the disk files and rows together, with confirmation.
- Collections: name, slug, intro copy, SEO fields, ordering.
- Orders: list with filters (status, date, payment), order detail, status changes with allowed transitions only, internal notes, resend invoice, refund recorded manually (no money movement from admin in v1), print friendly invoice and packing slip, CSV export.
- Enquiries and leads (studio sets, custom size, contact): status new, quoted, won, lost, notes, assigned to, WhatsApp click to chat link prefilled.
- Reviews: moderation queue (approve, hide), only verified purchase reviews are shown on the storefront.
- Redirects: from, to, status code, hit count, CSV import.
- Coupons: code, type, value, minimum order, validity, usage limit.
- Customers: read only list and detail with orders, with privacy aware masking.
- Site settings: seller legal name, address, GSTIN, grievance officer, contact, WhatsApp number (feeds site-config values used by the storefront, no code edit needed).
- Admin users: create, change role, disable, force 2FA reset (owner only).

3. QUALITY AND UX (apply 1.11 and 1.14)
- Every screen has loading skeletons, error boundary with retry, empty state, inline validation in plain language, disabled submit buttons while saving, success toasts, unsaved changes warning, confirmation for destructive actions.
- Accessible: keyboard operable tables and forms, labels, focus states, WCAG 2.2 AA.
- Fast: server side pagination and filters, indexed queries only (check with EXPLAIN), no N+1.
- All URLs from urls.ts and urls.py, all endpoints from api-routes.ts. No hardcoded URLs.

4. TESTS
- API tests on real MySQL for auth, 2FA, lockout, refresh rotation and reuse detection, permission matrix (each role against each endpoint), audit log written on every write, CSRF rejection, upload validation.
- Playwright: login with 2FA, create a product with 2 photos, see it live on the shop, edit price, change an order status through allowed transitions, enquiry status change, log out. Run at 1360 and 390 widths.

5. DOCS (same commit)
- docs/ADMIN.md (screens, roles, permission matrix, recovery steps, how to create the first owner with a CLI script scripts/create_owner), README.md, PROMPT.md change log, .env.example.

Deliver: files changed, migrations, permission matrix table, test output on real MySQL, screenshots of dashboard, product edit, media library and orders at 1360 and 390 widths. Then wait.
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
STEP 14. TASK: MEDIA PATHS IN MYSQL, SERVER-SERVED IMAGES, DEDICATED URL FILES, STANDARDS, DOCS.
Read PROMPT.md sections 1.4, 1.5, 1.8, 1.11, 1.12, 1.13 first and follow them strictly.

1. STORE EVERY FILE'S END URL IN MYSQL
- Every stored file (originals, main and thumb images, preview JPEGs, videos, video posters, invoice PDFs) has its own row with its own relative storage_key (the end of the path), for example products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/derived/cute-teddy-kids-boho-backdrop-01-main.webp.
- Never store a domain, protocol or port in the database. Never store Shopify or any external URL.
- storage_key rules, validated on write: lowercase, only a-z 0-9 - _ . and /, no spaces, no "..", no leading slash, max 255 chars, unique.
- Fields: id, public_id (ULID), storage_key (unique), kind, mime, bytes, width, height, checksum_sha256, status, created_at. Products link to media through product_media (product_id, asset_id, sort_order, is_primary).
- Alembic migration (reversible), including moving any existing rows that hold full URLs into relative keys.

2. LOAD FILES FROM THE SERVER WITH A SPECIFIC URL
- Files live in MEDIA_ROOT (outside the code tree) and are served by the media server (Nginx in production, a simple static server in development) at MEDIA_BASE_URL, with long immutable cache headers, correct content types, no directory listing, and no path traversal.
- Every <img>, <video>, OG image, sitemap image, JSON-LD image and product feed image uses media_url(storage_key) through the shared Image component. Always set width, height, alt, lazy loading (priority only for the hero), and the blur placeholder.
- Missing file: show a neutral placeholder and log the error, never a broken image.

3. ALL URLS FROM DEDICATED FILES
- Exactly two files may build URLs: api/app/core/urls.py (media_url, site_url, api_url, admin_url) and web/src/lib/urls.ts (same functions). They read base values only from api/app/core/config.py and web/src/lib/env.ts, which read the environment.
- Env values: SITE_URL, API_PUBLIC_URL, API_INTERNAL_URL, MEDIA_BASE_URL, ADMIN_URL, with separate .env.development, .env.staging, .env.production. Changing local to live or changing the domain must need only env changes.
- Production startup fails if a URL is missing, not https, or points to localhost.
- Add a CI check that fails on hardcoded http://, https://, localhost, 127.0.0.1 or backdropimperia.com outside config and tests, on base URL concatenation outside the two URL files, and on any SECRET, KEY, TOKEN or PASSWORD variable starting with NEXT_PUBLIC_.

4. VERIFY MEDIA
- Write scripts/verify_media: reports database rows with missing files, files on disk with no row, and checksum mismatches. Exit code non zero on any problem. Run it in CI on staging and after every import and deploy.

5. SECURITY AND WEBSITE STANDARDS
- Media server: only GET and HEAD, X-Content-Type-Options nosniff, no script execution in the media folder, uploads only through the signed upload endpoint with size, type and checksum validation, EXIF GPS stripped, ClamAV hook, cookieless media domain.
- Follow PROMPT.md 1.8 (security), 1.11 (user friendly) and 1.12 (website standards): accessible alt text required for every image in admin, no layout shift, fast mobile loading, clear error states.

6. DOCUMENTATION (same commit)
- Update README.md, the Change log in PROMPT.md, docs/MEDIA.md, docs/DATABASE.md and .env.example with exactly what changed and how to run it.

Deliver: files changed, the migration, exact output of scripts/verify_media, the hardcoded URL check, tests on real MySQL 8.4, lint, typecheck and build. Then wait for my review.
```

## Step 15: Diagnose and fix everything (run the site, find every bug)
```
STEP 15: DIAGNOSE AND FIX THE WHOLE WEBSITE. Read PROMPT.md sections 1.11 to 1.14 first.
Known bugs reported by the owner: (1) clicking a product opens the generic "This page couldn't load, A server error occurred" page; (2) the header logo shows as a broken image; (3) the hero image is a grey placeholder; (4) there is no loader anywhere. Do not guess. Reproduce, find the root cause from real logs, then fix.

A. START EVERYTHING AND REPRODUCE
1. Start MySQL, run migrations, seed or import products, start the media server, API and web with scripts/dev. If scripts/dev does not start the media server or does not fail clearly when something is down, fix that first.
2. Reproduce each bug. For the product click: capture the Next.js server log, the API log, and run curl against /api/v1/products and /api/v1/products/<slug> for a real slug. Report the exact root cause (API unreachable, wrong API_INTERNAL_URL, 500 from the API, a serialization error, bad media public_url, missing variants, slug encoding, and so on).
3. Check the logo files exist and load at /brand/... and through the bundled import, and that MEDIA_BASE_URL serves a real file. Report why the hero image is empty.

B. BUILD A SITE CRAWL TEST THAT CATCHES THESE
1. Playwright test web/tests/e2e/site-crawl.spec.ts: read the sitemap and the API, then visit every static route and every product, collection and guide URL (all pages of the shop). For each page assert: HTTP 200 or intended redirect, no console errors, no failed requests, no hydration warnings, every <img> has naturalWidth above 0, the header and footer logos are visible, exactly one h1.
2. Click test: from the shop page click the first 10 product cards and assert the product page renders its name, price, gallery and add to bag button. Test filters, search, pagination, add to cart, cart, checkout (Razorpay test mode), confirmation, each form, and admin login.
3. Link test: collect every internal link on every page, request it, fail on any 404 or 5xx. Include header, footer, breadcrumbs, product cards, pagination, policies and sitemap.
4. Run it at 1360 px and 390 px widths. Wire it into CI and into the Definition of done.

C. FIX
1. Fix every bug the crawl finds, root cause first.
2. Error handling: add app/error.tsx, app/global-error.tsx, route segment error.tsx where useful, and a branded not-found. Make the API client map 404 to notFound(), 4xx to a clear message, and 5xx or network errors to a friendly "temporarily unavailable" page with Retry, logging the digest and request id. Never show stack traces.
3. Loaders: add loading.tsx with layout matching skeletons for home, shop, collection, product, cart, checkout, guides and admin; Suspense streaming for slow sections; a top navigation progress bar; button loading states; image blur placeholders; no layout shift.
4. Defensive rendering: products with no variants, no media, no description, or odd slugs must still render without crashing. URL encode and normalize slugs.
5. Media: the logo and hero must render. Missing media shows a neutral placeholder and logs a warning, never a broken image.
6. Health: /api/v1/health checks the database and media root; web shows a clear developer message in development when the API is unreachable.

D. VERIFY AND REPORT
Run: scripts/verify_media, hardcoded URL check, API tests on real MySQL 8.4, web lint, typecheck, build, the crawl test, axe and Lighthouse. Deliver a table of every route and its status before and after, the root cause of each reported bug, screenshots of the product page, home page header and a loading state, and exact command output. Add docs/TROUBLESHOOTING.md (symptom, cause, fix). Update README.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 16: Superseded (do not run)
```
Step 16 (hash sharded media folders) is replaced by Step 22 (readable folder names code--name--date, one /media folder, fast media queries). If Step 16 was already built, run Step 22: it migrates the old layout and keeps old URLs working through aliases.
```

## Step 17: Fill every image slot and remove blank space
```
STEP 17: NO BLANK SPACE, EVERY IMAGE FROM MYSQL. Read PROMPT.md sections 1.2, 1.5, 1.14, 1.15 and 1.16 first.
Owner's screenshot: the "Often shot with" row shows two "PHOTO PENDING" cards, and at 2210 px wide the content stops about 250 px short of the right edge (not centered).

A. AUDIT (report before coding)
1. SQL report: count products with and without live media, list slugs with none, count media_assets by kind and status. Check that every product_media row points to a media_assets row whose file exists (scripts/verify_media).
2. List every place the UI can render an empty or placeholder image slot (product cards, related rows, gallery, hero, collections, guides, About, Studios, emails, feeds, OG images). Find why the two cards in the screenshot have no image.
3. Find why the layout is not centered at wide screens (Container usage, max-width without mx-auto, fixed widths, sections outside the Container).

B. PRODUCT PHOTOS (owner's own photos only)
1. Finish the catalog import of the owner's photos into the 1.15 layout (resumable, dry run first, run on a copy first). Match images to products by SKU or slug. Report products still without photos.
2. Products without a live image are excluded from shop, related rows, search, feeds and sitemap, and flagged in admin. Related and "Often shot with" rows only pick products that have images and always return a full row (fill from the same collection, then popular), or hide the row.

C. NON PRODUCT IMAGES (free commercial photos)
1. Add scripts/fetch_site_images: downloads a reviewed list of free commercial-use photos (Unsplash, Pexels or Pixabay) for hero, About, Studios, guides, collection banners and empty states into media/site/ through the media pipeline (main and thumb WebP per 1.23, blur placeholder), registers storage_key rows, and writes a media_credits row (author, source URL, license, date). The owner approves the list first. Never hotlink. Never use these for products.
2. Add alt text for every one. Show credits on a /credits page if the license asks for attribution.

D. LAYOUT FIXES
1. Use the shared Container everywhere, centered with equal padding at all widths up to 2560 px. Fix every section that breaks this.
2. Grids fill rows, cards use fixed aspect ratios, no empty strips, no half empty rows, no dead vertical gaps (compare to design/screens).
3. Remove the visible "photo pending" block from production. In development it may stay as a developer warning outside the customer UI.

E. VERIFY
- Playwright at 390, 768, 1360, 1920 and 2560 px on home, shop, product, collection, about, studios, guides, cart, checkout: no horizontal scroll, content centered within 2 px, no placeholder visible, no naturalWidth 0, no console errors.
- Run verify_media, the hardcoded URL check, lint, typecheck, build, the site crawl.
- Deliver the SQL report, before and after screenshots at 1360 and 2560 px, the list of products still without photos, the media_credits table, and exact command output. Update README.md, docs/MEDIA.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 18: Professional conversion pass and pagination fix
```
STEP 18: CONVERSION AND POLISH PASS. Read PROMPT.md sections 1.3, 1.10, 1.11, 1.12, 1.14, 1.16 and 1.17 first.
Owner's screenshot: the shop shows every page number (1 to 101) as buttons that wrap onto many rows. Page size is 6 with 593 products. This looks unprofessional and hurts conversion.

A. PAGINATION AND LISTING
1. Page size 24 desktop and 12 mobile. Build one reusable Pagination component with the windowed pattern from 1.17, accessible (nav landmark, aria-current, 44 px targets), anchors with real URLs, Previous and Next, "Showing X to Y of Z", and a mobile "Page N of M" plus "Load more" that still updates the URL. Offset pagination keeps a depth cap, keyset otherwise.
2. Filter changes reset to page 1, selections stay in the URL, removable chips and a clear all, result counts, back button restores scroll. Self canonical on paginated pages, noindex on filtered and sorted URLs.
3. Badges (Bestseller, New) come only from real data with thresholds in config. Remove any hardcoded badge. Hide a badge when data is missing.

B. FULL SITE AUDIT AGAINST 1.17
1. Walk home, shop, collection, product, cart, checkout, confirmation, studios, custom size, about, contact, FAQ, policies at 390, 768, 1360 and 1920 px. Produce a table: page, issue, severity, fix. Cover visual polish (spacing, alignment, type scale, image ratios, focus states, hover states), copy clarity, trust cues, friction, speed and any dead space.
2. Fix everything of high or medium severity in this step. List low items in docs/CRO.md as a backlog.

C. CONVERSION FEATURES (only what is true and data backed)
1. Trust strip, how it works, delivery estimate by PIN, size guide, returns and care summary, payment methods row, WhatsApp help on product and cart, sticky mobile Add to bag, search suggestions and a useful zero result page, related products that always have photos.
2. Consent aware funnel analytics per 1.17 and an admin "Funnel" screen showing step counts, drop off, conversion rate by source and device, top searches and zero result searches.
3. Feature flag and A/B helper with no layout flicker, off by default. Create docs/CRO.md with a test log template and the first three test ideas (hero headline, product page CTA text, free shipping message only if it is true).

D. VERIFY
- Playwright at the four widths: pagination on page 1, 6, 25 and last, filter plus pagination, back button, keyboard use; checkout flow in test mode; axe, Lighthouse mobile 90 or higher, CLS under 0.1.
- Run lint, typecheck, tests on real MySQL, build, site crawl, verify_media.
- Deliver the audit table, before and after screenshots of shop, home, product, cart and checkout at 390 and 1360 px, test and Lighthouse output. Update README.md, docs/CRO.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 19: Responsive pass for all devices
```
STEP 19: RESPONSIVE FOR ALL DEVICES. Read PROMPT.md sections 1.10, 1.11, 1.14, 1.16, 1.17 and 1.18 first.

A. SET UP THE MATRIX
1. Configure Playwright projects for every device and browser in 1.18 (Chromium, WebKit, Firefox) and a script npm run test:devices. Add automatic checks that run on every page: no horizontal scroll, no element wider than the viewport, no tap target under 44 px, body text 16 px or more, no overlap between sticky bars and the main content or form fields, no console errors, no image with naturalWidth 0.
2. Crawl every route (storefront, checkout, policies, admin) on every project and produce a table of failures before any fix.

B. FIX
1. Fix every failure, mobile first. Use fluid type (clamp), flexible grids, aspect ratio boxes, safe area insets, dvh units, fixed aspect ratio images with width and height set (thumb for cards, main for galleries, per 1.23), and touch friendly alternatives to hover.
2. Check these components on all sizes: header and mobile drawer, search, shop filters (bottom sheet on phones, sidebar on desktop), pagination, product gallery (swipe and zoom on touch, arrows on desktop), size selector, sticky add to bag, cart, checkout form and payment step, footer, forms, consent banner, floating WhatsApp button (must not cover the cart button, banner or fields), admin tables and forms (usable on a tablet, readable on a phone).
3. Inputs: correct types, inputmode and autocomplete, 16 px fields, the keyboard never hides the submit button.
4. Test 200 percent browser zoom, larger text size, landscape phones, slow 4G throttling, reduced motion.

C. VISUAL REGRESSION
- Store Playwright screenshot baselines of home, shop, product, cart, checkout, studios, about, contact for every project in the matrix. The suite fails on unexpected layout changes. Add it to CI.

D. VERIFY AND REPORT
- Run lint, typecheck, build, the site crawl, verify_media, axe and Lighthouse mobile (90 or higher) and desktop.
- Deliver: the before and after failure table, a grid of screenshots (one per device) for home, shop, product and checkout, and the exact command output. Update README.md, docs/RESPONSIVE.md (matrix, rules, how to add a device) and the PROMPT.md change log in the same commit. Then wait.
```

## Step 20: Assets and error handling
```
STEP 20: ASSETS AND ERROR HANDLING. Read PROMPT.md sections 1.14 and 1.19 first. Image formats, sizes and quality are owned by Step 24 and link previews by Step 23, so do not touch them here.

A. AUDIT (report first)
1. List every non media asset (fonts, icons, favicons, manifest icons, CSS, JS) with size, cache headers and source. List how errors are returned today by the API and shown on the web, with examples for 400, 401, 403, 404, 409, 422, 429, 500 and 503.

B. ASSETS
1. Self host fonts as woff2 with preload and font-display swap, generate favicons and manifest icons from the logo, hashed filenames with immutable cache headers, and write docs/ASSETS.md (every non media asset, source, license, size). Enforce the budgets in 1.19 in CI as warnings the owner reviews.

C. ERRORS
1. API: RFC 9457 problem details everywhere, stable error codes, request id header and logs, central handler, no internals leaked, field level validation messages.
2. Web: central error mapping to user messages, route boundaries, not found, offline and retry states, request id on 500 pages, Sentry without personal data.
3. Media serving: 404 handling with short cache, quarantine view in admin, alerts on failure rate (the pipeline jobs themselves are built in Step 24).
4. Tests: API error format tests, web error mapping tests, a Playwright test that a failing API shows the friendly retry page and never a stack trace.

D. VERIFY AND REPORT
- Run lint, typecheck, tests on real MySQL, build, site crawl. Deliver the audit table, sample error responses before and after, screenshots of the 404 and 500 pages, and exact command output. Update README.md, docs/ASSETS.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 21: Crafted icon system
```
STEP 21: CRAFTED ICON SYSTEM. Read PROMPT.md sections 1.2, 1.10, 1.16, 1.18 and 1.20 first.
Goal: replace thin generic icons and any empty "image" slots that are not product photos with one consistent set of crafted SVG icons in the brand style.

A. AUDIT
1. List every icon and decorative image slot in the site (header, trust strip, occasion and style tiles, how it works, empty states, footer, contact, forms, admin). Mark each as keep (functional UI icon), replace with crafted icon, or remove.

B. BUILD THE SET
1. Create web/src/icons/source with SVGs on a 48 px grid, duotone style from 1.20, using tokens and currentColor. Cover at least: occasions and styles (newborn, birthday, maternity, festival, Christmas, Janmashtami, boho, luxury, balloon, wings, curtain, vintage, texture, kids), trust and service (delivery, washable fabric, studio sets, custom size, secure payment, easy returns, WhatsApp support, 15 years, quality check), process (choose, size, delivered), empty states (no results, empty bag, no orders).
2. Start from MIT licensed free sets (Phosphor Duotone, Tabler, Lucide) recolored to the tokens, and draw original brand specific ones where no set has them. Record source and license for every icon in docs/ICONS.md.
3. Write scripts/build_icons: optimize with SVGO, validate (viewBox 48, no fixed colors except via variables, no external references, no scripts), generate a sprite and typed Icon component. Budget under 40 KB gzip. Add a development only page /dev/icons showing all icons at 16, 24, 48 and 96 px in light and dark backgrounds, removed from production builds.

C. APPLY
1. Replace the audited slots with the Icon component. Use them for category tiles, trust strip, how it works and empty states. Do not use icons in place of product photos. Keep lucide only for small UI controls (menu, search, close, chevrons).
2. Accessibility: decorative icons aria-hidden, meaningful icons with labels, color contrast checked, visible focus on interactive icons, 44 px targets, works at 200 percent zoom.
3. Responsive: icons scale with fluid sizes and never blur, align with text baselines, and do not cause layout shift.

D. VERIFY
- Tests: sprite build, no icon with fixed colors or external references, size budget, every icon name used exists. Playwright at 390 and 1360 px: icons render on home, shop, product, cart, studios, about, contact, 404.
- Run lint, typecheck, build, site crawl, axe and Lighthouse.
- Deliver: the audit table, a screenshot of /dev/icons, before and after screenshots of home and shop at 390 and 1360 px, and exact command output. Update README.md, docs/ICONS.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 22: Readable media folder names and media query performance
```
STEP 22: READABLE MEDIA FOLDERS AND FAST MEDIA QUERIES. Replaces any older media layout (including the hash shard layout from Step 16 if it was built). Read PROMPT.md sections 1.5, 1.6, 1.15 and 1.21 first.
Goal: folders are named with code, name and date so they are easy to identify, there is only one media folder inside the project, no folder is heavy to open, and media queries stay fast as data grows.

A. AUDIT (report first)
1. Print the current media tree (depth 3) and counts. List any media, storage, uploads or images folder outside /media. List the largest folders by entry count.
2. Report the media tables, column types, charsets, indexes, and run EXPLAIN on the media queries (primary image by product list, gallery by product, asset by storage_key).

B. NEW LAYOUT
1. Change the path builder in api/app/core/media_paths.py to the 1.15 layout and file names: products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/{original,derived}, collections, guides, site, videos, documents as written, with the file names from 1.15. Slug capped at 60, strict sanitising, collision handling, overflow folders at 1,000 entries (-02, -03). The date is fixed when the folder is first created and stored on the product so it never changes.
2. Update the importer, the upload endpoint, the pipeline, the admin media library and verify_media to use it. Add the naming pattern and the one media folder checks to verify_media.
3. Update scripts/media_reorganize to move the existing files from the hash shard layout (and any other old paths) to the new layout, in batches with a transaction per batch, dry run first, a before and after report, rollback support, and originals never deleted. Keep the old storage_key in a media_key_aliases table so cached or shared old URLs still resolve (nginx or API redirect, 301).
4. Remove every other media folder from the project (for example web/public media copies, media-storage, uploads). One folder only: /media. Update MEDIA_ROOT default, .env files, .gitignore, nginx and dev server config accordingly. Do not delete anything without listing it first and moving it into media/import/ or a clearly named backup folder outside the project root that I will review.

C. DATABASE PERFORMANCE (1.21)
1. Migration (reversible): storage_key to VARCHAR(255) ascii_bin with a unique index; composite index product_media (product_id, sort_order); products.primary_media_id with foreign key and backfill; remove redundant indexes.
2. Rewrite the list and detail queries to use primary_media_id and select only needed columns. No N+1.
3. Extend scripts/explain_queries with the media queries and seed 50,000 products and 500,000 media rows for the test. Fail on any full scan or any query over 50 ms. Report before and after timings.

D. TESTS AND VERIFY
- Unit tests: path builder (readable names, sanitising, 60 character cap, collisions, overflow, traversal attempts), alias redirects, product rename does not move folders. Integration test: import 3 sample products and check folder names, rows and URLs. A test that generates 5,000 products and proves no folder exceeds 1,000 entries.
- Run verify_media, explain_queries, the hardcoded URL check, lint, typecheck, tests on real MySQL, build and the site crawl.
- Deliver: the new tree (depth 3), the migration, the reorganize dry run report, EXPLAIN output before and after, and exact command output. Update README.md (media section and tree), docs/MEDIA.md, docs/DATABASE.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 23: Preview image for every URL and the WhatsApp number
```
STEP 23: LINK PREVIEWS FOR EVERY URL AND WHATSAPP NUMBER. Read PROMPT.md sections 1.4, 1.15, 1.19, 1.21 and 1.22 first.
WhatsApp number for the store: 9818535326 (India, +91).

A. AUDIT (report first)
1. List every route and URL type (static pages, product, collection, guides, policies, paginated, filtered, cart, checkout, confirmation, 404, admin). For each, show the current og and twitter tags and whether og:image exists, returns 200, is JPEG, is 1200x630 and its size.
2. Find every place the WhatsApp number or a wa.me link appears in the code (grep for digits and wa.me).

B. PREVIEW IMAGES
1. Build the preview generator in the media pipeline (Python, Pillow or similar, smart crop on the subject, brand tokens, Cormorant Garamond and Hanken Grotesk fonts, the logo) producing JPEG 1200x630 under 300 KB for each page type in 1.22. Store each as a media row with its own storage_key in the 1.15 layout (readable folder names). Static pages get fixed branded cards in media/site/.
2. Generate previews for all existing products, collections and guides in batches (dry run first, resumable), from the original photos. Regenerate automatically when photo, name, price or collection changes, and add an admin action "Regenerate previews". Previews are JPEG only and never come from the delivered WebP.
3. Add a central buildMetadata helper used by every page so no page can miss tags. Canonical, filtered and paginated URLs reuse the canonical page preview. Noindex pages still carry a valid preview.
4. Test: crawl every URL in sitemap.xml and the static routes, assert all tags in 1.22, image status 200, content type image/jpeg, 1200x630, under 300 KB, and a unique image per product and collection.

C. WHATSAPP NUMBER
1. Put the number only in web/src/lib/site-config.ts (display +91 98185 35326, digits 919818535326) and seed the API settings table from the same source (editable in admin settings). Create one helper whatsappLink(message) producing wa.me links with an encoded prefilled message (product name, size, page URL). Replace every other occurrence. Add a CI check that fails if the digits appear anywhere else in source.
2. Use it for: header button, floating button (must not cover cart button, consent banner or fields), product enquiry, cart help, contact page, footer, studio enquiry, custom size brief, order notifications, JSON-LD telephone.
3. Add WhatsApp share and copy link buttons on product and guide pages.

D. VERIFY
- Validate previews with the Facebook Sharing Debugger, LinkedIn Post Inspector, X card validator where available, and by pasting 5 real URLs into WhatsApp (one product, one collection, home, a guide, a policy). Report screenshots. Note that WhatsApp caches previews, so refresh with the Facebook debugger after changes.
- Run lint, typecheck, tests on real MySQL, build, site crawl, verify_media.
- Deliver: the audit table, the list of tags per page type, sample preview images (5 products, 2 collections, home, about), the grep proof for the number, and exact command output. Update README.md, docs/SEO.md, docs/MEDIA.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 24: Image pipeline, one format (WebP main and thumb), quality gate
```
STEP 24: IMAGE PIPELINE AND SINGLE FORMAT. Read PROMPT.md sections 1.5, 1.15, 1.19, 1.21 and 1.23 first. This step owns image formats, sizes, quality and the pipeline jobs. Resolution is the highest priority. Originals are never modified or deleted.
Goal: no duplicate copies of the same image. Per photo only: original (archive), one main WebP, one thumb WebP. JPEG previews and feed images are created by Step 23 and are the only allowed JPEGs.

A. AUDIT (report first)
1. Count files per photo today by format and width, total media size, and how much each format uses. Show 5 examples of the full file list for one photo. Compare a sample of 20 originals to their current outputs at the same width and report SSIM, PSNR and file sizes.
2. List every place that expects AVIF, JPEG or other widths (Picture component, srcset, next/image loader, OG tags, feeds, sitemap images, JSON-LD, admin, emails, verify_media, tests, nginx).

B. PIPELINE
1. Generator: main WebP at native width capped at 2560, never upscaled, quality 88 to 92 method 6, sRGB, EXIF GPS stripped, orientation correct; thumb WebP 480 px wide; blur placeholder stored as a base64 column in MySQL. SSIM quality gate 0.985 against the original resized to the same width: raise quality until it passes and record quality and SSIM per row; flag files that cannot pass. The pipeline must refuse to create a second format of the same photo.
2. Reliability: jobs are idempotent and resumable, write to a temp file then atomic rename, retry with backoff, record state in a media_jobs table (status, attempts, error code, message), and move corrupt, truncated, wrong MIME, too large or too small files to a quarantine state visible in admin. A failed job never leaves a half written file or a row pointing to nothing.
3. Migration: a script scripts/media_consolidate (dry run first, batches, resumable, rollback, run on a copy first) that, for each photo, keeps the original, keeps or builds the main and thumb WebP, repoints database rows, and moves every other derivative (AVIF, JPEG, extra widths) into media/tmp/consolidate-trash for my review. Do not delete anything. Preview JPEGs from Step 23 are left alone. Report disk saved and files per photo before and after. Keep media_key_aliases so old URLs resolve.
4. verify_media: every photo has exactly original, main and thumb; no duplicate formats; JPEG exists only as previews or feeds of primary photos; report the space saved.

C. FRONTEND
1. Replace the Picture component with one simple Image component: <img> with width, height, alt, lazy loading, blur placeholder. Cards, lists and admin tables use the thumb. Product gallery and zoom use the main. Remove all <picture>, AVIF and JPEG source logic and extra srcset widths. Fix every place that bypasses it.
2. Check every page type for visuals: shop, collection, product, related rows, cart, checkout, home, guides, admin. No blur or soft images, no layout shift.

D. TESTS AND VERIFY
- Tests: only WebP delivered per photo, no second format, no upscaling, quality gate, thumb width 480, blur placeholder column, EXIF stripping, atomic write after a forced crash, corrupt file rejection, alias redirects, a Playwright crawl that every image loads (naturalWidth above 0) on desktop and mobile.
- Test in Chrome, Safari (iPhone), Firefox and Edge.
- Run lint, typecheck, tests on real MySQL, build, site crawl, verify_media.
- Deliver: the audit table, the consolidate dry run report (files per photo before and after, total GB saved), side by side screenshots at 100 percent zoom of 5 photos (original vs main WebP), and exact command output. Update README.md, docs/MEDIA.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 25: Full functional QA and bug fix (every feature must work)
```
STEP 25: FULL FUNCTIONAL QA AND BUG FIX. Read PROMPT.md sections 1.8, 1.11, 1.14, 1.19 and 1.24 first.
Owner's screenshot: on /custom the form shows the raw API reply ({"type":"urn:backdrop:error:validation_error",...,"field":"body.phone","message":"String should have at least 8 characters"}) because the phone field only contains the prefilled "+91". Cause found by reading the code: the forms call fetch() directly and print res.text(), bypassing lib/error-map.ts. The same pattern exists in contact-form.tsx, studio-enquiry-form.tsx, custom-brief-form.tsx, checkout-view.tsx (line about res.text() on checkout failure) and product-purchase-panel.tsx (add to bag). It is a systemic bug, not one form.

A. FIX THE KNOWN CLASS OF BUGS FIRST
1. Route every browser API call through api-client (add typed functions for enquiries, cart, checkout, suggest, marketing events). Remove direct fetch() calls to API routes from components. Add a lint or CI check for it (1.24).
2. Build one shared Form helper and field error component: per field messages from the 422 errors array, aria-invalid, focus on the first invalid field, summary message, 429 wait message, 5xx friendly message, loading and success states, no raw body ever rendered. Apply to every form: contact, studio enquiry, custom brief, checkout (address, phone, email, PIN), newsletter or lead capture if present, admin forms, login, 2FA, review forms.
3. Shared phone and field validation per 1.24 (zod on web, same rules in Pydantic), normalizing Indian numbers to +91XXXXXXXXXX, rejecting the bare prefix with "Enter your 10 digit WhatsApp number". Same for email, PIN, size and date fields.

B. FEATURE MATRIX (test every row end to end on real MySQL, desktop and mobile)
Build docs/QA_MATRIX.md with one row per feature: steps, expected result, test file, status (pass or fail). Cover at minimum:
- Browse: home, header and footer links, search with suggestions and zero results, shop filters (occasion, style, price, size), sort, windowed pagination, collection pages, product page (gallery swipe and zoom, size select, price update, delivery by PIN, share, WhatsApp link with prefilled text).
- Cart and checkout: add to bag, change quantity, remove, empty cart, coupon valid and invalid, guest checkout, address and PIN lookup, order summary with GST, Razorpay test payment success, failure, cancel, webhook marks paid once (idempotent), invoice PDF downloads, confirmation page, order status page.
- Forms: contact, studio enquiry, custom size brief (including the screenshot case with only +91, a valid number, an invalid number, a server down case), each saves to MySQL, notifies the owner, and shows a clear success state.
- Content pages: studios, custom, about, contact, FAQ, policies, guides, 404, 500, sitemap.xml, robots.txt, feeds, llms.txt, RSS.
- Media and previews: every image loads (naturalWidth above 0), thumb on cards and main in gallery, og and twitter image is a valid JPEG on every URL, WhatsApp number comes only from site-config.
- Admin: login with 2FA, recovery code, lockout, every CRUD screen (products, variants, collections, media upload with alt text, orders and allowed status changes, enquiries, reviews, redirects, coupons, customers, settings, users), permission matrix per role, audit log entries, logout.
- Cross cutting: loaders and skeletons, error boundaries, offline and slow API states, double submit protection, keyboard navigation, consent banner blocking tags until accepted, analytics events with event_id, cookies and CSRF.

C. RUN AND FIX
1. Run the whole matrix with Playwright (Chromium, WebKit, Firefox; 390 px and 1360 px) plus API tests on real MySQL 8.4. Record every failure with steps, expected, actual, screenshot, log line and request id.
2. Fix every failure at the root cause, add a regression test for each, and rerun until the matrix is all pass. Do not skip, mark flaky, or weaken a test to pass.
3. Run a log review of API and web server logs during the run: zero unhandled exceptions, zero 5xx, zero console errors, zero failed network requests that are not intentional test cases.

D. VERIFY AND REPORT
- Run lint, typecheck, API tests on real MySQL, web tests, build, site crawl, verify_media, hardcoded URL check, the fetch check from 1.24. Axe and Lighthouse once at the end on the production build, saved outside git.
- Deliver: the completed docs/QA_MATRIX.md, the failure list with root causes, before and after screenshots of the custom size form with an empty phone, an invalid phone and a valid phone, the number of tests added, and exact command output. Update README.md, docs/TROUBLESHOOTING.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 26: Share links (clickable https URL, preview image, standards)
```
STEP 26: SHARING. Read PROMPT.md sections 1.4, 1.8, 1.22, 1.24 and 1.25 first.
Known bug: "Share on WhatsApp" in components/ui/share-buttons.tsx uses whatsappLink(), which builds a chat link to the store's own number, so the customer's share goes to the store instead of a friend. Other gaps: the URL is appended after a colon at the end of a sentence, copy link fails silently without clipboard permission or on non secure origins, no native share, no feedback for screen readers, and no proof the shared link shows a preview.

A. AUDIT (report first)
1. List every share or copy link control and which pages show it. Show the exact URL each one produces in production mode (scheme, host, path, query, hash).
2. Fetch 5 shareable URLs (a product, a collection, a guide, home, an order confirmation) with curl using the WhatsApp, facebookexternalhit and Twitterbot user agents and report status, redirects, og:image URL, image content type, size and time.

B. BUILD
1. Create web/src/lib/share.ts per 1.25 (canonical https URL, targets, message formats, constants for external endpoints) and rebuild ShareButtons on it: native share first when supported, WhatsApp (wa.me/?text= with no number, URL alone on the last line), Facebook, Telegram, X, Email, Copy link with fallback and aria-live status. Keep the store contact buttons on whatsappLink().
2. Enforce https and one canonical host: http to https 301 redirect, www or non-www redirect, HSTS, canonical tag matches the share URL. Fail the production build if the site URL is not https.
3. Add ShareButtons to collection and order confirmation pages as well as product and guide pages. Not on cart, checkout, admin or noindex pages.
4. Make sure previews work: server rendered tags (1.22), absolute https og:image JPEG, no cookie or login needed, robots.txt and any bot protection allow the preview bots, fast response. Add the share analytics event (consent aware).
5. Accessibility and responsive: 44 px targets, labels, keyboard use, focus states, layout at 320 to 2560 px, no overlap with the sticky add to bag bar or floating WhatsApp button.
6. Share panel preview card per 1.25 (preview image, title, description, clickable https URL) and the no dummy content check: write scripts/check_no_dummy, run it over source and over the crawled HTML, fix every hit, and add it to CI.

C. TESTS AND VERIFY
- Unit and Playwright tests from 1.25 (URL building, WhatsApp share has no store number and the URL is the last line, each target opens the correct URL, copy fallback, native share shown only when supported).
- A crawl that fetches every shareable URL with WhatsApp, Facebook and Twitter user agents and asserts 200, tags and a valid JPEG preview.
- Run lint, typecheck, build, the hardcoded URL check, site crawl.
- After deploy to the public https staging site: paste a product, a collection and a guide URL into WhatsApp, Telegram and the Facebook Sharing Debugger and send me screenshots of the preview cards. Remind me that WhatsApp caches previews, so changed pages need a re scrape.
- Deliver: the audit table, before and after of the WhatsApp share URL, test output, and screenshots. Update README.md, docs/SEO.md and the PROMPT.md change log in the same commit. Then wait.
```

## Step 27: Customer login, registration and account area
```
STEP 27: CUSTOMER ACCOUNTS. Read PROMPT.md sections 1.8, 1.11, 1.14, 1.24 and 1.26 first. Customer accounts are separate from admin accounts and never reuse admin code paths or cookies.
A. AUDIT (report first)
1. What exists today for customers (tables, endpoints, cart and order ownership, guest checkout). List what must change so guest orders can link to an account later.
B. API
1. Tables (Alembic, reversible): customers (email unique, email_verified_at, name, optional phone, password_hash nullable, marketing_consent_at, consent_version), customer_sessions, login_codes (hashed, expiry, attempts), customer_addresses, shortlists and shortlist_items, back_in_stock_requests, recently_viewed (or client side with sync), data_export_requests.
2. Endpoints under /api/v1/account: request code, verify code, magic link, optional password set and login, refresh, logout, logout all, sessions list, profile get and update, addresses CRUD, orders list and detail with invoice download, shortlist CRUD and public share view, back in stock request, delete account, export data. All with the security rules in 1.26, problem details errors, request ids, rate limits and audit of security events.
3. Link guest orders to the account after email verification (same verified email). Never expose another customer's data (ownership checks on every query, tests for it).
C. WEB
1. Header account control, sign in page and modal (email, code, resend timer, friendly errors), optional password, after purchase "save your details" offer, account area routes with loaders and error boundaries, mobile first. Our own design and wording from the brand tokens, not copied from any other store.
2. Consent: separate unticked marketing checkbox, privacy notice link, consent version logged. Data export and delete account screens with confirmation.
3. Email templates (code, new device notice, order linked, deletion confirmation) in plain language, sent through one mail service configured by env (no secrets in git).
D. TESTS AND VERIFY
- API tests on real MySQL: code expiry, single use, lockout, enumeration safety, ownership isolation, session rotation, CSRF, deletion and export, guest order linking. Playwright: sign in with a code (test mail sink), view orders, add address, shortlist, sign out, delete account, at 390 and 1360 px.
- Run lint, typecheck, build, crawl, content integrity check. Deliver the endpoint list, screenshots, test output. Update docs/ACCOUNTS.md, README.md, the PROMPT.md change log. Then wait.
```

## Step 28: Competitor gap review and original features
```
STEP 28: FEATURE GAP CLOSURE WITH OUR OWN IDENTITY. Read PROMPT.md sections 1.2, 1.3, 1.17, 1.25, 1.26 and 1.27 first. Reference site for features and workflow only: backdropindia.in. Do not copy any text, image, layout, naming, colors, icons or code. The owner has not decided on cash on delivery or tiered bulk discounts, so build them behind admin switches that are OFF by default.
A. REVIEW (write docs/COMPETITOR_REVIEW.md first)
1. Visit the reference site and list every feature and workflow: navigation, search, filters, sort, product cards, quick add, product page, size selection, delivery check, cart, checkout, payments, account, wish list, back in stock, recently viewed, reviews, FAQ, policies, blog, newsletter, promo bar, popups, shoppable videos, set builder, footer and trust items. For each: what it does, whether we have it, decision (build, skip, do differently), and our different approach.
2. List the faults to avoid (visible template errors, zero or blank prices, empty modules, sold out items filling the grid, claims we cannot prove).
B. BUILD (only what the review marks as build)
1. Shortlist: save designs, share a link with a client over WhatsApp, with preview image and https link per 1.25.
2. Shoot Planner: pick the shoot type, enter the wall or room size, get suggested backdrop sizes and designs with an explanation. Original flow and wording.
3. Back in stock request (email, with consent), recently viewed (only shows when it has items), quick add with size picker on cards, newsletter with double opt in, reviews page with verified reviews only, guides, FAQ, rotating promo bar fed only by real dated offers in admin, a single polite first order offer popup (consent aware, once per visit, easy to close, no dark patterns).
4. Optional switches in admin settings, off by default: cash on delivery with a maximum order amount, tiered bulk discount. Both must show clear totals and rules before payment.
5. Hide sold out products from default listing order (show them last or behind a filter) and never show empty modules.
C. TESTS AND VERIFY
- Playwright flows for each new feature, content integrity crawl, a11y and responsive checks, tests on real MySQL.
- Deliver docs/COMPETITOR_REVIEW.md, screenshots of each new feature at 390 and 1360 px, and exact command output. Update README.md and the PROMPT.md change log. Then wait.
```

## Step 29: Regression baseline and smoke suite (run first, before Step 30)
```
STEP 29: REGRESSION BASELINE. Read PROMPT.md sections 1.14, 1.24, 1.25 and 1.29 first. Do not change features in this step. It only measures and protects what exists.
A. BASELINE
1. Build the current app and run every existing test, lint and typecheck. Record pass and fail counts. Do not fix anything yet except what blocks running.
2. Generate docs/QA_BASELINE.json: all public routes, all API endpoints (from the OpenAPI schema), all admin routes, test counts, build sizes per page, console errors, broken images, broken links, and Playwright screenshots of every page type at 390 and 1360 px stored under tests/baseline.
B. SMOKE SUITE
1. Create tests/smoke with the permanent flows listed in 1.29 (public, cart and checkout with test payment, share, search, forms, account, admin login with 2FA, admin edit then public change, media upload, sitemap, preview tags). Run on a real MySQL test database with seed data. Each test has clear names and failure messages.
2. scripts/compare_baseline: compares a new run to the baseline and fails on any lost route or endpoint, any newly failing test, an unexpected screenshot change, a bundle growth over 10 percent, any new console error or broken link or image. Wire into CI and into the Definition of done.
C. REPORT
- List every failing test, bug and console error found now, ranked by customer impact, with the root cause for each. Fix only blockers needed for the suite to run. Update README.md and the PROMPT.md change log. Then wait.
```

## Step 30: Admin content management (everything customers read is editable)
```
STEP 30: ADMIN CONTENT MANAGEMENT. Read PROMPT.md sections 1.5, 1.8, 1.14, 1.17, 1.24, 1.25 and 1.28 and 1.29 first. Step 29 must be done. Take the baseline first, and the step is rejected if any old feature stops working or any smoke test regresses.
A. AUDIT (report first, no code)
1. Crawl every public page and list every piece of text, number, image, link, menu item, banner, badge and setting a customer sees. For each: where it comes from today (database, config file, component code), and whether admin can edit it. Output docs/CONTENT_MAP.md with columns: page, element, source today, admin editable (yes or no), target content type.
2. List hardcoded content found in components (marketing text, FAQs, policies, trust numbers, menus, footer, homepage sections, promo bar, WhatsApp number, social links, shipping text).
B. BUILD
1. Content model per 1.28 (Alembic, reversible, backward compatible): site_settings (typed key and value groups), menus and menu_items, pages (rich text, SEO, status, version history), homepage_sections (type, order, visible, payload JSON validated per type), banners (placement, dates, image, link), faqs, testimonials, trust_stats (value, label, last_verified), policies, guides, redirects, message_templates, feature_flags. Draft and published, scheduled publish, version history with restore, soft delete, audit log.
2. Move every hardcoded item found in A into the database through a seed migration with the current text as the first published version, so the site looks identical after the move. Components read from the content API with cached fetch and tag revalidation. Missing content hides the section, never shows dummy text (1.25).
3. Admin screens for each content type with the usability standard in 1.28: list with search, filter, sort, pagination, bulk actions, status, add, edit, duplicate, archive, soft delete with 30 day restore, drag and drop ordering, media library picker with required alt text, preview and view on site, autosave drafts, unsaved changes warning, inline validation, friendly errors. Role permissions per content type.
4. Settings screens: store details, WhatsApp number (the only editable source of truth, replacing the constant in site-config but keeping a safe fallback), social links, shipping and return windows, free shipping threshold, feature switches (COD, bulk discount, popup, accounts, reviews), SEO defaults.
5. Product and collection management confirmed complete: all fields, multiple photos with ordering and primary image, sizes and prices, stock, badges (data backed only), SEO fields, bulk edit, CSV import and export, duplicate product, archive. Existing product, order, enquiry, review and customer admin features must keep working exactly as before.
6. Cache and speed: admin save clears the right tags and the public page shows the change within seconds without a rebuild. Public pages stay server rendered with correct metadata. No extra client JS for content that can render on the server.
C. TESTS
- API tests on real MySQL for every content type (create, update, delete, restore, versioning, scheduling, permissions per role, validation, audit entries, cache tag clearing).
- Playwright: for each content type add, edit, reorder, hide, delete and restore in admin, then confirm the public page changes and the old design is unchanged; settings change (WhatsApp number, promo bar) reflects in header, footer, share and enquiry links; role checks (content role cannot touch orders; support role cannot edit settings).
- Visual check: screenshots before and after the content move must match within tolerance.
D. VERIFY AND REPORT
- Run lint, typecheck, full tests, smoke suite, compare_baseline, crawl, content integrity check (1.25). Deliver docs/CONTENT_MAP.md with every row now editable, the baseline vs after table, a list of what got better with numbers, screenshots of each admin screen at 1360 and 390 px, and exact command output. Update docs/ADMIN.md, README.md and the PROMPT.md change log. Then wait.
```

## Step 31: Hero slider with action buttons
```
STEP 31: HERO SLIDER. Read PROMPT.md sections 1.2, 1.17, 1.18, 1.20, 1.23, 1.25, 1.28, 1.29 and 1.30 first. Take the Step 29 baseline first. Do not remove or change anything else on the home page.
A. AUDIT (report first)
1. Show how the home hero is built today (component, data source, image, chips, price tag) and its measured LCP, CLS and JS size at 390 and 1360 px.
B. BUILD
1. Create the hero slider component per 1.30: slides, arrows, dots, chips as tabs, swipe, keyboard, scroll snap, and the three buttons inside every slide (View backdrop, Quick add with size picker, Ask on WhatsApp with a message and canonical https URL). Labels stay on one line with the arrow inside the button.
2. API and admin: hero_slides table (Alembic, reversible), public endpoint returning only valid slides (live price and stock, primary photo, canonical URL), admin screen to add, edit, reorder by drag and drop, schedule, show or hide, and a switch for auto advance and for the slider itself. Default to featured in stock products when no slides are set. Full 1.28 admin standard: preview, soft delete, audit log, cache tag clearing.
3. Quick add uses the existing cart API and error handling (1.24). Never break existing add to bag, cart count or WhatsApp links.
4. Accessibility, performance and analytics exactly as in 1.30. Respect prefers-reduced-motion.
C. TESTS
- Playwright at 390, 768 and 1360 px: swipe, arrows, keys, chip sync, buttons (View goes to the product page, Quick add changes the bag count, WhatsApp link opens wa.me with the product name and https URL), single slide fallback, reduced motion, no console errors, no layout shift, no broken images.
- axe checks on the slider, and a test that slides with archived, out of stock or photo-less products are skipped.
- Compare LCP, CLS and home JS size against the baseline in A: LCP must not get worse and JS grows at most 15 KB gzipped.
D. VERIFY AND REPORT
- Run lint, typecheck, tests, smoke suite, compare_baseline, crawl, content integrity check. Deliver before and after screenshots at 390 and 1360 px, the metrics table, the admin screens, and exact command output. Update README.md and the PROMPT.md change log. Then wait.
```

## Step 32: Hero slider v2 (whole hero block slides)
```
STEP 32: HERO SLIDER V2. Read PROMPT.md sections 1.2, 1.18, 1.23, 1.25, 1.28, 1.29, 1.30 and 1.31 first. Take the baseline (Step 29) first. Do not break the current slider, quick add, WhatsApp buttons, admin hero slides, or anything else on the home page.
A. AUDIT (report first)
1. Show how the home hero is built today: which part sits inside the HeroSlider component and which is static. Confirm the headline, paragraph, buttons and stats are static and only the right image card changes. Report LCP, CLS and JS size at 390 and 1360 px.
B. BUILD
1. Change the slider so the whole hero block (eyebrow, headline with accent word, paragraph, buttons, image card, price tag, caption, chips) is the slide per 1.31. Keep the trust stats outside the slider. All slides in one grid stack so height never jumps. Server render slide 1 (the only h1).
2. Extend hero_slides (Alembic, reversible, additive): eyebrow, headline, accent_word, description, primary_label, primary_link, secondary_label, secondary_link, show_quick_add, show_whatsapp, image_caption. Backfill existing slides from their current title and short line so nothing disappears. Keep every existing column and API field.
3. Admin: update /admin/hero-slides with the new fields, live preview of the whole hero at desktop and mobile, drag and drop order, schedule, duplicate, soft delete with restore, link validation, accent word must exist in the headline, character limits that keep text on 2 to 3 lines. 1.28 admin standard applies.
4. Seed the first slide with the current hero text so the page looks the same before and after. Add 2 to 4 sample slides using real in-stock featured products only when I ask; do not invent offers or claims.
5. Controls, keyboard, swipe, ARIA, reduced motion, analytics events exactly per 1.30 and 1.31. Auto advance stays off unless switched on in admin.
C. TESTS
- Playwright at 390, 768 and 1360 px: whole block changes together, chips stay in sync, each button works (primary, secondary, quick add changes bag count, WhatsApp link has product name and https URL), fallback with zero slides, one slide hides controls, long headline does not overflow or jump the layout, keyboard and swipe, axe clean, no console errors, CLS 0.
- Compare LCP, CLS and JS against the baseline: LCP not worse, JS growth at most 15 KB gzipped. Run smoke suite and compare_baseline.
D. VERIFY AND REPORT
- Deliver before and after screenshots at 390 and 1360 px for slide 1 and slide 2, the metrics table, admin screens, and exact command output. Update README.md and the PROMPT.md change log. Then wait.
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
- 2026-12-26: Vercel deployment fix: added structured `logServerFetchError` and visible Retry states on home, shop, collection, and product pages; unified `next.config.ts` and `env.ts` media env handling with strict production localhost/non-HTTPS build & runtime rejection (no hardcoded `media.backdropimperia.com` prod fallback); added serverless-safe `NullPool` / small pool + timeouts in `database.py`; added protected `GET /api/v1/health/deep` and `scripts/check_deploy.py`; wrote `docs/VERCEL_DEPLOY.md` and updated `.env.example`.
- 2026-12-25: Prepared codebase for Vercel + cloud MySQL + S3/R2 deployment: added PyMySQL TLS/SSL config (`MYSQL_SSL_REQUIRED`, `MYSQL_SSL_CA`) in `api/app/core/config.py` and `api/app/core/database.py`, added missing `boto3`, `python-multipart`, and `qrcode` to `api/requirements.txt`, and exported a fresh local MySQL dump (`6.53 MB`) outside git.
- 2026-12-23: Added shared `web/src/lib/favourites.ts` (`localStorage` + best-effort shortlist sync), added the live **`Favourites (M)`** tab inside `RecentlyViewedStrip`, and enabled **`+ Add`**, **`Buy`**, and **`Favourite` (Heart)** on every `ProductCard`, **Often shot with**, **Recently viewed**, and the **Product Detail page**.
- 2026-12-23: Added section `1.32` (permanent work records rule) and created `docs/WORK_LOG.md` capturing the full chronological history of Steps 1 to 32 plus the product page conversion upgrade and card `Add`/`Buy` actions.
- 2026-12-23: Upgraded `/product/[slug]` with honest dynamic conversion features (quantity stepper + `Buy now`, real MySQL active coupon cards with copy + real `ends_at` countdown via `GET /api/v1/coupons/active`, live PIN delivery date/fee estimator via `GET /api/v1/shipping/estimate`, 2x2 duotone trust grid, 2-column Description + Specifications table, collapsible accordions, optional video strip, verified-only reviews via `?product_slug=`). Excluded deceptive fake viewer counts, fake resetting countdowns, fake cashback/certifications, and fabricated reviews per honest-commerce rules and 1.27.
- 2026-12-21: Completed Step 32 Hero Slider v2 (1.28, 1.29, 1.30, 1.31): `0013_hero_slides_v2` migration (tested UP/DOWN/UP on MySQL, additive + backfill), `HeroSlide` v2 fields + safe-link & accent-word validation + duplicate endpoint, whole-block CSS grid-stack `HeroSlider` (only Slide 1 renders `<h1>`, trust stats stay outside slider, mobile image-first stacking, short fade+rise transition respecting `prefers-reduced-motion`, CLS `0`), `/admin/hero-slides` with live Desktop/Mobile preview + Duplicate + character counters, `api/tests/test_hero_slides_step32.py` (`2/2`), and `web/tests/e2e/hero-slider-step32.spec.ts` (`5/5` incl. axe).
- 2026-12-21: Added 1.31 and Step 32 (hero slider v2): the whole hero block (text, buttons, image, chips) slides together, per-slide copy and buttons in admin, one grid stack so no layout shift, first slide is the only h1. Supersedes the image-only part of 1.30.
- 2026-12-21: Added 1.30 (hero slider standard: manual first, chips as tabs, action buttons in every slide, admin managed, accessible, no layout shift) and Step 31.
- 2026-12-21: Added 1.28 (everything customers read is managed from admin, with usability standard), 1.29 (no regression, additive only, baseline gate, permanent smoke tests) and Steps 29 (regression baseline and smoke suite) and 30 (admin content management with content map, seed migration and tests).
- 2026-12-21: Added 1.26 (passwordless customer accounts, DPDP consent), 1.27 (original identity rule for competitor reviews) and Steps 27 (customer accounts) and 28 (competitor gap review and original features). Share rules stay in 1.25 and Step 26.
- 2026-12-21: Merged the two sharing drafts into one 1.25 and one Step 26 (clean canonical https URL, wa.me share without the store number, preview card, copy fallback, Pinterest on product and collection pages, no dummy or blank content check). Removed the duplicate sections.
- 2026-12-21: Added 1.25 sharing standards and Step 26. Fixed rule: WhatsApp share must use wa.me/?text= without the store number (the share button was opening a chat with the store itself). URL on its own last line, https only, canonical host, preview bots allowed, copy fallback, native share.
- 2026-12-21: Implemented Step 25 Full Functional QA & Bug Fix (fixed systemic raw JSON form error bug via `api-client.ts`/`admin-client.ts` + hardened `error-map.ts`, added shared Zod + Pydantic Indian phone normalization rejecting bare `+91`, fixed API enquiry/order `whatsapp_url` to read MySQL `site_settings`, added `scripts/check_direct_fetch.py` CI gate, `docs/QA_MATRIX.md`, `docs/TROUBLESHOOTING.md`, `api/tests/test_validation_step25.py`, and `web/tests/e2e/qa-forms-and-flows.spec.ts` `4/4` passed).
- 2026-12-21: Added 1.24 (all API calls through api-client, no raw error text in the UI, shared validation, phone normalization) and Step 25 (full functional QA matrix and bug fix). Reason: custom size form showed raw JSON validation error; same pattern found in contact, studio, checkout and add to bag.
- 2026-12-20: Second consolidation pass: removed leftover conflicts (media_variants index example, grey placeholder rule in 1.2 versus 1.16, srcset in 1.18 and Step 19 versus the single image rule in 1.23, lucide-only icon rule versus 1.20) and marked superseded change log entries.
- 2026-12-20: Consolidated the prompt to remove conflicts and duplicates. Single owners: formats and sizes (1.23, Step 24), folders (1.15, Step 22), database speed (1.21, Step 22), previews and WhatsApp (1.22, Step 23), assets and errors (1.19, Step 20). Step 16 marked superseded, Step 20 narrowed, Steps 3, 14 and 17 corrected, run order added. Older entries below are history only, the rules above are authoritative.
- 2026-12-20: Added 1.23 and Step 24: one delivered format (WebP), per photo only original, main and thumb; JPEG only for link previews and feeds on primary photos; AVIF, JPEG and extra widths removed. Replaces the format and width rules in 1.5, 1.19 and Step 20.
- 2026-12-20: Added 1.22 (preview image and full social tags for every URL, WhatsApp number 9818535326 in one place with a link helper) and Step 23.
- 2026-12-20: Replaced the hash shard media layout (1.15) with readable folders named code--name--date under month folders, exactly one /media folder, added 1.21 media database performance (ascii_bin keys, primary_media_id, explain checks) and Step 22. Step 16 layout is superseded.
- 2026-12-20: Added 1.20 crafted SVG icon system and Step 21 (duotone brand icons for categories, trust and steps, license record, never replacing product photos).
- 2026-12-20: Added 1.19 (image quality gate, asset and error standards) and Step 20. (Superseded in part: formats are WebP only, see 1.23 and Step 24.) Corrected 1.5 widths in practice: sizes now follow 1.19.
- 2026-12-20: Added 1.18 responsive and device standards and Step 19 (device and browser matrix, automatic layout checks, visual regression).
- 2026-12-20: Added 1.17 conversion standards and Step 18 (windowed pagination, 24 per page, data backed badges only, full audit, funnel analytics, A/B helper). Reason: shop showed 101 page buttons.
- 2026-12-20: Added 1.16 (no blank space, no empty image slots, products without photos hidden, free stock only for non product areas with license records, centered layout) and Step 17.
- 2026-12-20: Implemented Step 8 Admin Panel (`0005_admin_v2`, 4-role RBAC matrix, TOTP QR + 10 hashed recovery codes, refresh rotation with family reuse detection, double-submit CSRF, sanitized before/after audit log, 14 responsive admin screens, sharded multipart uploader, `scripts/create_owner`, `api/tests/test_admin_v2.py`, `web/tests/e2e/admin-v2.spec.ts`, `docs/ADMIN.md`).
- 2026-12-20: Expanded Step 8 (admin panel): roles and permission matrix, recovery codes, refresh reuse detection, media library using the 1.15 layout, full screen list, tests, docs/ADMIN.md.
- 2026-12-20: Implemented Step 16: top-level sharded `/media` layout (`MEDIA_ROOT=./media`), `api/app/core/media_paths.py` using `sha256(public_id.lower())[:2]` (256 buckets, avoiding ULID `01` collision), migration `0004_media_assets_indexes`, `scripts/media_reorganize`, `scripts/media_find`, `scripts/media_move`, extended `scripts/verify_media` folder health checks, updated Nginx configs, and `api/tests/test_media_structure.py`. (Superseded by Step 22.)
- 2026-12-20: Added 1.15 (media folder inside the project, separate, sharded, DB is the search index) and Step 16 (media structure, reorganize, find and move scripts). (Superseded by Step 22.)
- 2026-12-20: Added 1.14 runtime verification rule (nothing is done until the site crawl passes, loaders and error boundaries required) and Step 15 (diagnose and fix whole site). Reported bugs: product click server error, broken logo, empty hero, no loaders.
- 2026-12-20: Every stored file gets a database row with a relative storage_key; two dedicated URL files (api urls.py, web urls.ts) are the only place URLs are built; added scripts/verify_media reconciliation.
- 2026-12-20: Added sections 1.11 (user friendly UX standards, security versus usability rules), 1.12 (website standards, India e-commerce compliance, observability), 1.13 (documentation rule), and the final review prompt.
- 2026-12-20: Added Step 14, single source for URLs and APIs, relative media paths, MySQL growth standards, Shopify import.
- 2026-12-20: Removed Docker, Redis and MinIO. Native setup, storage adapter (local or s3).
- 2026-12-20: Added audit fixes prompt (tests on real MySQL, page caching, remove dev routes, design comparison).
- 2026-12-20: Initial master prompt with 13 steps.