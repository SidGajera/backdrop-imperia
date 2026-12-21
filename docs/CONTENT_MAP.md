# Content Map Audit & Completion Status (STEP 30)

Audit date: `2026-12-21`  
Part B status: **Implemented (`0011_cms_content_tables`, `api/scripts/seed_cms.py`, `/api/v1/content/*`, `/api/v1/admin/cms/*`, `/admin/content`)**  
Baseline checked: `docs/QA_BASELINE.json` (`compare_baseline.py` passed, 0 regressions, JS delta `+2.3%`)  
Scope: Every customer-facing text string, number, image, link, menu item, banner, badge, and setting across all public pages and global layout components.

## Implementation note (Part B complete)
- **Live storefront wired to MySQL CMS with safe fallback:** Header & Footer menus (`cms_menus` / `cms_menu_items`), Home trust stats & FAQ preview (`cms_trust_stats`, `cms_faqs`), full `/faq` groups (`cms_faqs`), `/guides` index & `/guides/[slug]` (`cms_guides`), Policies (`/policies` via `site_settings`), Delivery & payment settings (`site_settings`).
- **Stored in MySQL & editable in `/admin/content` (awaiting progressive component swap only where layout stays static):** Homepage section ordering/visibility (`cms_homepage_sections`), Banners (`cms_banners`), Static pages with version history & restore (`cms_pages` / `cms_page_versions`), Message templates (`cms_message_templates`), Feature flags (`cms_feature_flags`).
- **Settings added to `/admin/settings`:** `social_links_json`, `price_filter_buckets_json`.

## Summary counts
- **Already admin-editable (`yes`):** Catalog products/variants/media, collections, reviews, verified review display, coupons, redirects, site settings (seller/GST/grievance/contact/WhatsApp), policies (`/policies`), shipping fee/threshold/city overrides, payment method toggles, COD/bulk switches, dated promo bar (`promo_bar_items_json`), first-order welcome popup (`first_order_offer_text`).
- **Not yet admin-editable (`no`):** Navigation menus (header & footer), homepage section copy/order/visibility/hero pills/moment cards/ticker/style tiles/FAQ preview, trust stats (`15+`, `50,000+`, `2,500+`), full FAQ page groups, buyer guides (`guides-content.ts`), Shoot Planner rules/shoot types, Studio Sets pricing tiers & perks, About page story/values, Contact page hours/reply time/address copy, Custom size steps/reply time, Shop price filter buckets, Consent banner copy, and WhatsApp/email message templates.

---

## Full page-by-page content map

| page | element | source today | admin editable (yes or no) | target content type |
| --- | --- | --- | --- | --- |
| Global (Announcement bar) | Default left text (`"Printed to order in Surat"`) | `web/src/lib/site-config.ts` (`announcement.left`) | no | `banners` / `site_settings` |
| Global (Announcement bar) | Dated rotating promo items | `site_settings.promo_bar_items_json` (API) | yes | `banners` (with start/end dates & image) |
| Global (Announcement bar) | WhatsApp CTA text & phone number | `site-config.ts` (`contact.whatsappNumber`, `announcement.rightPrefix`, `mobile`) | no (storefront reads `site-config.ts`; API reads `site_settings.whatsapp_number`) | `site_settings` (single DB source of truth) |
| Global (Header) | Primary navigation links (5 items: Shop, For studios, Custom size, Our story, Contact) | `site-config.ts` (`navigation.main`) | no | `menus` + `menu_items` (`header_main`) |
| Global (Header) | Logo image (light) | `web/public/brand/logo-horizontal.png` | no (brand asset) | `brand_asset` / `site_settings` |
| Global (Header) | `"Order on WhatsApp"` button prefilled message | `web/src/components/layout/header.tsx` | no | `message_templates` |
| Global (Header) | Search placeholder (`"Search jungle, castle, boho, maternity..."`) | `header.tsx` & `shop-toolbar.tsx` | no | `site_settings` |
| Global (Footer) | Brand description paragraph | `site-config.ts` (`brand.description`) | no | `site_settings` |
| Global (Footer) | Newsletter heading, consent copy, submit label | `footer.tsx` & `newsletter-form.tsx` | no | `site_settings` / `message_templates` |
| Global (Footer) | Footer columns (`Shop`, `Company`, `Help`) + links (incl. Shoot Planner, Verified reviews) | `site-config.ts` (`navigation.footer`) & `footer.tsx` | no | `menus` + `menu_items` (`footer_*`) |
| Global (Footer) | City/State, address line, WhatsApp number | `site-config.ts` (`brand.city`, `contact.addressLine`, `contact.whatsappNumber`) | no (address guarded by `cleanPublicValue()`) | `site_settings` |
| Global (Consent banner) | Cookie banner text & privacy link | `web/src/components/marketing/consent-banner.tsx` | no | `site_settings` / `pages` |
| Global (Welcome popup) | First-order offer popup text | `site_settings.first_order_offer_text` | yes | `banners` (`placement=popup`) |
| `/` (Home) | SEO title & meta description | `web/src/app/page.tsx` (`siteConfig.brand.*`) | no | `site_settings` (`seo_defaults`) |
| `/` (Home) | Hero eyebrow, H1 (`"Where every first photo begins."`), subcopy, CTAs | `web/src/app/page.tsx` | no | `homepage_sections` (`type=hero`) |
| `/` (Home) | Hero image & featured overlay card | Live API `listProducts()` (`newborn-boho` or first product) | yes (via products/media) | `homepage_sections` (media picker override) |
| `/` (Home) | Starting price badge (`₹1,299`) | `site-config.ts` (`brand.startingPriceInr`) | no | `site_settings` (or derived from live MIN price) |
| `/` (Home) | Hero quick-link pills (`Newborn Boho`, `Rainbow Birthday`, `Jungle Safari`, `Maternity Taupe`) | `web/src/app/page.tsx` (`HERO_PILLS`) | no | `homepage_sections` (`type=hero_pills`) |
| `/` (Home) | Trust stats (`15+` years, `50,000+` deliveries, `2,500+` studios) & labels | `site-config.ts` (`brand.yearsInBusiness`, `deliveriesMade`, `studiosSupplied`) + `page.tsx` | no | `trust_stats` (value, label, `last_verified`) |
| `/` (Home) | Feature ticker strip (5 items: Washable, Wrinkle resistant, Matte, Any size, Printed in Surat) | `web/src/app/page.tsx` (`TICKER_ITEMS`) | no | `homepage_sections` (`type=ticker`) |
| `/` (Home) | Shop by the moment cards (4 cards: Newborn, Birthday, Maternity, Festival) | `web/src/app/page.tsx` (`MOMENT_CARDS`) + API media | no (text hardcoded; media from products) | `homepage_sections` (`type=moment_grid`) |
| `/` (Home) | Bestsellers section heading, eyebrow, description | `web/src/app/page.tsx` | no | `homepage_sections` (`type=bestsellers`) |
| `/` (Home) | Bestsellers product cards (title, photo, price, badge, occasion, style) | MySQL `products`, `product_variants`, `media_assets` | yes | `products` |
| `/` (Home) | Mobile urgent shoot callout (`"Shooting this week?"` + reply time) | `web/src/app/page.tsx` + `siteConfig.contact.replyTime` | no | `homepage_sections` (`type=callout`) |
| `/` (Home) | How it works (3 steps: Choose, Size, Delivered) incl. `"600+ washable designs"` | `web/src/app/page.tsx` | no | `homepage_sections` (`type=steps`) |
| `/` (Home) | Occasions & styles icon links (14 tiles) | `web/src/app/page.tsx` (`STYLE_LINKS`) | no | `menus` / `homepage_sections` (`type=style_links`) |
| `/` (Home) | "Why it feels different" split section (photo, headline, 3 bullets, CTA) | `web/src/app/page.tsx` + `siteConfig.business.fabricAndPrintShort` | no | `homepage_sections` (`type=split_feature`) |
| `/` (Home) | "Photographers and studios" dark banner (copy, CTA, photo) | `web/src/app/page.tsx` | no | `homepage_sections` (`type=studio_banner`) |
| `/` (Home) | Reviews band (3 static `"Verified buyers only"` placeholders) | `web/src/app/page.tsx` | no | `testimonials` / live verified `reviews` |
| `/` (Home) | Guarantee block & short return policy | `web/src/app/page.tsx` + `siteConfig.policies.shortReturnPolicy` | no | `homepage_sections` + `policies` |
| `/` (Home) | Home FAQ preview (4 items) | `web/src/app/page.tsx` (`HOME_FAQS`) | no | `faqs` (`show_on_home=true`) |
| `/` (Home) | Closing dark CTA banner | `web/src/app/page.tsx` | no | `homepage_sections` (`type=closing_cta`) |
| `/shop` | Page heading, intro copy, `"Cannot see your theme?"` callout | `web/src/app/(shop)/shop/page.tsx` | no | `pages` (`slug=shop`) |
| `/shop` | Product cards, facets (Occasion, Style, Size), sort, pagination | MySQL catalog API | yes | `products`, `occasions`, `styles` |
| `/shop` | Price filter buckets (`Under ₹1,400`, `₹1,400 to ₹1,700`, `Above ₹1,700`) | `web/src/lib/shop-constants.ts` (`PRICE_OPTIONS`) | no | `site_settings` (`price_filter_buckets_json`) |
| `/collections/[slug]` | Collection name, intro copy, SEO title/desc, products | MySQL `collections` + `products` | yes | `collections` |
| `/product/[slug]` | Product name, description, variants, prices, stock, media, SEO, related | MySQL `products` + `product_variants` + `media_assets` | yes | `products` |
| `/product/[slug]` | Verified review count & rating | MySQL `reviews` (approved & verified) | yes | `reviews` |
| `/product/[slug]` | Quick size guide text (4 size bullets) | `web/src/components/shop/product-purchase-panel.tsx` | no | `site_settings` / `faqs` |
| `/product/[slug]` | PIN delivery estimate messages | `product-purchase-panel.tsx` + `siteConfig.business.deliveryDaysByCity` | no | `site_settings` |
| `/product/[slug]` | Specs table rows (`Delivery`, `If it is not right`, `Care`, `Fabric and print`, `Payments`) | `product-purchase-panel.tsx` + `siteConfig.business.*` | no (payments partly static text) | `site_settings` |
| `/product/[slug]` | WhatsApp enquiry message template | `product-purchase-panel.tsx` | no | `message_templates` |
| `/cart` | Cart items, subtotal, delivery fee/threshold, payment summary | MySQL `carts` + `site_settings` | yes | `site_settings` |
| `/cart` | WhatsApp confirm summary template | `web/src/components/shop/cart-view.tsx` | no | `message_templates` |
| `/checkout` | Delivery fee, payment toggles (`online`, `whatsapp`, `cod`), gateway label, bulk tiers | MySQL `site_settings` | yes | `site_settings` / `feature_flags` |
| `/checkout` | Order confirmation footnote (`"We confirm size, print and delivery date..."`) | `web/src/components/shop/checkout-view.tsx` | no | `site_settings` |
| `/confirmed` | Order details, invoice download, status | MySQL `orders` | yes | `orders` |
| `/confirmed` | 3-step next-actions list + `productionTime` | `web/src/app/(shop)/confirmed/page.tsx` + `siteConfig.business.productionTime` | no | `pages` / `site_settings` |
| `/studios` | Hero heading, intro (references trust stats), hero photo | `web/src/app/(info)/studios/page.tsx` + `siteConfig.brand.*` | no | `pages` (`slug=studios`) + `trust_stats` |
| `/studios` | Studio set tiers (`3`, `6`, `12`), bullets, prices, savings | `studios/page.tsx` (`TIERS`) + `siteConfig.business.studioSets.*` | no | `homepage_sections` / `pages` |
| `/studios` | Studio perks (4 items: Studio rate, Your sizes, Fast repeats, Washable fabric) | `studios/page.tsx` (`STUDIO_PERKS`) | no | `pages` (`slug=studios`) |
| `/custom` | Heading, intro, reply time, 3-step process | `web/src/app/(info)/custom/page.tsx` | no | `pages` (`slug=custom`) + `site_settings` |
| `/about` | Heading, story paragraph, workshop photo | `web/src/app/(info)/about/page.tsx` + `siteConfig.story.placeholderBody` | no | `pages` (`slug=about`) |
| `/about` | Trust stats (`15+`, `50,000+`, `2,500+`) | `site-config.ts` (`brand.*`) | no | `trust_stats` |
| `/about` | Values (3 cards: Honest sizes, Fabric that lasts, A real person replies) | `about/page.tsx` (`VALUES`) | no | `pages` (`slug=about`) |
| `/about` | Visit/address & hours box | `about/page.tsx` + `siteConfig.contact.*` | no | `site_settings` |
| `/contact` | Heading, intro, reply time, contact rows (WhatsApp, Phone, Email, Address, Hours) | `web/src/app/(info)/contact/page.tsx` + `siteConfig.contact.*` | no | `site_settings` + `pages` |
| `/faq` | All FAQ groups & Q/A pairs (4 groups, 8 items) + JSON-LD `FAQPage` | `web/src/app/(info)/faq/page.tsx` (`FAQ_GROUPS`) | no | `faqs` |
| `/policies` | Shipping and returns, Privacy, Terms of sale, footer note | MySQL `site_settings` (`policy_*`) | yes | `policies` (with versions & draft/publish) |
| `/guides` & `/guides/[slug]` | Guide index heading + 3 full articles (title, description, date, reading time, sections) | `web/src/lib/guides-content.ts` (`GUIDES`) | no | `guides` (rich text, SEO, status, versions) |
| `/planner` | Shoot types (5), tips, wall-size rules, WhatsApp confirmation template | `web/src/components/planner/shoot-planner.tsx` | no | `shoot_planner_rules` / `message_templates` |
| `/reviews` | Verified customer reviews & average rating | MySQL `reviews` (approved & verified) | yes | `reviews` |
| `/reviews` | Page intro & empty-state copy | `web/src/app/(info)/reviews/page.tsx` | no | `pages` (`slug=reviews`) |

---

## Hardcoded content inventory (to move into MySQL in Part B)

1. **Marketing text & homepage sections:** `web/src/app/page.tsx` (`HERO_PILLS`, `MOMENT_CARDS`, `TICKER_ITEMS`, `STYLE_LINKS`, hero H1/subcopy, How it works 3 steps, split feature, studio banner, closing CTA, 3 placeholder review cards).
2. **FAQs:** `HOME_FAQS` in `web/src/app/page.tsx` (4 items) and `FAQ_GROUPS` in `web/src/app/(info)/faq/page.tsx` (4 groups, 8 items).
3. **Policies:** Already live in `site_settings` (`policy_*`); Part B will promote to versioned `policies` table keeping `site_settings` fallback compatibility.
4. **Guides / blog posts:** `GUIDES` array in `web/src/lib/guides-content.ts` (3 articles) also feeding `/guides/feed.xml` and `sitemap.xml`.
5. **Trust numbers:** `yearsInBusiness` (`15+`), `deliveriesMade` (`50,000+`), `studiosSupplied` (`2,500+`) in `site-config.ts` (used on Home, About, Studios).
6. **Navigation menus & footer:** `navigation.main` (5 links) and `navigation.footer` (`shop`, `company`, `help`) in `site-config.ts` plus 2 footer links (`Shoot Planner`, `Verified reviews`) inside `footer.tsx`.
7. **Promo bar & announcement:** `announcement.left/rightPrefix/mobile` in `site-config.ts` (already overridden when `site_settings.promo_bar_items_json` has active dated items).
8. **WhatsApp number & contact info:** `site-config.ts` holds `whatsappNumber`/`whatsappDigits`/`phone` while MySQL `site_settings` holds `whatsapp_number`, `contact_email`, `contact_phone`, `seller_address`, `gstin`, `grievance_officer_*`. Part B unifies the storefront to read DB values first with safe fallback.
9. **Social links:** No social links table/field exists yet in `site_settings`.
10. **Shipping & delivery text:** `deliveryDaysByCity`, `productionTime`, `repeatOrderTime`, `shippingCharges` in `site-config.ts` (numeric shipping fee/threshold/city overrides are already live in `site_settings`).
11. **Studio sets & About/Custom/Contact copy:** `TIERS` & `STUDIO_PERKS` in `studios/page.tsx`, `VALUES` & story in `about/page.tsx`, `STEPS` in `custom/page.tsx`, `CONTACT_ROWS` in `contact/page.tsx`.
12. **Shop price buckets & message templates:** `PRICE_OPTIONS` in `shop-constants.ts`, plus WhatsApp prefilled message strings in `header.tsx`, `footer.tsx`, `cart-view.tsx`, `product-purchase-panel.tsx`, `shoot-planner.tsx`, and `announcement-bar.tsx`.
13. **Feature flags:** `cod_enabled`, `bulk_discount_enabled`, `payment_online_enabled`, `payment_whatsapp_enabled` exist as string keys in `site_settings`; Part B exposes typed `feature_flags` (incl. `first_order_popup_enabled`, `accounts_enabled`, `reviews_enabled`).

## Proposed Part B database schema (additive, reversible, backward-compatible)
- `cms_menus` & `cms_menu_items` (header, footer columns, drag-drop `sort_order`, soft delete)
- `cms_pages` & `cms_page_versions` (rich text/JSON blocks, SEO fields, draft/published/scheduled, version restore, soft delete)
- `cms_homepage_sections` (section `type`, `sort_order`, `is_visible`, validated `payload_json`, draft/published)
- `cms_banners` (placement `promo_bar`/`popup`/`home`, `starts_at`/`ends_at`, `media_asset_id`, `link_url`, active flag)
- `cms_faqs` (group heading, question, answer, `show_on_home`, `sort_order`, status, soft delete)
- `cms_guides` (slug, title, description, `sections_json`, `reading_minutes`, `published_at`, SEO, status, soft delete, `primary_media_id`)
- `cms_trust_stats` (`stat_key`, `value_text`, `label`, `icon_name`, `last_verified_at`, `sort_order`, `is_visible`)
- `cms_testimonials` (`author_name`, `role_or_city`, `quote`, `rating`, `is_verified`, `status`, `sort_order`)
- `cms_message_templates` (`template_key`, `channel` whatsapp/email, `subject`, `body_template`, `variables_help`)
- `cms_feature_flags` (`flag_key`, `is_enabled`, `description`, `config_json`)
- Seed migration populates **exact current text** as the first published version so the storefront looks identical immediately after migration, with cached API reads and tag revalidation on every admin save.
