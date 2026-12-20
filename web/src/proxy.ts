import { NextResponse, type NextRequest } from "next/server";
import { API_ROUTES } from "@/lib/api-routes";
import {
  getBrowserApiBaseUrl,
  getMediaBaseUrl,
  getServerApiInternalUrl,
  isAllowedRedirectTarget,
} from "@/lib/env";

const SKIP_REDIRECT_PREFIXES = [
  "/_next",
  "/api",
  "/brand",
  "/icons",
  "/fonts",
  "/favicon.ico",
  "/robots.txt",
  "/sitemap.xml",
  "/llms.txt",
  "/admin",
];

function originFromUrl(raw: string | undefined, fallback: string): string {
  try {
    return new URL(raw ?? fallback).origin;
  } catch {
    return fallback;
  }
}

function buildCsp(nonce: string): string {
  const apiOrigin = originFromUrl(getBrowserApiBaseUrl(), "");
  const mediaOrigin = originFromUrl(getMediaBaseUrl(), "");
  const imgSources = Array.from(
    new Set(["'self'", "data:", "blob:", mediaOrigin, apiOrigin].filter(Boolean)),
  ).join(" ");
  const connectSources = Array.from(
    new Set(["'self'", apiOrigin].filter(Boolean)),
  ).join(" ");

  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'`,
    "style-src 'self' 'unsafe-inline'",
    `img-src ${imgSources}`,
    "font-src 'self' data:",
    `connect-src ${connectSources}`,
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
  ].join("; ");
}

function applySecurityHeaders(response: NextResponse, nonce: string): NextResponse {
  response.headers.set("Content-Security-Policy", buildCsp(nonce));
  response.headers.set(
    "Strict-Transport-Security",
    "max-age=63072000; includeSubDomains; preload",
  );
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("X-Frame-Options", "DENY");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  response.headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  response.headers.set("x-nonce", nonce);
  return response;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const nonceBytes = new Uint8Array(16);
  crypto.getRandomValues(nonceBytes);
  const nonce = btoa(String.fromCharCode(...nonceBytes));

  const shouldCheckRedirect =
    pathname !== "/" &&
    !SKIP_REDIRECT_PREFIXES.some((prefix) => pathname.startsWith(prefix)) &&
    !/\.[a-zA-Z0-9]+$/.test(pathname);

  if (shouldCheckRedirect) {
    const apiBase = getServerApiInternalUrl();

    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 350);
      const res = await fetch(
        `${apiBase}${API_ROUTES.redirectsLookup(pathname)}`,
        { signal: controller.signal, cache: "no-store" },
      );
      clearTimeout(timer);

      if (res.ok) {
        const data = (await res.json()) as { to_path?: string; status_code?: number };
        if (data.to_path && isAllowedRedirectTarget(data.to_path)) {
          const target = /^https?:\/\//i.test(data.to_path)
            ? data.to_path
            : new URL(data.to_path, request.url);
          const status = data.status_code === 302 ? 302 : 301;
          return applySecurityHeaders(NextResponse.redirect(target, { status }), nonce);
        }
      }
    } catch {
      // Fail open on redirect lookup timeout so storefront availability is never blocked.
    }
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  return applySecurityHeaders(response, nonce);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
