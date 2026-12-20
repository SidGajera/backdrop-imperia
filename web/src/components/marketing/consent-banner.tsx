"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import { readConsent, saveConsent } from "@/lib/analytics";

export function ConsentBanner() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const existing = readConsent();
    if (existing === null) {
      const id = window.setTimeout(() => setVisible(true), 0);
      return () => window.clearTimeout(id);
    }
    return undefined;
  }, []);

  if (!visible) return null;

  return (
    <aside
      role="dialog"
      aria-label="Cookie and analytics preferences"
      className="fixed right-3 bottom-[max(4.75rem,calc(env(safe-area-inset-bottom)+4.75rem))] left-3 z-50 mx-auto max-w-[760px] rounded-[2px] border border-dark-rule bg-ink px-4 py-3.5 text-ivory shadow-lg sm:right-4 sm:bottom-6 sm:left-4 sm:p-5"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
        <p className="font-body text-[12.5px] leading-[1.45] text-ivory/90 sm:text-[13.5px]">
          GA4, Meta, Ads and Clarity stay off until you accept.{" "}
          <Link
            href="/policies#privacy"
            className="underline underline-offset-4 hover:text-gold-light"
          >
            Privacy policy
          </Link>
        </p>
        <div className="flex shrink-0 gap-2.5">
          <button
            type="button"
            onClick={() => {
              saveConsent("rejected");
              setVisible(false);
            }}
            className={buttonClasses({
              variant: "outline",
              size: "compact",
              className: "border-ivory/60 text-ivory hover:bg-ivory hover:text-ink",
            })}
          >
            Decline
          </button>
          <button
            type="button"
            onClick={() => {
              saveConsent("accepted");
              setVisible(false);
            }}
            className={buttonClasses({
              variant: "gold",
              size: "compact",
            })}
          >
            Accept
          </button>
        </div>
      </div>
    </aside>
  );
}
