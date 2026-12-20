# Conversion Rate Optimization & Polish Log (`docs/CRO.md`)

Tracks the Step 18 full-site audit, fixes applied, low-severity backlog, and consent-aware A/B experiments (`web/src/lib/experiments.ts`).

## A. Step 18 Site Audit (390, 768, 1360, 1920 px)

| Page | Issue | Severity | Fix Applied |
| :--- | :--- | :---: | :--- |
| `/shop` | Page size was 6 across 605 products; pagination rendered all 101 page buttons wrapping across multiple rows | **High** | Set page size to 24 desktop / 12 mobile (SSR UA-aware); built reusable windowed `Pagination` (max 9 buttons, ellipsis, `aria-current="page"`, real `<Link>` URLs, `"Showing X to Y of Z"`, mobile `"Page N of M"` + `"Load more"`) |
| `/shop`, `/collections/[slug]` | Hardcoded fake badges (`Bestseller`, `Popular`, `New`, etc.) on 11 seeded products with `order_count=0` | **High** | Cleared static badges in MySQL; computed badges strictly from config thresholds (`BADGE_BESTSELLER_MIN_ORDERS=5`, `BADGE_NEW_DAYS=0` until launch) in `api/app/services/catalog.py` |
| `/shop` | No typeahead suggestions; zero-result state lacked popular collections and WhatsApp help | **Medium** | Added `GET /api/v1/products/suggest` + debounced dropdown in `ShopSearchBox`; added popular collection links and WhatsApp help CTA in zero-result state |
| `/`, `/about`, `/studios`, `/confirmed` | Static grey `"loads from media service"` placeholder boxes | **High** | Backfilled all 12 seeded products with real sharded `/media` photos in MySQL (`missing_photos=0`); wired Home, About, Studios, and Confirmed pages to load live `MediaImage` from MySQL |
| `/` | `Newborn` card used `boho-backdrop-48` (drum kit photo); missing explicit 3-step How It Works band | **Medium** | Pointed `Newborn` moment card at `newborn-boho`; added 3-step How It Works (`Choose`, `Size`, `Delivered`) |
| `/product/[slug]` | Missing size guide, PIN delivery estimate, payment methods row, and sticky mobile Add to bag bar | **Medium** | Added inline Size Guide toggle, 6-digit PIN delivery check, Razorpay/UPI/Cards/NetBanking row, and sticky mobile Add to bag bar |
| `/cart` | Missing payment methods trust cue next to summary | **Medium** | Added secure payment & GST invoice cue below cart total |
| `/admin/funnel` | No funnel drop-off or zero-result search visibility | **Medium** | Persisted consented events to `analytics_events`, added `GET /api/v1/admin/funnel`, and built `/admin/funnel` dashboard screen |
| `/collections/[slug]` | Missing pagination component on large collections | **Medium** | Wired shared windowed `Pagination` (`page_size=24`) with self-canonical rules |

## B. Low-Severity Backlog (Future Polish)
- Add keyboard arrow-key navigation inside the shop search suggestion dropdown (`aria-activedescendant`).
- Add interactive lightbox zoom on product gallery desktop photos.
- Add PIN code delivery API backed by courier SLA table instead of regional zone rules.
- Replace admin thumbnail `<img>` tags with `next/image` to clear the 4 ESLint warnings.
- Curate distinct owner photography for the 12 seeded showcase products so no duplicate theme image appears in `Often shot with`.
- Replace all `[YOUR ...]` placeholders in `web/src/lib/site-config.ts` and configure live values in `/admin/settings` before launch.

## C. Experiment Helper (`web/src/lib/experiments.ts`)
- **Default state:** `EXPERIMENTS_ENABLED = false` (all visitors receive `control`, zero layout flicker).
- **Privacy rule:** Experiments only assign a non-control bucket when consent is granted.
- **One change per test:** Record hypothesis, start/end dates, metric, result, and decision below.

### First 3 Candidate Test Ideas
1. **Hero headline (`hero_headline`):** Test `"Where every first photo begins."` (control) vs `"Washable studio backdrops printed to your wall size."` (`value_focused`). Primary metric: click-through to `/shop` or `/custom`.
2. **Product CTA text (`product_cta_text`):** Test `"Add to bag"` (control) vs `"Order this backdrop"` (`order_now`). Primary metric: `add_to_cart` conversion rate from `view_item`.
3. **Shipping message (`shipping_banner`):** Only run if verified free shipping policy is confirmed. Test standard dispatch text (control) vs `"Free pan-India shipping from Surat"` (`surat_dispatch`). Primary metric: `begin_checkout` -> `purchase` completion rate.

### Test Log Template
| ID | Experiment Key | Hypothesis | Variants | Start Date | End Date | Primary Metric | Result | Decision |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CRO-001 | `hero_headline` | *TBD* | `control` vs `value_focused` | *YYYY-MM-DD* | *YYYY-MM-DD* | Shop CTR | *Pending* | *Draft* |
