import { getMediaBaseUrl } from "@/lib/env";
import { mediaUrl } from "@/lib/urls";

export type MediaVariantKind = "main" | "thumb";

export function getMediaCdnBaseUrl(): string {
  return getMediaBaseUrl();
}

export { mediaUrl };

export function toSingleFormatKey(
  objectKey: string,
  variant: MediaVariantKind = "main",
): string {
  const cleanKey = objectKey.replace(/^\/+/, "");
  if (
    cleanKey.startsWith("brand/") ||
    cleanKey.startsWith("icons/") ||
    cleanKey.endsWith("-og-1200w.jpg") ||
    cleanKey.endsWith("-feed-1200w.jpg")
  ) {
    return cleanKey;
  }
  const replaced = cleanKey.replace(
    /-(?:\d+w|main|thumb|blur|original)\.(?:avif|webp|jpe?g|png)$/i,
    `-${variant}.webp`,
  );
  if (replaced !== cleanKey) {
    return replaced;
  }
  return cleanKey;
}

export function getMediaVariantUrl(
  objectKey: string,
  variant: MediaVariantKind = "main",
): string {
  return mediaUrl(toSingleFormatKey(objectKey, variant));
}

export function getMediaMainUrl(objectKey: string): string {
  return getMediaVariantUrl(objectKey, "main");
}

export function getMediaThumbUrl(objectKey: string): string {
  return getMediaVariantUrl(objectKey, "thumb");
}
