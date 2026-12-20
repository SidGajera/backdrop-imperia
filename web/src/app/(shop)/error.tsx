"use client";

import { ErrorFallback } from "@/components/ui/error-fallback";

export default function ShopSegmentError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <ErrorFallback
      error={error}
      reset={reset}
      title="We could not load this backdrop right now."
      description="The catalog service is temporarily unavailable. Please retry in a moment."
    />
  );
}
