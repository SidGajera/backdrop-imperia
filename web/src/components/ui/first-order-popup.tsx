"use client";

import Link from "next/link";
import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import { getPublicSiteSettings } from "@/lib/api-client";

const SESSION_KEY = "bi_first_order_popup_dismissed_v1";

export function FirstOrderPopup() {
  const [offerText, setOfferText] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    try {
      if (window.sessionStorage.getItem(SESSION_KEY) === "1") return;
    } catch {
      return;
    }

    let cancelled = false;
    getPublicSiteSettings()
      .then((settings) => {
        if (cancelled) return;
        const text = (settings.first_order_offer_text ?? "").trim();
        if (!text) return;
        setOfferText(text);
        setOpen(true);
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, []);

  function dismiss() {
    setOpen(false);
    try {
      window.sessionStorage.setItem(SESSION_KEY, "1");
    } catch {
      // Ignore storage restrictions.
    }
  }

  if (!open || !offerText) return null;

  return (
    <div
      role="dialog"
      aria-label="First order offer"
      className="fixed bottom-4 left-4 right-4 z-40 mx-auto max-w-[420px] rounded-[2px] border border-rule bg-ink p-5 text-ivory shadow-lg sm:left-6 sm:right-auto sm:mx-0"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-body text-[11px] font-semibold uppercase tracking-[1.5px] text-gold-light">
            Welcome note
          </p>
          <p className="mt-2 font-body text-[14.5px] leading-[1.55] text-ivory">
            {offerText}
          </p>
        </div>
        <button
          type="button"
          onClick={dismiss}
          aria-label="Close offer note"
          className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-[2px] text-ivory/80 hover:bg-ivory/10 hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>
      <div className="mt-4 flex items-center gap-3">
        <Link
          href="/shop"
          onClick={dismiss}
          className={buttonClasses({
            variant: "primary",
            size: "compact",
            className: "min-h-[44px] bg-gold text-ink hover:bg-gold-light",
          })}
        >
          Browse backdrops
        </Link>
        <button
          type="button"
          onClick={dismiss}
          className="min-h-[44px] px-2 font-body text-[13px] text-ivory/80 underline underline-offset-4 hover:text-ivory"
        >
          No thanks
        </button>
      </div>
    </div>
  );
}
