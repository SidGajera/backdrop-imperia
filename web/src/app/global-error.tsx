"use client";

import { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Global error boundary:", { digest: error.digest ?? "none" });
  }, [error]);

  return (
    <html lang="en-IN">
      <body className="flex min-h-screen items-center justify-center bg-ivory px-6 py-16 font-body text-ink">
        <div className="max-w-[560px] text-center">
          <p className="text-[12px] font-semibold uppercase tracking-[1.6px] text-gold-text">
            Backdrop Imperia
          </p>
          <h1 className="mt-4 font-display text-[44px] font-medium leading-[1.05]">
            Temporarily unavailable.
          </h1>
          <p className="mt-4 text-[16px] leading-[1.65] text-muted">
            Something interrupted loading the storefront. Please try again.
          </p>
          {error.digest ? (
            <p className="mt-3 text-[12.5px] text-muted">
              Reference ID: {error.digest}
            </p>
          ) : null}
          <div className="mt-8 flex justify-center gap-3">
            <button
              type="button"
              onClick={() => reset()}
              className="min-h-[48px] rounded-[2px] bg-ink px-6 text-[14px] font-medium text-ivory"
            >
              Try again
            </button>
          </div>
        </div>
      </body>
    </html>
  );
}
