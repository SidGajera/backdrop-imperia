import type { NextConfig } from "next";

const LOCAL_HOSTS = new Set([
  "localhost",
  ["127", "0", "0", "1"].join("."),
  "::1",
  "[::1]",
]);

function isStrictProductionBuild(): boolean {
  return (
    process.env.VERCEL_ENV === "production" ||
    process.env.APP_ENV === "production" ||
    process.env.STRICT_PROD_ENV === "1"
  );
}

function isLoopbackHost(hostname: string): boolean {
  return LOCAL_HOSTS.has(hostname.toLowerCase());
}

function parseStrictUrl(name: string, raw: string | undefined): URL {
  const value = (raw ?? "").trim();
  if (!value) {
    throw new Error(
      `Production build failed: ${name} must be set to an HTTPS public URL (not empty).`,
    );
  }
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new Error(`Production build failed: ${name} is not a valid URL.`);
  }
  if (parsed.protocol !== "https:") {
    throw new Error(
      `Production build failed: ${name} must use https:// in production (got ${parsed.protocol}).`,
    );
  }
  if (isLoopbackHost(parsed.hostname)) {
    throw new Error(
      `Production build failed: ${name} must not point to localhost/loopback (${parsed.hostname}).`,
    );
  }
  return parsed;
}

const strictProd = isStrictProductionBuild();
const rawMediaBase = (
  process.env.NEXT_PUBLIC_MEDIA_BASE_URL ||
  process.env.NEXT_PUBLIC_MEDIA_CDN_URL ||
  ""
).trim();

const remotePatterns: NonNullable<NextConfig["images"]>["remotePatterns"] = [];

if (strictProd) {
  const mediaUrl = parseStrictUrl(
    "NEXT_PUBLIC_MEDIA_BASE_URL (or NEXT_PUBLIC_MEDIA_CDN_URL)",
    rawMediaBase,
  );
  parseStrictUrl("API_INTERNAL_URL", process.env.API_INTERNAL_URL);

  remotePatterns.push({
    protocol: "https",
    hostname: mediaUrl.hostname,
    ...(mediaUrl.port ? { port: mediaUrl.port } : {}),
  });
} else {
  if (rawMediaBase) {
    try {
      const parsed = new URL(rawMediaBase);
      const protocol = parsed.protocol === "https:" ? "https" : "http";
      remotePatterns.push({
        protocol,
        hostname: parsed.hostname,
        ...(parsed.port ? { port: parsed.port } : {}),
      });
    } catch {
      throw new Error(
        "Invalid NEXT_PUBLIC_MEDIA_BASE_URL / NEXT_PUBLIC_MEDIA_CDN_URL in next.config.ts.",
      );
    }
  }
  remotePatterns.push(
    {
      protocol: "http",
      hostname: "localhost",
      port: "8000",
    },
    {
      protocol: "http",
      hostname: ["127", "0", "0", "1"].join("."),
      port: "8000",
    },
  );
}

const nextConfig: NextConfig = {
  output: "standalone",
  reactStrictMode: true,
  poweredByHeader: false,
  trailingSlash: false,
  // Ensure dynamic generateMetadata() tags (<meta name="description">, canonical, OG)
  // render inside <head> instead of streaming into <body>.
  htmlLimitedBots: /.*/,
  images: {
    unoptimized: false,
    remotePatterns,
  },
};

export default nextConfig;
