"use client";

import { X } from "lucide-react";
import { Suspense, useEffect, useId } from "react";
import { SignInCard } from "@/components/account/sign-in-card";
import { Logo } from "@/components/ui/logo";

export function LoginModal({
  open,
  onClose,
  onSignedIn,
}: {
  open: boolean;
  onClose: () => void;
  onSignedIn?: () => void;
}) {
  const titleId = useId();

  useEffect(() => {
    if (!open) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/55 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="relative max-h-[90dvh] w-full max-w-[460px] overflow-y-auto rounded-[2px] border border-rule bg-linen p-6 shadow-2xl sm:p-8">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close sign in popup"
          className="absolute right-3 top-3 inline-flex h-[44px] w-[44px] items-center justify-center rounded-[2px] text-ink transition-colors hover:bg-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          <X className="h-5 w-5" strokeWidth={1.7} aria-hidden="true" />
        </button>

        <div className="mb-5 pr-10">
          <Logo tone="light" className="h-[22px] w-auto" />
          <h2
            id={titleId}
            className="mt-4 font-display text-[36px] font-medium leading-[1.04] text-ink"
          >
            Sign in
          </h2>
          <p className="mt-1.5 font-body text-[14px] text-muted">
            Stay on this page. Enter your email to get a 6 digit OTP.
          </p>
        </div>

        <Suspense fallback={<div className="h-48 rounded-[2px] bg-ivory/60" />}>
          <SignInCard
            compact
            onSuccess={() => {
              onClose();
              onSignedIn?.();
            }}
          />
        </Suspense>
      </div>
    </div>
  );
}
