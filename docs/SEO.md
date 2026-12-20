# SEO Implementation

## Metadata & Canonical Rules
- **Locale & hreflang:** `lang="en-IN"` and `alternates.languages["en-IN"]` across public pages.
- **Product title pattern:** `[Theme] Photography Backdrop for [Occasion], Washable Fabric | Backdrop Imperia` (via `title.absolute` so the root template never duplicates the suffix).
- **Filtered / sorted / searched URLs (`/shop`, `/collections/[slug]`):** `robots: { index: false, follow: true }` with canonical pointing to the clean base URL.
- **Clean paginated URLs (`?page=2`):** indexable and self-canonical.
- **Non-indexable app routes:** `/admin`, `/admin/login`, `/cart`, `/checkout`, `/confirmed`, `/media-test` are all `noindex` and disallowed in `robots.txt`.

## Sitemap, Robots, RSS & llms.txt
- `GET /sitemap.xml` (`web/src/app/sitemap.ts`): dynamically pulls published collections and products from MySQL via the API alongside static public routes and `/guides`.
- `GET /robots.txt` (`web/src/app/robots.ts`): references `/sitemap.xml` and disallows private/transactional paths.
- `GET /guides/feed.xml`: valid RSS 2.0 feed for buyer guides.
- `GET /llms.txt`: concise brand & navigation summary for AI crawlers.

## Structured Data (JSON-LD)
- Root layout: `Organization`, `LocalBusiness` (Surat, Gujarat), `WebSite` with `SearchAction` (`/shop?q={search_term_string}`).
- `/shop`: `BreadcrumbList`.
- `/collections/[slug]`: `BreadcrumbList`, `CollectionPage`.
- `/product/[slug]`: `BreadcrumbList`, `Product` with `Offer` (INR). **`AggregateRating` is omitted unless real verified reviews exist (`review_count > 0`).**
- `/faq`: `FAQPage`.
- `/guides` & `/guides/[slug]`: `BreadcrumbList`, `Article`.

## 301 / 302 Redirects
- Managed in `/admin` (`Redirects` tab) and stored in the MySQL `redirects` table.
- Enforced at request time by `web/src/proxy.ts` calling `GET /api/v1/redirects/lookup?path=...` (350 ms timeout, fails open so storefront uptime is never affected).
- Hit counts increment automatically when a redirect fires.
