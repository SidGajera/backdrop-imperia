"use client";

import { useState, type CSSProperties, type ImgHTMLAttributes } from "react";
import { getMediaVariantUrl, type MediaVariantKind } from "@/lib/media-loader";

export type MediaImageProps = Omit<
  ImgHTMLAttributes<HTMLImageElement>,
  "src" | "srcSet" | "alt" | "loading" | "decoding"
> & {
  objectKey: string;
  alt: string;
  variant?: MediaVariantKind;
  fill?: boolean;
  priority?: boolean;
  fetchPriority?: "high" | "low" | "auto";
  blurDataURL?: string;
  placeholder?: "blur" | "empty";
  /** Retained for backward-compatibility with existing call sites; ignored in single-format mode. */
  sizes?: string;
};

export function MediaImage({
  objectKey,
  alt,
  variant = "main",
  fill = false,
  priority = false,
  fetchPriority,
  blurDataURL,
  placeholder,
  sizes: _sizes,
  width,
  height,
  className,
  style,
  onError,
  ...rest
}: MediaImageProps) {
  void _sizes;
  const [failed, setFailed] = useState(false);

  if (failed || !objectKey) {
    return (
      <div
        role="img"
        aria-label={alt || "Photo unavailable"}
        className={`flex h-full w-full items-center justify-center bg-placeholder p-4 text-center ${className ?? ""}`}
      >
        <span className="font-body text-[12px] uppercase tracking-[1.2px] text-[#3D4841]">
          Photo pending
        </span>
      </div>
    );
  }

  const src =
    objectKey.startsWith("/brand/") || objectKey.startsWith("/icons/")
      ? objectKey
      : /^https?:\/\//i.test(objectKey)
        ? objectKey.replace(/-(?:\d+w|main|thumb|blur)\.(?:avif|webp)$/i, `-${variant}.webp`)
        : getMediaVariantUrl(objectKey, variant);

  const useBlur = Boolean(blurDataURL) && placeholder !== "empty";
  const mergedStyle: CSSProperties = {
    ...(fill ? { position: "absolute", inset: 0, width: "100%", height: "100%" } : {}),
    ...(useBlur
      ? {
          backgroundImage: `url("${blurDataURL}")`,
          backgroundSize: "cover",
          backgroundPosition: "center",
        }
      : {}),
    ...style,
  };

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      width={fill ? undefined : width}
      height={fill ? undefined : height}
      loading={priority ? "eager" : "lazy"}
      decoding={priority ? "sync" : "async"}
      fetchPriority={fetchPriority ?? (priority ? "high" : undefined)}
      className={className}
      style={mergedStyle}
      onError={(event) => {
        console.error(`Media failed to load for storage_key="${objectKey}"`);
        setFailed(true);
        onError?.(event);
      }}
      {...rest}
    />
  );
}
