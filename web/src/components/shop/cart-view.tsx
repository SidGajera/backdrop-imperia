"use client";

import Link from "next/link";
import { Minus, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import {
  formatInrFromPaise,
  getCart,
  getPublicSiteSettings,
  updateCartItem,
  type CartState,
  type PublicSiteSettings,
} from "@/lib/api-client";
import { buildWhatsAppUrl, cleanPublicValue } from "@/lib/site-config";

export function CartView() {
  const [cart, setCart] = useState<CartState | null>(null);
  const [settings, setSettings] = useState<PublicSiteSettings>({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getCart(), getPublicSiteSettings()])
      .then(([data, s]) => {
        if (cancelled) return;
        setCart(data);
        setSettings(s);
        setError(null);
        window.dispatchEvent(
          new CustomEvent("bi-cart-updated", { detail: { count: data.item_count } }),
        );
      })
      .catch(() => {
        if (!cancelled) {
          setError("Could not load your bag. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function updateQty(itemId: number, quantity: number) {
    setBusyId(itemId);
    setError(null);
    try {
      const data = await updateCartItem(itemId, quantity);
      setCart(data);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: data.item_count } }),
      );
    } catch {
      setError("Could not update quantity. Please try again.");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[320px] items-center justify-center rounded-[2px] border border-rule bg-linen px-6 py-14 text-center font-body text-[15px] text-muted">
        Loading your bag...
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="flex min-h-[320px] items-center justify-center rounded-[2px] border border-error/40 bg-linen px-6 py-14 text-center font-body text-[15px] text-error">
        {error}
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="flex min-h-[320px] flex-col items-center justify-center rounded-[2px] border border-rule bg-linen px-6 py-14 text-center">
        <Icon name="empty-bag" size={56} className="mb-4 text-ink" />
        <h2 className="font-display text-[36px] font-medium text-ink">Your bag is empty.</h2>
        <p className="mx-auto mt-3 max-w-[420px] font-body text-[15px] text-muted">
          Browse washable backdrops printed to order in Surat and pick your size.
        </p>
        <div className="mt-7">
          <Link href="/shop" className={buttonClasses({ variant: "primary", size: "md" })}>
            Shop backdrops
          </Link>
        </div>
      </div>
    );
  }

  const whatsappSummary = cart.items
    .map((item) => `${item.product_name} (${item.size_label} x ${item.quantity})`)
    .join(", ");
  const whatsappUrl = buildWhatsAppUrl(
    `Hello Backdrop Imperia, I would like to confirm my bag: ${whatsappSummary}. Subtotal ${formatInrFromPaise(cart.subtotal_paise)}.`,
  );

  return (
    <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="lg:col-span-8">
        <div className="divide-y divide-rule border-y border-rule">
          {cart.items.map((item) => {
            const busy = busyId === item.id;
            return (
              <div
                key={item.id}
                className="flex flex-col gap-5 py-6 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-center gap-5">
                  <Link
                    href={`/product/${item.product_slug}`}
                    className="relative h-24 w-28 shrink-0 overflow-hidden rounded-[2px] border border-rule bg-placeholder"
                  >
                    {item.media_key ? (
                      <MediaImage
                        objectKey={item.media_key}
                        variant="thumb"
                        alt={item.media_alt ?? item.product_name}
                        fill
                        className="object-cover"
                      />
                    ) : null}
                  </Link>
                  <div>
                    <Link
                      href={`/product/${item.product_slug}`}
                      className="font-display text-[26px] font-medium leading-[1.1] text-ink hover:text-gold-text"
                    >
                      {item.product_name}
                    </Link>
                    <p className="mt-1 font-body text-[13.5px] text-muted">
                      {item.size_label} &middot; Washable fabric
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-6 sm:justify-end">
                  <div className="inline-flex items-center rounded-[2px] border border-ink bg-ivory">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => updateQty(item.id, item.quantity - 1)}
                      aria-label={`Decrease quantity of ${item.product_name}`}
                      className="inline-flex h-[44px] w-[40px] items-center justify-center text-ink hover:bg-linen disabled:opacity-50"
                    >
                      <Minus className="h-3.5 w-3.5" strokeWidth={1.8} aria-hidden="true" />
                    </button>
                    <span className="min-w-[32px] text-center font-body text-[14px] font-medium text-ink">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => updateQty(item.id, item.quantity + 1)}
                      aria-label={`Increase quantity of ${item.product_name}`}
                      className="inline-flex h-[44px] w-[40px] items-center justify-center text-ink hover:bg-linen disabled:opacity-50"
                    >
                      <Plus className="h-3.5 w-3.5" strokeWidth={1.8} aria-hidden="true" />
                    </button>
                  </div>

                  <p className="min-w-[80px] text-right font-body text-[16px] font-medium text-ink">
                    {formatInrFromPaise(item.line_total_paise)}
                  </p>

                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => updateQty(item.id, 0)}
                    aria-label={`Remove ${item.product_name}`}
                    className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-[2px] text-muted hover:bg-linen hover:text-error disabled:opacity-50"
                  >
                    <Trash2 className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        <Link
          href="/shop"
          className="mt-6 inline-flex min-h-[44px] items-center font-body text-[14px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
        >
          Keep shopping
        </Link>
      </div>

      <aside className="lg:col-span-4">
        <div className="rounded-[2px] bg-linen p-7">
          <h2 className="font-display text-[32px] font-medium leading-none text-ink">
            Summary
          </h2>

          <dl className="mt-6 space-y-3 font-body text-[14.5px]">
            <div className="flex items-center justify-between gap-4">
              <dt className="text-muted">Subtotal</dt>
              <dd className="font-medium text-ink">
                {formatInrFromPaise(cart.subtotal_paise)}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-muted">Delivery</dt>
              <dd className="text-right font-medium text-ink">
                {cart.shipping_status === "pending_pin"
                  ? "Calculated at checkout"
                  : cart.shipping_paise > 0
                    ? formatInrFromPaise(cart.shipping_paise)
                    : "Free"}
              </dd>
            </div>
            {(cart.amount_to_free_shipping_paise ?? 0) > 0 ? (
              <p className="font-body text-[12px] text-muted">
                Add {formatInrFromPaise(cart.amount_to_free_shipping_paise ?? 0)} more for free delivery.
              </p>
            ) : null}
            <div className="flex items-center justify-between gap-4 border-t border-rule pt-4 text-[17px]">
              <dt className="font-semibold text-ink">Total</dt>
              <dd className="font-semibold text-ink">
                {formatInrFromPaise(cart.total_paise)}
              </dd>
            </div>
          </dl>

          {(() => {
            const onlineOn = settings.payment_online_enabled !== "false";
            const waOn = settings.payment_whatsapp_enabled !== "false";
            const codOn = settings.cod_enabled === "true";
            const methodsLabel = cleanPublicValue(settings.payment_methods_label);
            if (!onlineOn && !waOn && !codOn) return null;
            return (
              <p className="mt-4 font-body text-[12.5px] text-muted">
                {onlineOn && methodsLabel ? `${methodsLabel}. ` : ""}
                {codOn ? "Cash on Delivery available on eligible orders. " : ""}
                GST invoice included.
              </p>
            );
          })()}

          <div className="mt-6 flex flex-col gap-3">
            <Link
              href="/checkout"
              className={buttonClasses({
                variant: "primary",
                size: "md",
                fullWidth: true,
              })}
            >
              Checkout
            </Link>
            {settings.payment_whatsapp_enabled !== "false" ? (
              <a
                href={whatsappUrl}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses({
                  variant: "outline",
                  size: "md",
                  fullWidth: true,
                })}
              >
                Or confirm on WhatsApp
              </a>
            ) : null}
          </div>

          {settings.payment_whatsapp_enabled !== "false" ? (
            <p className="mt-4 font-body text-[12.5px] leading-[1.55] text-muted">
              We confirm size, print and delivery date with you on WhatsApp before
              production starts.
            </p>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
