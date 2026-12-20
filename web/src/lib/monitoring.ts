/**
 * Client-side error reporter with strict PII scrubbing and release tag.
 * Ready for Sentry DSN forwarding without leaking cookies, emails, phones, or tokens.
 */

const SENSITIVE_FIELD_RE =
  /email|phone|mobile|address|gstin|pan|password|secret|token|cookie|authorization|csrf/i;

export type SafeErrorPayload = {
  release: string;
  name: string;
  code: string;
  digest: string | null;
  requestId: string | null;
  path: string | null;
};

export function sanitizeContext(input: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(input)) {
    if (SENSITIVE_FIELD_RE.test(key)) {
      out[key] = "[REDACTED]";
    } else if (value && typeof value === "object" && !Array.isArray(value)) {
      out[key] = sanitizeContext(value as Record<string, unknown>);
    } else {
      out[key] = value;
    }
  }
  return out;
}

export function reportClientError(
  error: Error & { digest?: string; requestId?: string | null; code?: string },
  extra: Record<string, unknown> = {},
): SafeErrorPayload {
  const payload: SafeErrorPayload = {
    release: "backdrop-imperia-web@0.1.0",
    name: error.name || "Error",
    code: error.code || "client_error",
    digest: error.digest ?? null,
    requestId: error.requestId ?? null,
    path: typeof window !== "undefined" ? window.location.pathname : null,
  };
  console.error("Storefront error reported:", {
    ...payload,
    ...sanitizeContext(extra),
  });
  return payload;
}
