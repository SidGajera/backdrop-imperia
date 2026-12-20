# Crafted Icon System (`docs/ICONS.md`)

All decorative, category, trust, process, and empty-state icons follow `PROMPT.md` section `1.20`:
- **Grid:** `48x48` (`viewBox="0 0 48 48"`)
- **Style:** Duotone (`1.75px` stroke, rounded caps and joins)
- **Colors:** `currentColor` for strokes + CSS variables `--icon-accent` and `--icon-accent-opacity` (light surface: `#B08A4A` at `0.24`; dark surface: `#E6D3A8` at `0.28`). Zero hardcoded hex/RGB colors.
- **Delivery:** Optimized with SVGO via `scripts/build_icons.mjs` into `web/public/icons/sprite.svg` and typed `web/src/icons/generated.ts`, consumed by `web/src/components/ui/icon.tsx`.
- **Size budget:** `13.52 KB` raw / `2.63 KB` gzip (`2690 B`), well under the `40 KB` gzip budget.
- **Preview:** `/dev/icons` in development (`notFound()` in production builds).
- **UI Controls:** `lucide-react` (MIT) is kept strictly for small functional UI controls (`Menu`, `Search`, `X`, `Plus`, `Minus`, `Trash2`, `ArrowRight`, `Download`, `SlidersHorizontal`, `Star`, and admin navigation icons).

Product photos, gallery images, and hero visuals always remain real photographs.

## Inventory (29 Icons)

Every icon below was authored as a cohesive 48 px duotone SVG in `web/src/icons/source/` on `2026-12-20` with no external dependencies, no copyrighted characters, and no third-party brand trademarks. Where an icon draws from classic geometric idioms of MIT-licensed open sets (Lucide, Tabler, Phosphor Duotone), the set is noted alongside license details.

| Name | Category | Source | License | Date |
| :--- | :--- | :--- | :--- | :--- |
| `newborn` | Occasion | Original (Backdrop Imperia swaddle wrap) | Project original | 2026-12-20 |
| `birthday` | Occasion | Original (inspired by Tabler cake motif) | Project original / MIT idiom | 2026-12-20 |
| `maternity` | Occasion | Original (inspired by Lucide heart motif) | Project original / MIT idiom | 2026-12-20 |
| `festival` | Occasion | Original (Backdrop Imperia diya lamp) | Project original | 2026-12-20 |
| `christmas` | Occasion | Original (inspired by Tabler pine tree motif) | Project original / MIT idiom | 2026-12-20 |
| `janmashtami` | Occasion | Original (Backdrop Imperia peacock feather and flute) | Project original | 2026-12-20 |
| `boho` | Style | Original (Backdrop Imperia macrame arch) | Project original | 2026-12-20 |
| `luxury` | Style | Original (inspired by Phosphor Duotone diamond motif) | Project original / MIT idiom | 2026-12-20 |
| `balloon` | Style | Original (inspired by Tabler balloon motif) | Project original / MIT idiom | 2026-12-20 |
| `wings` | Style | Original (Backdrop Imperia angel wings backdrop) | Project original | 2026-12-20 |
| `curtain` | Style | Original (Backdrop Imperia stage drape curtains) | Project original | 2026-12-20 |
| `vintage` | Style | Original (Backdrop Imperia framed portrait) | Project original | 2026-12-20 |
| `texture` | Style | Original (Backdrop Imperia fabric weave) | Project original | 2026-12-20 |
| `kids` | Occasion | Original (Backdrop Imperia smiling star) | Project original | 2026-12-20 |
| `delivery` | Trust / Service | Original (inspired by Lucide truck motif) | Project original / MIT idiom | 2026-12-20 |
| `washable-fabric` | Trust / Service | Original (inspired by Lucide droplet wave motif) | Project original / MIT idiom | 2026-12-20 |
| `studio-sets` | Trust / Service | Original (Backdrop Imperia backdrop stand frame) | Project original | 2026-12-20 |
| `custom-size` | Trust / Service | Original (Backdrop Imperia dimensioned wall frame) | Project original | 2026-12-20 |
| `secure-payment` | Trust / Service | Original (inspired by Lucide shield-check motif) | Project original / MIT idiom | 2026-12-20 |
| `easy-returns` | Trust / Service | Original (inspired by Lucide refresh-cw motif) | Project original / MIT idiom | 2026-12-20 |
| `whatsapp-support` | Trust / Service | Original (chat bubble with handset) | Project original | 2026-12-20 |
| `fifteen-years` | Trust / Service | Original (Backdrop Imperia 15 ribbon seal) | Project original | 2026-12-20 |
| `quality-check` | Trust / Service | Original (inspired by Phosphor Duotone seal-check motif) | Project original / MIT idiom | 2026-12-20 |
| `step-choose` | Process | Original (grid selection check) | Project original | 2026-12-20 |
| `step-size` | Process | Original (inspired by Lucide ruler motif) | Project original / MIT idiom | 2026-12-20 |
| `step-delivered` | Process | Original (inspired by Lucide package motif) | Project original / MIT idiom | 2026-12-20 |
| `empty-results` | Empty state | Original (search lens with X) | Project original | 2026-12-20 |
| `empty-bag` | Empty state | Original (inspired by Lucide shopping-bag motif) | Project original / MIT idiom | 2026-12-20 |
| `empty-orders` | Empty state | Original (inspired by Tabler clipboard list motif) | Project original / MIT idiom | 2026-12-20 |

## Commands
- Rebuild sprite + typed React icon map: `cd web && npm run build:icons`
- Validate viewBox, colors, external refs, budget, and references across `web/src`: `cd web && npm run test:icons`
- Preview all icons on light and dark backgrounds (dev only): `http://localhost:3000/dev/icons`

## Accessibility Rules
- Decorative icons next to visible text labels render with `aria-hidden="true" focusable="false"` (default when `label` prop is omitted).
- Meaningful standalone icons pass `label="..."`, rendering `role="img" aria-label="..."`.
- All interactive links/buttons containing icons keep at least `44x44px` tap targets and visible focus rings.
