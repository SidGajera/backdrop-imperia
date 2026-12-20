# Non-Media Asset Manifest (`docs/ASSETS.md`)

Every non-media static asset shipped by `/web` is cataloged below with source, license, size, and caching strategy (`PROMPT.md` section `1.19`). Product photography, galleries, and hero photos are tracked separately in `docs/MEDIA.md` and `/media`.

## Fonts (Self-Hosted WOFF2 via `next/font/google`)
Build-time downloaded and bundled directly into `.next/static/media/*.woff2` with hashed filenames, `font-display: swap`, and `<link rel="preload" as="font" type="font/woff2">`. Zero runtime requests to Google Fonts CDN.

| Asset | Weights / Styles | Files | Total Size | License | Source | Cache Header |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| Cormorant Garamond | 400, 500, 600 (normal, italic) | 10 woff2* | bundled in 324,328 B | OFL-1.1 | Google Fonts via `next/font/google` | `public, max-age=31536000, immutable` |
| Hanken Grotesk | 400, 500, 600, 700 (normal) | 4 woff2* | bundled in 324,328 B | OFL-1.1 | Google Fonts via `next/font/google` | `public, max-age=31536000, immutable` |

*Exact count across all `next/font` latin/latin-ext/cyrillic subsets: `14` `.woff2` files (`324,328 B` raw).

## Icons, Favicons, Manifest, and Brand Logos

| Path | Size (Bytes) | Purpose | Source | License | Cache Header |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `web/public/icons/sprite.svg` | 13,844 (2,690 gzip) | 29 crafted 48px duotone SVG icons (`docs/ICONS.md`) | `scripts/build_icons.mjs` + `web/src/icons/source/` | Project original / MIT idioms | `public, max-age=31536000, immutable` (via version/hash in prod CDN) |
| `web/public/favicon.ico` | 4,587 | Legacy browser favicon | Generated from Backdrop Imperia logo mark | Proprietary (Backdrop Imperia) | `public, max-age=604800` |
| `web/public/brand/icon-32.png` | 1,254 | Standard 32x32 favicon | Generated from logo mark | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` |
| `web/public/brand/icon-180.png` | 15,385 | Apple touch icon (180x180) | Generated from logo mark | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` |
| `web/public/brand/icon-192.png` | 16,680 | PWA manifest icon (192x192) | Generated from logo mark | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` |
| `web/public/brand/icon-512.png` | 76,390 | PWA manifest icon (512x512) | Generated from logo mark | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` |
| `web/src/app/manifest.ts` | dynamic JSON | Web app manifest (`/manifest.webmanifest`) | Next.js MetadataRoute | Project source | `public, max-age=3600` |
| `web/public/brand/logo-horizontal-web.webp` | 19,250 | Header light-background logo (600x86 WebP) | Derived from `logo-horizontal.png` | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` (hashed via static import) |
| `web/public/brand/logo-horizontal-light-web.webp` | 19,356 | Footer dark-background logo (600x86 WebP) | Derived from `logo-horizontal-light.png` | Proprietary (Backdrop Imperia) | `public, max-age=31536000, immutable` (hashed via static import) |
| `web/public/brand/logo-horizontal.png` | 224,441 | Master header logo PNG (print/OG source) | Brand master asset | Proprietary (Backdrop Imperia) | Source only (not imported directly in storefront) |
| `web/public/brand/logo-horizontal-light.png` | 146,755 | Master dark footer logo PNG | Brand master asset | Proprietary (Backdrop Imperia) | Source only (not imported directly in storefront) |
| `web/public/brand/logo-full.png` | 259,816 | Full stacked logo (light) | Brand master asset | Proprietary (Backdrop Imperia) | Source only |
| `web/public/brand/logo-full-light.png` | 227,296 | Full stacked logo (dark) | Brand master asset | Proprietary (Backdrop Imperia) | Source only |
| `web/public/brand/logo-mark.png` | 129,175 | Standalone arch emblem | Brand master asset | Proprietary (Backdrop Imperia) | Source only |
| `web/public/brand/og-default.png` | 110,849 | Default OG image fallback (see Step 23) | Brand master asset | Proprietary (Backdrop Imperia) | `public, max-age=86400` |
| `web/public/llms.txt` | 734 | AI crawler guidance | Project source | Project source | `public, max-age=86400` |

## Compiled CSS & JS (Hashed, Immutable)
Measured from `web/.next/static/` after production build:

| Bundle Type | Count | Total Raw Size | Cache Header |
| :--- | :---: | :---: | :--- |
| CSS (Tailwind v4) | 1 | ~60 KB | `public, max-age=31536000, immutable` |
| JS chunks (Next.js App Router + React 19 + Admin) | 38 | ~978 KB total (all routes combined) | `public, max-age=31536000, immutable` |

## Budgets & CI Check
Run `node scripts/check_asset_budgets.mjs` (configured as a non-blocking review warning step in `infra/ci/ci.yml`; pass `--strict` to fail):
- Icon sprite: `<= 40 KB` gzip (current: `2.63 KB` gzip)
- Favicons / manifest icons: `<= 100 KB` each
- CSS total: `<= 120 KB` raw
- Self-hosted fonts total: `<= 400 KB` raw
- Largest single JS chunk: `<= 250 KB` raw
- Product media budgets (owned by Step 24): card `<= 300 KB`, gallery 1280 px `<= 600 KB`, hero 1920 px `<= 250 KB`.
