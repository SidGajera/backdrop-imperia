import type { ImageLoaderProps } from "next/image";

export const MEDIA_WIDTHS = [320, 640, 960, 1280, 1920] as const;

export function getMediaCdnBaseUrl(): string {
  const raw =
    process.env.NEXT_PUBLIC_MEDIA_CDN_URL ??
    "http://localhost:8000/api/v1/media/files";
  return raw.replace(/\/+$/, "");
}

export function pickMediaWidth(requestedWidth: number): number {
  for (const candidate of MEDIA_WIDTHS) {
    if (candidate >= requestedWidth) {
      return candidate;
    }
  }
  return 1920;
}

export function getMediaVariantUrl(objectKey: string, width: number, format: "webp" | "avif" = "webp"): string {
  const cleanKey = objectKey.replace(/^\/+/, "");
  const snappedWidth = pickMediaWidth(width);
  const replaced = cleanKey.replace(/\/[^/]+\.(webp|avif|jpe?g|png)$/i, `/${snappedWidth}.${format}`);
  return `${getMediaCdnBaseUrl()}/${replaced}`;
}

export function mediaImageLoader({ src, width }: ImageLoaderProps): string {
  if (src.startsWith("http://") || src.startsWith("https://")) {
    return src;
  }
  if (src.startsWith("/brand/") || src.startsWith("/icons/")) {
    return src;
  }
  return getMediaVariantUrl(src, width, "webp");
}
