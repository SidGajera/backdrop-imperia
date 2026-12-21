"use client";

import { useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { accountApi, AccountApiError } from "@/lib/account-client";

export function BackInStockForm({
  productId,
  variantId,
  sizeLabel,
}: {
  productId: number;
  variantId: number;
  sizeLabel: string;
}) {
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!email.trim()) {
      setError("Enter an email address for this alert.");
      return;
    }
    if (!consent) {
      setError("Tick the box so we can send one email when it returns.");
      return;
    }
    setBusy(true);
    try {
      await accountApi.backInStock(productId, variantId, email.trim());
      setDone(true);
    } catch (err) {
      setError(
        err instanceof AccountApiError ? err.message : "Could not save alert right now.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <p
        role="status"
        className="rounded-[2px] border border-ink/30 bg-linen px-4 py-3 font-body text-[14px] text-ink"
      >
        We will email you once {sizeLabel} is back in stock.
      </p>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3 rounded-[2px] border border-rule bg-linen p-4">
      <p className="font-body text-[13.5px] font-semibold text-ink">
        {sizeLabel} is currently sold out
      </p>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          type="email"
          name="back_in_stock_email"
          aria-label="Email for restock notification"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button
          type="submit"
          disabled={busy}
          className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px] shrink-0" })}
        >
          {busy ? "Saving..." : "Notify me"}
        </button>
      </div>
      <label className="flex cursor-pointer items-start gap-2 font-body text-[12.5px] text-muted">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          className="mt-0.5 h-4 w-4 shrink-0 accent-ink"
        />
        <span>Send me a one-time email when this size is back in stock.</span>
      </label>
      {error ? (
        <p role="alert" className="font-body text-[13px] text-error">
          {error}
        </p>
      ) : null}
    </form>
  );
}
