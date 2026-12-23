"use client";

import { Heart, Plus, ShoppingBag, X, Zap } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { accountApi } from "@/lib/account-client";
import {
  addCartItem,
  ApiError,
  formatInrFromPaise,
  getProduct,
  type ProductVariant,
} from "@/lib/api-client";
import { isFavourite, toggleFavourite } from "@/lib/favourites";
import { ROUTES } from "@/lib/routes";

export function ProductCardActions({
  productId,
  productSlug,
  productName,
  startingPricePaise = 0,
  thumbKey = null,
}: {
  productId?: number;
  productSlug: string;
  productName: string;
  startingPricePaise?: number;
  thumbKey?: string | null;
}) {
  const router = useRouter();
  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickerIntent, setPickerIntent] = useState<"add" | "buy">("add");
  const [variants, setVariants] = useState<ProductVariant[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const sync = () => setSaved(isFavourite(productSlug));
    const timer = window.setTimeout(sync, 0);
    window.addEventListener("bi-favourites-updated", sync);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("bi-favourites-updated", sync);
    };
  }, [productSlug]);

  async function ensureVariants() {
    if (variants !== null) return;
    setLoading(true);
    try {
      const detail = await getProduct(productSlug);
      setVariants(detail.variants ?? []);
    } catch {
      setStatus("Could not load sizes.");
      setVariants([]);
    } finally {
      setLoading(false);
    }
  }

  async function openPicker(intent: "add" | "buy") {
    if (pickerOpen && pickerIntent === intent) {
      setPickerOpen(false);
      return;
    }
    setPickerIntent(intent);
    setPickerOpen(true);
    setStatus(null);
    await ensureVariants();
  }

  async function quickSelectVariant(v: ProductVariant) {
    setLoading(true);
    setStatus(null);
    try {
      const cart = await addCartItem(v.id, 1);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: cart.item_count } }),
      );
      if (pickerIntent === "buy") {
        router.push(ROUTES.checkout);
        return;
      }
      setStatus(`Added ${v.size_label} to bag.`);
      setPickerOpen(false);
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not add to bag.");
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleFavourite() {
    const res = toggleFavourite({
      productId,
      slug: productSlug,
      name: productName,
      startingPricePaise,
      thumbKey,
    });
    setSaved(res.saved);
    setStatus(res.saved ? "Saved to favourites." : "Removed from favourites.");

    // Best-effort sync with MySQL shortlist when customer is signed in
    const hasSession =
      typeof document !== "undefined" &&
      document.cookie.split(";").some((p) => p.trim().startsWith("bi_cust_csrf="));
    if (hasSession && res.saved) {
      try {
        let resolvedId = productId;
        if (!resolvedId) {
          const detail = await getProduct(productSlug);
          resolvedId = detail.id;
        }
        const lists = await accountApi.shortlists();
        const firstId = lists[0]?.id;
        if (firstId && resolvedId) {
          await accountApi.addShortlistItem(firstId, resolvedId);
        }
      } catch {
        // Keep local favourite cleanly even if remote shortlist sync fails.
      }
    }
  }

  return (
    <div className="mt-2.5 space-y-2">
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          onClick={() => void openPicker("add")}
          aria-expanded={pickerOpen && pickerIntent === "add"}
          aria-label={`Quick add ${productName}`}
          className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1 whitespace-nowrap rounded-[2px] border border-rule bg-ivory px-2.5 font-body text-[12px] font-medium text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          {pickerOpen && pickerIntent === "add" ? (
            <>
              <X className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Close</span>
            </>
          ) : (
            <>
              <Plus className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Add</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={() => void openPicker("buy")}
          aria-expanded={pickerOpen && pickerIntent === "buy"}
          className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1 whitespace-nowrap rounded-[2px] border border-ink bg-ink px-2.5 font-body text-[12px] font-medium text-ivory transition-colors hover:bg-ink-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          {pickerOpen && pickerIntent === "buy" ? (
            <>
              <X className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Close</span>
            </>
          ) : (
            <>
              <Zap className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Buy</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={() => void handleToggleFavourite()}
          aria-label={
            saved
              ? `Remove ${productName} from favourites`
              : `Save ${productName} to favourites`
          }
          aria-pressed={saved}
          title={saved ? "Saved in favourites" : "Save to favourites"}
          className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-[2px] border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          <Heart
            className="h-4 w-4"
            fill={saved ? "currentColor" : "none"}
            strokeWidth={1.6}
            aria-hidden="true"
          />
        </button>
      </div>

      {pickerOpen ? (
        <div className="rounded-[2px] border border-rule bg-linen p-2.5">
          <p className="mb-1.5 inline-flex items-center gap-1 font-body text-[11px] font-semibold uppercase tracking-[0.06em] text-ink">
            {pickerIntent === "buy" ? (
              <>
                <Zap className="h-3 w-3 text-gold-text" aria-hidden="true" />
                <span>Pick size to buy now</span>
              </>
            ) : (
              <>
                <ShoppingBag className="h-3 w-3 text-gold-text" aria-hidden="true" />
                <span>Pick size to add</span>
              </>
            )}
          </p>
          {loading && !variants ? (
            <p className="font-body text-[12px] text-muted">Loading sizes...</p>
          ) : variants && variants.length > 0 ? (
            <div className="grid grid-cols-2 gap-1.5">
              {variants.map((v) => (
                <button
                  key={v.id}
                  type="button"
                  disabled={loading || v.stock_qty === 0}
                  onClick={() => void quickSelectVariant(v)}
                  className="min-h-[44px] rounded-[2px] border border-rule bg-ivory px-2 py-1 text-left font-body text-[11.5px] leading-tight text-ink transition-colors hover:border-ink disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <span className="block font-medium">{v.size_label}</span>
                  <span className="text-muted">
                    {v.stock_qty === 0 ? "Sold out" : formatInrFromPaise(v.price_paise)}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <p className="font-body text-[12px] text-muted">Open product page for options.</p>
          )}
        </div>
      ) : null}

      {status ? (
        <p role="status" className="font-body text-[12px] text-ink">
          {status}
        </p>
      ) : null}
    </div>
  );
}
