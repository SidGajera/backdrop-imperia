# Competitor Feature Review (`PROMPT.md` 1.27, Step 28)

Reference site reviewed strictly for **feature and workflow inventory only**: `backdropindia.in`.
No text, images, layouts, names, colors, icons, code, or product photography were copied. Every built feature uses Backdrop Imperia's own wording, structure, and design tokens (`#12241D`, `#F5EFE4`, `#E8DFCD`, `#B08A4A`, Cormorant Garamond, Hanken Grotesk).

## Feature & Workflow Matrix

| Feature | Reference Approach | Do We Have It? | Decision | Our Different Approach |
| --- | --- | --- | --- | --- |
| Navigation & Categories | Category menu covering studio, festival, newborn, wedding, boutique/salon, 3D, stands | Yes (`/shop`, `/collections/[slug]`) | Keep | Focused photography occasion & style taxonomy matching our Surat catalog |
| Search & Typeahead | Keyword search bar | Yes (`suggestProducts` via `api-client.ts`) | Keep | Server-side MySQL FULLTEXT with zero-result collection & WhatsApp fallback |
| Filters & Sort | Category/collection browsing | Yes (Occasion, Style, Price, Size, sort) | Keep | URL-persisted filters, removable chips, `noindex` on filtered URLs, windowed pagination |
| Product Cards | Image, title, price | Yes (`ProductCard`) | Build (enhance) | Add Quick Add size picker & Shortlist save button on cards without crowding imagery |
| Product Page & Size Selection | Multi-size selector, seamless fabric info | Yes (`/product/[slug]`) | Keep | Single-format main WebP, zoom gallery, size guide, share panel |
| Delivery Check | Generic shipping promise | Yes (PIN code estimator) | Keep | 6-digit Indian PIN lookup showing realistic dispatch windows from Surat |
| Cart & Checkout | Standard cart & checkout | Yes (`/cart`, `/checkout`) | Build (enhance) | Guest-first checkout, Razorpay UPI/card + optional admin-gated COD & bulk discount rules |
| Payments | Online gateway + free shipping promo | Yes (Razorpay test/live) | Keep | Explicit admin switches for COD (with max cap) & tiered bulk discounts, **OFF by default** |
| Customer Account | Standard login + wishlist | Yes (Step 27 `/account` + `LoginModal`) | Keep | Passwordless email OTP popup (`Send OTP`), DPDP export & delete, guest order linking |
| Wish List / Shortlist | "My Wish List" inside account | Yes (Step 27 DB + UI) | Build (enhance) | Renamed **Shortlist**; shareable read-only client link over WhatsApp (no store number in share) |
| Back-in-Stock Alerts | Not clearly exposed | API ready (Step 27) | Build | Polite email restock form with consent on out-of-stock/archived items |
| Recently Viewed | Not exposed | No | Build | Client-side tracker that **renders only when it has items** (never an empty box) |
| Verified Reviews | Third-party Judge.me widget (~4.85 stars) | DB table + admin moderation | Build | First-party `/reviews` page displaying **verified purchases only**; zero fake ratings |
| FAQ & Policies | Contact/FAQ guidance | Yes (`/faq`, `/policies`) | Keep | Single editable source, `FAQPage` JSON-LD |
| Guides / Blog | Limited content pages | Yes (`/guides`, RSS) | Keep | Practical size, fabric care, and studio planning guides |
| Newsletter | Footer/popup promo | No | Build | Double opt-in API + consent-aware footer/inline signup |
| Promo Bar | Static shipping strip | Yes (`AnnouncementBar`) | Build (enhance) | Rotating bar fed **only** by real active dated offers in admin; falls back cleanly when empty |
| First-Order Popup | Generic popup | No | Build | Single polite, consent-aware popup, once per session, easy dismiss, zero dark patterns |
| Shoot Planner / Set Builder | Multi-side/floor guidance via WhatsApp | `/studios` packages | Build | Original `/planner` tool: pick shoot type + wall/room size -> suggested sizes & designs |
| Shoppable Videos | Not a core workflow | Pipeline supports MP4 | Skip (v1) | Keep v1 fast; add later only once real studio videos are uploaded |
| Sold-Out Ordering | Sometimes mixed into grid | Default order | Build | Hide/push out-of-stock items out of default listing order; never show empty modules |
| Trust Strip & Footer | Free shipping & WhatsApp help | Yes | Keep | Only provable claims (`15+ years`, `50,000+ deliveries`, `2,500+ studios`) |

## Faults to Avoid (Never Copy)
1. Visible template errors or raw JSON/liquid tokens in the UI (enforced by Step 25 `check_direct_fetch.py`).
2. Zero, blank, or missing prices (`"Rs. 0"` or `"undefined"`).
3. Empty modules, blank category cards, or grey "photo pending" blocks shown to shoppers (`PROMPT.md` 1.16).
4. Sold-out items filling the top of shop grids.
5. Unprovable ratings, third-party claims, fake countdown timers, or bundled consent checkboxes.
6. Bundling COD or bulk discounts live before the owner decides (both stay **OFF by default** behind admin switches).
