# Responsive & Device Standards (`docs/RESPONSIVE.md`)

Covers `PROMPT.md` section `1.18`: mobile-first layouts from `280 px` (Galaxy Fold folded) up to `2560 px` (ultrawide), browser/device Playwright matrix, rules, and how to add a new device.

## Test Matrix (`web/playwright.config.ts`)

Run the matrix with:
```bash
cd web
npm run test:devices
```
(Install WebKit and Firefox once per machine/CI runner: `npx playwright install chromium webkit firefox`.)

| Project | Browser | Viewport | Orientation / Notes |
| :--- | :--- | :---: | :--- |
| `desktop-chromium` | Chromium | `1360x900` | Default CI & crawl target |
| `galaxy-fold-chromium` | Chromium | `280x653` | Folded ultra-narrow phone (`hasTouch`) |
| `iphone-se-webkit` | WebKit (Safari) | `375x667` | Compact iOS phone |
| `iphone-14-webkit` | WebKit (Safari) | `390x844` | Standard iOS phone |
| `iphone-14-landscape-webkit` | WebKit (Safari) | `844x390` | Landscape iOS phone |
| `pixel-7-chromium` | Chromium | `412x915` | Modern Android phone |
| `ipad-portrait-webkit` | WebKit (Safari) | `768x1024` | Tablet portrait |
| `ipad-landscape-chromium` | Chromium | `1024x768` | Tablet landscape (`hasTouch`) |
| `laptop-firefox` | Firefox | `1366x768` | Laptop Firefox |
| `desktop-1920-chromium` | Chromium | `1920x1080` | Full HD desktop |
| `ultrawide-2560-chromium` | Chromium | `2560x1080` | Ultrawide centered container check |

## Permanent Responsive Rules
1. **No horizontal overflow** at any width from `280 px` to `2560 px`.
2. **Body text >= 16 px**; **all `input`, `select`, and `textarea` >= 16 px** (prevents iOS Safari auto-zoom on focus).
3. **Tap targets >= 44 px** height with comfortable spacing on interactive controls.
4. **Safe-area insets & `dvh`:** Root `viewport` sets `viewportFit: "cover"`, body uses `min-h-dvh`, sticky bottom bars use `.safe-pb` (`env(safe-area-inset-bottom)`), and the consent banner clears the mobile sticky Add to bag bar.
5. **Print styles:** `@media print` hides navigation/header/footer/consent chrome for clean invoices and packing slips.
6. **Reduced motion:** `@media (prefers-reduced-motion: reduce)` collapses transitions and smooth scroll.
7. **Visual regression baselines:** Run `PW_VISUAL_BASELINE=1 npm run test:devices -- --update-snapshots` to generate/update baselines under `web/tests/e2e/__baselines__/{projectName}/{route}.png` (`maxDiffPixelRatio: 0.02`).

## How to Add a Device
1. Open `web/playwright.config.ts`.
2. Add a project entry under `projects: [...]` with a unique `name` and Playwright device preset or `{ viewport, hasTouch, isMobile }`.
3. Generate its visual baseline with `PW_VISUAL_BASELINE=1 npx playwright test tests/e2e/responsive-matrix.spec.ts --project=<new-name> --update-snapshots`.
4. Commit the updated config and baselines.
