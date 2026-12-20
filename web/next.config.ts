import type { NextConfig } from "next";

const mediaHostname = process.env.NEXT_PUBLIC_MEDIA_CDN_URL
  ? new URL(process.env.NEXT_PUBLIC_MEDIA_CDN_URL).hostname
  : "media.backdropimperia.com";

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
    remotePatterns: [
      {
        protocol: "https",
        hostname: mediaHostname,
      },
      {
        protocol: "http",
        hostname: "localhost",
        port: "8000",
      },
      {
        protocol: "http",
        hostname: "127.0.0.1",
        port: "8000",
      },
    ],
  },
};

export default nextConfig;
