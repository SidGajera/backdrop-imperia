"use client";

import { ErrorFallback } from "@/components/ui/error-fallback";

export default function AdminSegmentError({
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
      title="Admin panel unavailable."
      description="Could not reach the backend API right now. Please retry once the API is running."
    />
  );
}
