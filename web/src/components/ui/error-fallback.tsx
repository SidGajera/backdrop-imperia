"use client";

import Link from "next/link";
import { useEffect } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { ROUTES } from "@/lib/routes";

type ErrorFallbackProps = {
  error: Error & { digest?: string };
  reset: () => void;
  title?: string;
  description?: string;
};

export function ErrorFallback({
  error,
  reset,
  title = "This page is temporarily unavailable.",
  description = "We could not load the latest store data right now. Please try again in a moment or head back to the shop.",
}: ErrorFallbackProps) {
  useEffect(() => {
    console.error("Storefront error boundary:", {
      name: error.name,
      digest: error.digest ?? "none",
    });
  }, [error]);

  return (
    <section className="py-16 lg:py-24">
      <Container className="max-w-[640px] text-center">
        <Eyebrow>Temporary issue</Eyebrow>
        <h1 className="mt-4 font-display text-[42px] font-medium leading-[1.04] tracking-[-0.02em] text-ink sm:text-[54px]">
          {title}
        </h1>
        <p className="mt-4 font-body text-[16px] leading-[1.65] text-muted">
          {description}
        </p>
        {error.digest ? (
          <p className="mt-3 font-body text-[12.5px] text-muted">
            Reference ID: {error.digest}
          </p>
        ) : null}
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <button
            type="button"
            onClick={() => reset()}
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            Try again
          </button>
          <Link
            href={ROUTES.shop}
            className={buttonClasses({ variant: "outline", size: "md" })}
          >
            Browse backdrops
          </Link>
        </div>
      </Container>
    </section>
  );
}
