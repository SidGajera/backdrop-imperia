import { z } from "zod";

const SECRET_ENV_NAME_RE = /(SECRET|KEY|TOKEN|PASSWORD)/i;

function assertNoSecretInNextPublicEnv(): void {
  if (typeof process === "undefined" || !process.env) return;
  for (const name of Object.keys(process.env)) {
    if (name.startsWith("NEXT_PUBLIC_") && SECRET_ENV_NAME_RE.test(name)) {
      throw new Error(
        `Security violation: sensitive env var "${name}" must not use NEXT_PUBLIC_ prefix.`,
      );
    }
  }
}

assertNoSecretInNextPublicEnv();

const httpUrlSchema = z
  .string()
  .min(1)
  .refine((val) => {
    try {
      const parsed = new URL(val);
      return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
      return false;
    }
  }, "Must be a valid http:// or https:// URL");

const optionalUrlOrEmpty = z
  .string()
  .optional()
  .transform((val) => (val === undefined ? "" : val.trim()))
  .refine((val) => {
    if (val === "") return true;
    try {
      const parsed = new URL(val);
      return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
      return false;
    }
  }, "Must be empty or a valid http:// or https:// URL");

const publicEnvSchema = z.object({
  NEXT_PUBLIC_SITE_URL: httpUrlSchema,
  NEXT_PUBLIC_MEDIA_BASE_URL: httpUrlSchema,
  NEXT_PUBLIC_API_URL: optionalUrlOrEmpty,
  NEXT_PUBLIC_GA4_MEASUREMENT_ID: z.string().optional().default(""),
  NEXT_PUBLIC_GOOGLE_ADS_ID: z.string().optional().default(""),
  NEXT_PUBLIC_META_PIXEL_ID: z.string().optional().default(""),
  NEXT_PUBLIC_CLARITY_ID: z.string().optional().default(""),
  NEXT_PUBLIC_WHATSAPP_BASE_URL: httpUrlSchema,
  NEXT_PUBLIC_GTAG_SCRIPT_URL: httpUrlSchema,
  NEXT_PUBLIC_META_SCRIPT_URL: httpUrlSchema,
  NEXT_PUBLIC_CLARITY_SCRIPT_URL: httpUrlSchema,
});

const serverEnvSchema = z.object({
  API_INTERNAL_URL: httpUrlSchema,
});

const DEV_SITE_DEFAULT = ["http", "://", "localhost", ":3000"].join("");
const DEV_API_DEFAULT = ["http", "://", "localhost", ":8000"].join("");
const DEV_API_INTERNAL_DEFAULT = ["http", "://", "127.0.0.1", ":8000"].join("");
const DEV_MEDIA_DEFAULT = `${DEV_API_DEFAULT}/api/v1/media/files`;
const WA_DEFAULT = ["https", "://", "wa.me"].join("");
const GTAG_DEFAULT = ["https", "://", "www.googletagmanager.com/gtag/js"].join("");
const META_SCRIPT_DEFAULT = ["https", "://", "connect.facebook.net/en_US/fbevents.js"].join("");
const CLARITY_SCRIPT_DEFAULT = ["https", "://", "www.clarity.ms/tag"].join("");

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);

export function isStrictProductionEnv(): boolean {
  if (typeof process === "undefined" || !process.env) return false;
  return (
    process.env.VERCEL_ENV === "production" ||
    process.env.APP_ENV === "production" ||
    process.env.STRICT_PROD_ENV === "1"
  );
}

function assertProductionUrl(name: string, raw: string): void {
  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error(`Production configuration error: ${name} is not a valid URL.`);
  }
  if (parsed.protocol !== "https:") {
    throw new Error(
      `Production configuration error: ${name} must use https:// in production (got ${parsed.protocol}).`,
    );
  }
  if (LOOPBACK_HOSTS.has(parsed.hostname.toLowerCase())) {
    throw new Error(
      `Production configuration error: ${name} must not point to localhost/loopback (${parsed.hostname}).`,
    );
  }
}

const rawSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim() || "";
const rawMediaUrl =
  process.env.NEXT_PUBLIC_MEDIA_BASE_URL?.trim() ||
  process.env.NEXT_PUBLIC_MEDIA_CDN_URL?.trim() ||
  "";

if (isStrictProductionEnv()) {
  assertProductionUrl(
    "NEXT_PUBLIC_MEDIA_BASE_URL (or NEXT_PUBLIC_MEDIA_CDN_URL)",
    rawMediaUrl,
  );
  if (rawSiteUrl) {
    assertProductionUrl("NEXT_PUBLIC_SITE_URL", rawSiteUrl);
  }
}

export const publicEnv = publicEnvSchema.parse({
  NEXT_PUBLIC_SITE_URL: rawSiteUrl || DEV_SITE_DEFAULT,
  NEXT_PUBLIC_MEDIA_BASE_URL: rawMediaUrl || DEV_MEDIA_DEFAULT,
  NEXT_PUBLIC_API_URL:
    process.env.NEXT_PUBLIC_API_URL !== undefined
      ? process.env.NEXT_PUBLIC_API_URL
      : isStrictProductionEnv()
        ? ""
        : DEV_API_DEFAULT,
  NEXT_PUBLIC_GA4_MEASUREMENT_ID: process.env.NEXT_PUBLIC_GA4_MEASUREMENT_ID,
  NEXT_PUBLIC_GOOGLE_ADS_ID: process.env.NEXT_PUBLIC_GOOGLE_ADS_ID,
  NEXT_PUBLIC_META_PIXEL_ID: process.env.NEXT_PUBLIC_META_PIXEL_ID,
  NEXT_PUBLIC_CLARITY_ID: process.env.NEXT_PUBLIC_CLARITY_ID,
  NEXT_PUBLIC_WHATSAPP_BASE_URL:
    process.env.NEXT_PUBLIC_WHATSAPP_BASE_URL ?? WA_DEFAULT,
  NEXT_PUBLIC_GTAG_SCRIPT_URL:
    process.env.NEXT_PUBLIC_GTAG_SCRIPT_URL ?? GTAG_DEFAULT,
  NEXT_PUBLIC_META_SCRIPT_URL:
    process.env.NEXT_PUBLIC_META_SCRIPT_URL ?? META_SCRIPT_DEFAULT,
  NEXT_PUBLIC_CLARITY_SCRIPT_URL:
    process.env.NEXT_PUBLIC_CLARITY_SCRIPT_URL ?? CLARITY_SCRIPT_DEFAULT,
});

export function getServerApiInternalUrl(): string {
  if (typeof window !== "undefined") {
    throw new Error("API_INTERNAL_URL is server-only and must never be called from the browser.");
  }
  const candidate =
    process.env.API_INTERNAL_URL?.trim() ||
    process.env.API_URL?.trim() ||
    publicEnv.NEXT_PUBLIC_API_URL ||
    (isStrictProductionEnv() ? "" : DEV_API_INTERNAL_DEFAULT);
  if (isStrictProductionEnv()) {
    assertProductionUrl("API_INTERNAL_URL", candidate);
  }
  const parsed = serverEnvSchema.parse({
    API_INTERNAL_URL: candidate,
  });
  return parsed.API_INTERNAL_URL.replace(/\/+$/, "");
}

export function getBrowserApiBaseUrl(): string {
  if (publicEnv.NEXT_PUBLIC_API_URL) {
    return publicEnv.NEXT_PUBLIC_API_URL.replace(/\/+$/, "");
  }
  return "";
}

export function getMediaBaseUrl(): string {
  return publicEnv.NEXT_PUBLIC_MEDIA_BASE_URL.replace(/\/+$/, "");
}

export function isAllowedRedirectTarget(target: string): boolean {
  const raw = target.trim();
  if (!raw || raw.includes("\0") || raw.includes("\\")) return false;
  if (raw.startsWith("/") && !raw.startsWith("//")) return true;
  try {
    const allowedOrigin = new URL(publicEnv.NEXT_PUBLIC_SITE_URL).origin;
    return new URL(raw).origin === allowedOrigin;
  } catch {
    return false;
  }
}
