import type { ImageLoaderProps } from "next/image";
import { getMediaBaseUrl } from "@/lib/env";
import { mediaUrl } from "@/lib/urls";

export const MEDIA_WIDTHS = [320, 640, 960, 1280, 1920] as const;

export function getMediaCdnBaseUrl(): string {
  return getMediaBaseUrl();
}

export { mediaUrl };

export function pickMediaWidth(requestedWidth: number): number {
  for (const candidate of MEDIA_WIDTHS) {
    if (candidate >= requestedWidth) {
      return candidate;
    }
  }
  return 1920;
}

export function getMediaVariantUrl(
  objectKey: string,
  width: number,
  format: "webp" | "avif" = "webp",
): string {
  const cleanKey = objectKey.replace(/^\/+/, "");
  const snappedWidth = pickMediaWidth(width);
  const shardedMatch = cleanKey.match(/^(.*-\d{2,}-)\d+w\.(webp|avif|jpe?g|png)$/i);
  if (shardedMatch && shardedMatch[1]) {
    return mediaUrl(`${shardedMatch[1]}${snappedWidth}w.${format}`);
  }
  const replaced = cleanKey.replace(
    /\/[^/]+\.(webp|avif|jpe?g|png)$/i,
    `/${snappedWidth}.${format}`,
  );
  return mediaUrl(replaced);
}

export function mediaImageLoader({ src, width }: ImageLoaderProps): string {
  if (/^https?:\/\//i.test(src)) {
    return src;
  }
  if (src.startsWith("/brand/") || src.startsWith("/icons/")) {
    return src;
  }
  return getMediaVariantUrl(src, width, "webp");
}
