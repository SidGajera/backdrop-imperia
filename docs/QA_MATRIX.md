# Step 25 Functional QA Matrix

Verified against live MySQL 8.4, FastAPI (`http://127.0.0.1:8000`), and Next.js standalone production build (`http://localhost:3000`).

## Bugs Found & Root Causes Fixed in Step 25

| # | Area | Root Cause | Fix | Regression Test |
| --- | --- | --- | --- | --- |
| 1 | `/custom`, `/contact`, `/studios`, `/checkout`, `/product/[slug]` | Components called `fetch()` directly and rendered `await res.text()`, dumping raw RFC 9457 JSON (`urn:backdrop:error:validation_error`) on 422 errors | Routed all 14 browser API calls through `web/src/lib/api-client.ts` and `admin-client.ts`, added `scripts/check_direct_fetch.py` CI gate, hardened `error-map.ts` | `qa-forms-and-flows.spec.ts`, `scripts/check_direct_fetch.py` |
| 2 | Phone / field validation | Bare `+91` prefix bypassed client validation and hit Pydantic `min_length=8` | Added shared Zod (`web/src/lib/validation.ts`) + Pydantic (`api/app/core/validation.py`) normalization to `+91XXXXXXXXXX` rejecting bare prefix with `"Enter your 10 digit WhatsApp number."` | `api/tests/test_validation_step25.py`, `qa-forms-and-flows.spec.ts` |
| 3 | API enquiry & order WhatsApp links | `build_owner_whatsapp_link()` and `_build_whatsapp_order_url()` read only empty `.env` `owner_whatsapp_number`, producing `https://wa.me/?text=...` without store number | Updated `api/app/integrations/notifications.py`, `api/app/routers/enquiries.py`, and `api/app/services/commerce.py` to resolve `whatsapp_number` from MySQL `site_settings` (`+91 98185 35326`) | `qa-forms-and-flows.spec.ts` (`/wa\.me\/919818535326/`) |
| 4 | Legacy SQLite enquiry test fixture | `api/tests/test_enquiries.py` runs Alembic `0005_admin_v2` against SQLite which lacks `ALTER TABLE ADD CONSTRAINT` | Documented as follow-up (all project tests run on real MySQL 8.4 per `PROMPT.md` 1.1) | Noted below |

## Feature Matrix

| Category | Feature | Test / Script | Status |
| --- | --- | --- | --- |
| Browse | Home, header & footer links, logo visibility, H1 | `web/tests/e2e/site-crawl.spec.ts` (`1360px` & `390px`) | Pass |
| Browse | Shop browse, product click, filters, sort, pagination | `site-crawl.spec.ts`, `qa-forms-and-flows.spec.ts` | Pass |
| Browse | Search suggestions via `api-client.suggestProducts` | `scripts/check_direct_fetch.py`, `web` build | Pass |
| Browse | Product gallery, size selection, PIN estimate, share buttons | `site-crawl.spec.ts`, `qa-forms-and-flows.spec.ts` | Pass |
| Cart & Checkout | Add to bag via `api-client.addCartItem`, toast feedback | `qa-forms-and-flows.spec.ts` | Pass |
| Cart & Checkout | Cart loads item, qty update & remove via `api-client` | `qa-forms-and-flows.spec.ts` | Pass |
| Cart & Checkout | Checkout bare `+91` field validation (no raw JSON) | `qa-forms-and-flows.spec.ts` | Pass |
| Cart & Checkout | Order creation, Razorpay test simulator, confirmation, GST PDF `200` | `qa-forms-and-flows.spec.ts` | Pass |
| Forms | `/custom`: bare `+91`, invalid phone, simulated `500` + req ID, valid submit to MySQL + `wa.me/919818535326` | `qa-forms-and-flows.spec.ts` (before & after screenshots saved) | Pass |
| Forms | `/contact` & `/studios` (`390px` mobile): bare `+91` rejected, valid submit saved | `qa-forms-and-flows.spec.ts` | Pass |
| Forms | API Pydantic validators (phone, email, PIN, ft dims, past shoot date, clean 422) | `api/tests/test_validation_step25.py` | Pass |
| Content & SEO | `/`, `/shop`, `/studios`, `/custom`, `/about`, `/contact`, `/faq`, `/policies`, `/guides` (`200`) & 404 | `qa-forms-and-flows.spec.ts` | Pass |
| Content & SEO | `sitemap.xml`, `robots.txt`, `google-merchant.xml`, `meta-catalog.xml`, `guides/feed.xml`, `llms.txt` (`200`) | `qa-forms-and-flows.spec.ts` | Pass |
| Media & Previews | Single-format WebP (`original`, `main`, `thumb`), `0` AVIF, `0` orphans/missing/mismatches | `scripts/verify_media.py` (`3,080/3,080`) | Pass |
| Media & Previews | OG `1200x630` + Feed `1200x1200` progressive JPEGs `< 300 KB` | `scripts/verify_previews.py` (`41/41` routes, `10/10` feeds) | Pass |
| Media & Previews | WhatsApp number single source (`site-config.ts` + `site_settings`) | `scripts/check_whatsapp_number.py` | Pass |
| Admin | Auth, 2FA, CSRF, RBAC, audit logs, media endpoints (MySQL) | `api/tests/test_admin_v2.py` | Pass |
| Cross-cutting | RFC 9457 problem details & error mapper (no raw body leaks) | `api/tests/test_errors_rfc9457.py`, `scripts/test_error_map.mjs` | Pass |
| Cross-cutting | No direct `fetch()` or raw `.text()` in components | `scripts/check_direct_fetch.py` | Pass |
| Cross-cutting | No hardcoded URLs or `NEXT_PUBLIC_` secrets; secret scan clean | `scripts/check_hardcoded_urls.py`, `scripts/secret_scan.py` | Pass |
| External / Manual | WebKit / Firefox cross-browser run, live Facebook/LinkedIn debugger, live Razorpay webhook | Deferred to public HTTPS staging | Pending |
