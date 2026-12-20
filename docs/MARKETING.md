# Marketing, Consent & Feeds

## Consent Gating (DPDP Act Aware)
- `web/src/components/marketing/consent-banner.tsx` stores choice under `localStorage["bi_marketing_consent"]` (`"accepted"` or `"rejected"`).
- `web/src/components/marketing/analytics-provider.tsx` loads **no** GA4, Google Ads, Meta Pixel, or Microsoft Clarity scripts until consent is `"accepted"`.
- `POST /api/v1/marketing/events` rejects/drops server-side dispatch whenever `consent_granted` is `false` (`status="blocked_no_consent"`).

## Events & `event_id` Deduplication
Supported events: `view_item`, `view_item_list`, `search`, `add_to_cart`, `begin_checkout`, `add_payment_info`, `purchase`, `generate_lead`, `whatsapp_click`.

- `trackMarketingEvent()` generates one UUID `event_id` per action and passes it identically to:
  - GA4 `gtag("event", name, { event_id })`
  - Meta Pixel `fbq("track", metaName, params, { eventID: event_id })`
  - FastAPI `POST /api/v1/marketing/events` -> GA4 Measurement Protocol + Meta Conversions API (PII normalized & SHA-256 hashed).

## Attribution
- `captureAttributionFromUrl()` stores `utm_source`, `utm_medium`, `utm_campaign`, `fbclid`, and `gclid` in `sessionStorage["bi_attribution"]`.
- Orders table persists all 5 fields via `POST /api/v1/checkout`.

## Product XML Feeds
- Google Merchant Center: `/feeds/google-merchant.xml`
- Meta Catalog: `/feeds/meta-catalog.xml`
- Both generate dynamically from MySQL with `xmlns:g` tags (`INR` pricing, availability, brand, condition, image link).

## Post-Delivery Review Request Automation (5 Days)
Run daily via cron / systemd timer:
```bash
api/.venv/bin/python -m app.tasks.review_requests
```
Selects only `status="delivered"` orders with `marketing_consent=True` and `delivered_at <= now - 5 days`, sending email and generating a prefilled WhatsApp review link.

## Production CSP Note
When real `NEXT_PUBLIC_GA4_MEASUREMENT_ID`, `NEXT_PUBLIC_GOOGLE_ADS_ID`, `NEXT_PUBLIC_META_PIXEL_ID`, or `NEXT_PUBLIC_CLARITY_ID` values are enabled in production, allow the corresponding `connect-src` and `img-src` origins (`www.google-analytics.com`, `analytics.google.com`, `www.googletagmanager.com`, `www.facebook.com`, `connect.facebook.net`, `*.clarity.ms`, `www.googleadservices.com`) in `web/src/proxy.ts`. With empty IDs, CSP stays restricted to `self`, the API origin, and the media CDN origin.
