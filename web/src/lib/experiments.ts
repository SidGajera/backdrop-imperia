/**
 * Consent-aware, zero-flicker feature flag & A/B test helper (PROMPT.md 1.17).
 *
 * OFF by default: returns the `control` variant until explicitly enabled in
 * `EXPERIMENTS` and marketing/analytics consent is granted.
 * See `docs/CRO.md` for the experiment log template and candidate tests.
 */

export const EXPERIMENTS_ENABLED = false;

export type ExperimentDefinition = {
  key: string;
  enabled: boolean;
  variants: readonly [string, string];
};

export const EXPERIMENTS = {
  hero_headline: {
    key: "hero_headline",
    enabled: false,
    variants: ["control", "value_focused"],
  },
  product_cta_text: {
    key: "product_cta_text",
    enabled: false,
    variants: ["control", "order_now"],
  },
  shipping_banner: {
    key: "shipping_banner",
    enabled: false,
    variants: ["control", "surat_dispatch"],
  },
} as const satisfies Record<string, ExperimentDefinition>;

export type ExperimentKey = keyof typeof EXPERIMENTS;

function hashBucket(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i += 1) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h) % 2;
}

/**
 * Deterministically select a variant for a visitor without layout flicker.
 * Always returns "control" when EXPERIMENTS_ENABLED is false, the flag is off,
 * or consent has not been granted.
 */
export function getExperimentVariant(
  key: ExperimentKey,
  visitorId: string | null | undefined,
  consentGranted: boolean,
): string {
  const def = EXPERIMENTS[key];
  if (!EXPERIMENTS_ENABLED || !def.enabled || !consentGranted || !visitorId) {
    return def.variants[0];
  }
  return def.variants[hashBucket(`${def.key}:${visitorId}`)] ?? def.variants[0];
}
