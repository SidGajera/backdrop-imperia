"use client";

import { Heart, Plus, X } from "lucide-react";
import { useState } from "react";
import { LoginModal } from "@/components/account/login-modal";
import { accountApi, AccountApiError } from "@/lib/account-client";
import {
  addCartItem,
  ApiError,
  formatInrFromPaise,
  getProduct,
  type ProductVariant,
} from "@/lib/api-client";

export function ProductCardActions({
  productId,
  productSlug,
  productName,
}: {
  productId: number;
  productSlug: string;
  productName: string;
}) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const [variants, setVariants] = useState<ProductVariant[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);
  const [saved, setSaved] = useState(false);

  async function toggleQuickAdd() {
    if (pickerOpen) {
      setPickerOpen(false);
      return;
    }
    setPickerOpen(true);
    setStatus(null);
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

  async function quickAddVariant(v: ProductVariant) {
    setLoading(true);
    setStatus(null);
    try {
      const cart = await addCartItem(v.id, 1);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: cart.item_count } }),
      );
      setStatus(`Added ${v.size_label} to bag.`);
      setPickerOpen(false);
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not add to bag.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveShortlist() {
    const hasSession =
      typeof document !== "undefined" &&
      document.cookie.split(";").some((p) => p.trim().startsWith("bi_cust_csrf="));
    if (!hasSession) {
      setLoginOpen(true);
      return;
    }
    try {
      const lists = await accountApi.shortlists();
      const firstId = lists[0]?.id;
      if (!firstId) {
        setStatus("Open Account to create a shortlist first.");
        return;
      }
      await accountApi.addShortlistItem(firstId, productId);
      setSaved(true);
      setStatus("Saved to shortlist.");
    } catch (err) {
      if (err instanceof AccountApiError && err.status === 401) {
        setLoginOpen(true);
        return;
      }
      setStatus(err instanceof AccountApiError ? err.message : "Could not save item.");
    }
  }

  return (
    <div className="mt-2.5 space-y-2">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={toggleQuickAdd}
          aria-expanded={pickerOpen}
          className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-[2px] border border-rule bg-ivory px-3 font-body text-[12.5px] font-medium text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          {pickerOpen ? (
            <>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Close</span>
            </>
          ) : (
            <>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Quick add</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={handleSaveShortlist}
          aria-label={`Save ${productName} to shortlist`}
          aria-pressed={saved}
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
          {loading && !variants ? (
            <p className="font-body text-[12px] text-muted">Loading sizes...</p>
          ) : variants && variants.length > 0 ? (
            <div className="grid grid-cols-2 gap-1.5">
              {variants.map((v) => (
                <button
                  key={v.id}
                  type="button"
                  disabled={loading || v.stock_qty === 0}
                  onClick={() => quickAddVariant(v)}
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

      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onSignedIn={() => {
          setLoginOpen(false);
          void handleSaveShortlist();
        }}
      />
    </div>
  );
}
