"use client";

import Image, { type ImageProps } from "next/image";
import { useState } from "react";
import { mediaImageLoader } from "@/lib/media-loader";

export type MediaImageProps = Omit<ImageProps, "src" | "loader"> & {
  objectKey: string;
};

export function MediaImage({
  objectKey,
  alt,
  blurDataURL,
  placeholder,
  priority,
  fetchPriority,
  sizes = "(max-width: 640px) 100vw, (max-width: 1200px) 50vw, 1280px",
  className,
  onError,
  ...rest
}: MediaImageProps) {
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

  return (
    <Image
      loader={mediaImageLoader}
      src={objectKey}
      alt={alt}
      sizes={sizes}
      priority={priority}
      fetchPriority={fetchPriority ?? (priority ? "high" : undefined)}
      blurDataURL={blurDataURL}
      placeholder={blurDataURL ? (placeholder ?? "blur") : "empty"}
      className={className}
      onError={(event) => {
        console.error(`Media failed to load for storage_key="${objectKey}"`);
        setFailed(true);
        onError?.(event);
      }}
      {...rest}
    />
  );
}
