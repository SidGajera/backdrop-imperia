"use client";

import Image, { type ImageProps } from "next/image";
import { mediaImageLoader } from "@/lib/media-loader";

export type MediaImageProps = Omit<ImageProps, "src" | "loader"> & {
  objectKey: string;
};

export function MediaImage({
  objectKey,
  alt,
  blurDataURL,
  placeholder,
  sizes = "(max-width: 640px) 100vw, (max-width: 1200px) 50vw, 1280px",
  ...rest
}: MediaImageProps) {
  return (
    <Image
      loader={mediaImageLoader}
      src={objectKey}
      alt={alt}
      sizes={sizes}
      blurDataURL={blurDataURL}
      placeholder={blurDataURL ? (placeholder ?? "blur") : "empty"}
      {...rest}
    />
  );
}
