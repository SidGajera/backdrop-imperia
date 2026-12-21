"use client";

import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";

export default function AccountError({ reset }: { reset: () => void }) {
  return (
    <section className="py-16">
      <Container className="max-w-[560px] text-center">
        <h1 className="font-display text-[40px] font-medium text-ink">
          Could not load your account
        </h1>
        <p className="mt-3 font-body text-[15px] text-muted">
          Something went wrong while loading this page. Your saved details are safe.
        </p>
        <button
          type="button"
          onClick={reset}
          className={buttonClasses({ variant: "primary", size: "md", className: "mt-6" })}
        >
          Try again
        </button>
      </Container>
    </section>
  );
}
