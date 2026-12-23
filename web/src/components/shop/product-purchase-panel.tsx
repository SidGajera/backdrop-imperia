"use client";

import {
  Check,
  Copy,
  Heart,
  Minus,
  Plus,
  ShoppingBag,
  Star,
  Tag,
  Truck,
  Zap,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { BackInStockForm } from "@/components/shop/back-in-stock-form";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import { trackMarketingEvent } from "@/lib/analytics";
import {
  ApiError,
  addCartItem,
  formatInrFromPaise,
  getShippingEstimate,
  type ActiveCouponPublic,
  type ProductDetail,
  type ShippingEstimateResponse,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { isFavourite, toggleFavourite } from "@/lib/favourites";
import { ROUTES } from "@/lib/routes";
import { buildWhatsAppUrl, cleanPublicValue, siteConfig } from "@/lib/site-config";
import { siteUrl } from "@/lib/urls";

type ProductPurchasePanelProps = {
  product: ProductDetail;
  activeCoupons?: ActiveCouponPublic[];
};

function formatCountdown(endsAtIso: string, nowMs: number): string | null {
  const diff = new Date(endsAtIso).getTime() - nowMs;
  if (diff <= 0) return null;
  const totalSec = Math.floor(diff / 1000);
  const days = Math.floor(totalSec / 86400);
  const hrs = Math.floor((totalSec % 86400) / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  if (days > 0) return `${days}d ${pad(hrs)}h ${pad(mins)}m`;
  return `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
}

function couponLabel(c: ActiveCouponPublic): string {
  if (c.discount_type === "percent") {
    return `${c.discount_value}% off`;
  }
  return `Flat ${formatInrFromPaise(c.discount_value)} off`;
}

export function ProductPurchasePanel({
  product,
  activeCoupons = [],
}: ProductPurchasePanelProps) {
  const router = useRouter();
  const safeVariants = product.variants ?? [];
  const safeMedia = useMemo(
    () => (product.media ?? []).filter((m) => m.asset_type !== "video"),
    [product.media],
  );
  const [selectedVariantId, setSelectedVariantId] = useState<number>(
    safeVariants[0]?.id ?? 0,
  );
  const [qty, setQty] = useState<number>(1);
  const [activeMediaIndex, setActiveMediaIndex] = useState(0);
  const [adding, setAdding] = useState(false);
  const [buyingNow, setBuyingNow] = useState(false);
  const [isFav, setIsFav] = useState(false);
  const [sizeGuideOpen, setSizeGuideOpen] = useState(false);

  useEffect(() => {
    const sync = () => setIsFav(isFavourite(product.slug));
    const t = window.setTimeout(sync, 0);
    window.addEventListener("bi-favourites-updated", sync);
    return () => {
      window.clearTimeout(t);
      window.removeEventListener("bi-favourites-updated", sync);
    };
  }, [product.slug]);
  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [pinCode, setPinCode] = useState("");
  const [pinLoading, setPinLoading] = useState(false);
  const [pinError, setPinError] = useState<string | null>(null);
  const [pinResult, setPinResult] = useState<ShippingEstimateResponse | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const hasExpiringCoupon = activeCoupons.some((c) => Boolean(c.ends_at));

  // Real live tick ONLY when at least one active MySQL coupon has a real ends_at date
  useEffect(() => {
    if (!hasExpiringCoupon) return;
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [hasExpiringCoupon]);

  const selectedVariant =
    safeVariants.find((v) => v.id === selectedVariantId) ?? safeVariants[0];
  const activeMedia = safeMedia[activeMediaIndex] ?? null;
  const lineTotalPaise =
    (selectedVariant?.price_paise ?? product.starting_price_paise) * qty;

  const canonicalProductUrl = siteUrl(ROUTES.product(product.slug));
  const whatsappUrl = buildWhatsAppUrl(
    `Hello Backdrop Imperia, I have a question about ${product.name} (${selectedVariant?.size_label ?? "standard size"}). ${canonicalProductUrl}`,
  );

  useEffect(() => {
    void trackMarketingEvent("view_item", {
      item_id: product.slug,
      item_name: product.name,
      currency: "INR",
      value: (product.starting_price_paise ?? 0) / 100,
    });
  }, [product.slug, product.name, product.starting_price_paise]);

  async function checkPinEstimate() {
    const clean = pinCode.replace(/\D/g, "");
    if (clean.length !== 6 || clean.startsWith("0")) {
      setPinResult(null);
      setPinError("Enter a valid 6-digit Indian PIN code.");
      return;
    }
    setPinLoading(true);
    setPinError(null);
    try {
      const estimate = await getShippingEstimate(clean, lineTotalPaise);
      setPinResult(estimate);
    } catch (err) {
      setPinResult(null);
      setPinError(
        err instanceof ApiError
          ? err.message
          : "Could not check delivery right now. Please try again.",
      );
    } finally {
      setPinLoading(false);
    }
  }

  async function handleCopyCoupon(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(code);
    } catch {
      setCopiedCode(code);
    }
    window.setTimeout(() => {
      setCopiedCode((prev) => (prev === code ? null : prev));
    }, 2600);
  }

  async function addSelectedToBag(): Promise<boolean> {
    if (!selectedVariant) return false;
    setFeedback(null);
    try {
      const cart = await addCartItem(selectedVariant.id, qty);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: cart.item_count } }),
      );
      void trackMarketingEvent("add_to_cart", {
        item_id: selectedVariant.sku,
        item_name: product.name,
        item_variant: selectedVariant.size_label,
        currency: "INR",
        value: (selectedVariant.price_paise * qty) / 100,
        quantity: qty,
      });
      setFeedback({
        kind: "ok",
        text: `Added ${qty} x ${product.name} (${selectedVariant.size_label}) to your bag.`,
      });
      return true;
    } catch (err) {
      setFeedback({
        kind: "error",
        text:
          err instanceof ApiError
            ? err.message
            : "Could not add item to bag. Please try again.",
      });
      return false;
    }
  }

  async function handleAddToBag() {
    if (!selectedVariant || adding || buyingNow) return;
    setAdding(true);
    await addSelectedToBag();
    setAdding(false);
  }

  async function handleBuyNow() {
    if (!selectedVariant || adding || buyingNow) return;
    setBuyingNow(true);
    const ok = await addSelectedToBag();
    if (ok) {
      router.push(ROUTES.checkout);
    } else {
      setBuyingNow(false);
    }
  }

  const stockQty = selectedVariant?.stock_qty ?? null;
  const maxStock = stockQty !== null && stockQty > 0 ? stockQty : 20;

  return (
    <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12">
      {/* Left: Gallery */}
      <div className="lg:col-span-7">
        <div className="relative aspect-[4/3] w-full overflow-hidden rounded-[2px] border border-rule bg-placeholder lg:aspect-[4/5]">
          {activeMedia ? (
            <MediaImage
              objectKey={activeMedia.main_storage_key ?? activeMedia.object_key}
              variant="main"
              alt={activeMedia.alt_text}
              fill
              priority
              blurDataURL={activeMedia.blur_data_url ?? undefined}
              sizes="(max-width: 640px) calc(100vw - 40px), (max-width: 1024px) 92vw, 58vw"
              className="object-cover"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center p-6 text-center">
              <span className="font-body text-[13px] uppercase tracking-[1.4px] text-[#3D4841]">
                Product photo loads from media service
              </span>
            </div>
          )}

          {product.badge ? (
            <div className="absolute left-3 top-3">
              <Badge variant="ivory">{product.badge}</Badge>
            </div>
          ) : null}
        </div>

        {safeMedia.length > 1 ? (
          <div className="mt-4 grid grid-cols-4 gap-3">
            {safeMedia.slice(0, 4).map((media, idx) => (
              <button
                key={media.id}
                type="button"
                onClick={() => setActiveMediaIndex(idx)}
                aria-label={`View photo ${idx + 1} of ${product.name}`}
                aria-pressed={idx === activeMediaIndex}
                className={cn(
                  "relative aspect-square overflow-hidden rounded-[2px] border bg-placeholder focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                  idx === activeMediaIndex ? "border-ink ring-1 ring-ink" : "border-rule",
                )}
              >
                <MediaImage
                  objectKey={media.thumb_storage_key ?? media.object_key}
                  variant="thumb"
                  alt={media.alt_text}
                  fill
                  className="object-cover"
                />
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {/* Right: Details & Purchase */}
      <div className="lg:col-span-5">
        <div className="flex flex-wrap items-center gap-2">
          <Eyebrow>
            {product.occasion}
            {product.style ? ` \u00B7 ${product.style}` : ""}
          </Eyebrow>
        </div>

        <h1 className="mt-3 font-display text-[40px] font-medium leading-[1.02] tracking-[-0.025em] text-ink sm:text-[52px]">
          {product.name}
        </h1>

        {/* Real verified reviews indicator only */}
        <div className="mt-3 flex flex-wrap items-center gap-2 font-body text-[13.5px] text-muted">
          {(product.review_summary.review_count ?? 0) > 0 &&
          typeof product.review_summary.average_rating === "number" ? (
            <>
              <span className="inline-flex items-center gap-0.5 text-gold-text" aria-hidden="true">
                {Array.from({ length: 5 }).map((_, idx) => (
                  <Star
                    key={idx}
                    className="h-3.5 w-3.5"
                    fill={
                      idx < Math.round(product.review_summary.average_rating ?? 0)
                        ? "currentColor"
                        : "none"
                    }
                    strokeWidth={1.6}
                  />
                ))}
              </span>
              <a href="#verified-reviews" className="underline underline-offset-4 hover:text-ink">
                {product.review_summary.average_rating.toFixed(1)} (
                {product.review_summary.review_count} verified reviews)
              </a>
            </>
          ) : (
            <span>Printed to order in Surat</span>
          )}
        </div>

        <p className="mt-4 font-body text-[15.5px] leading-[1.6] text-muted">
          {product.short_description}
        </p>

        {/* Live price + real low-stock note only when tracked and <= 5 */}
        <div className="mt-6 flex flex-wrap items-baseline gap-3">
          <p className="font-display text-[40px] font-medium leading-none text-ink">
            {formatInrFromPaise(lineTotalPaise)}
          </p>
          {qty > 1 && selectedVariant ? (
            <span className="font-body text-[13px] text-muted">
              ({formatInrFromPaise(selectedVariant.price_paise)} each)
            </span>
          ) : null}
          {selectedVariant?.compare_at_paise &&
          selectedVariant.compare_at_paise > selectedVariant.price_paise ? (
            <span className="font-body text-[14px] text-muted line-through">
              {formatInrFromPaise(selectedVariant.compare_at_paise * qty)}
            </span>
          ) : null}
        </div>
        <p className="mt-1.5 font-body text-[13px] text-muted">
          {cleanPublicValue(siteConfig.business.taxTerms)
            ? `${cleanPublicValue(siteConfig.business.taxTerms)}`
            : "GST invoice included. Final shipping calculated by PIN code."}
        </p>
        {stockQty !== null && stockQty > 0 && stockQty <= 5 ? (
          <p className="mt-2 font-body text-[13px] font-medium text-gold-text">
            Only {stockQty} ready-to-ship unit
            {stockQty === 1 ? "" : "s"} left in this size.
          </p>
        ) : null}

        {/* Size selector */}
        <fieldset className="mt-6">
          <legend className="font-body text-[13px] font-semibold text-ink">Size</legend>
          {safeVariants.length > 0 ? (
            <div className="mt-2.5 flex flex-wrap gap-2">
              {safeVariants.map((variant) => {
                const active = variant.id === selectedVariant?.id;
                return (
                  <button
                    key={variant.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => {
                      setSelectedVariantId(variant.id);
                      setQty(1);
                      setFeedback(null);
                    }}
                    className={cn(
                      "min-h-[46px] min-w-[86px] rounded-[2px] border px-4 font-body text-[14px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                      active
                        ? "border-ink bg-ink font-medium text-ivory"
                        : "border-rule bg-ivory text-ink hover:border-ink hover:bg-linen",
                    )}
                  >
                    {variant.size_label}
                  </button>
                );
              })}
            </div>
          ) : (
            <p className="mt-2.5 font-body text-[14px] text-muted">
              Standard size pricing available on WhatsApp enquiry.
            </p>
          )}
        </fieldset>

        <div className="mt-3 flex flex-wrap items-center gap-5">
          <Link
            href="/custom"
            className="inline-flex min-h-[44px] items-center font-body text-[13.5px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
          >
            Need a custom wall size?
          </Link>
          <button
            type="button"
            onClick={() => setSizeGuideOpen((prev) => !prev)}
            className="inline-flex min-h-[44px] items-center font-body text-[13.5px] text-muted underline underline-offset-4 hover:text-ink"
          >
            {sizeGuideOpen ? "Hide size guide" : "Size guide"}
          </button>
        </div>

        {sizeGuideOpen ? (
          <div className="mt-2 rounded-[2px] border border-rule bg-linen p-4 font-body text-[13px] text-ink">
            <p className="font-semibold">Quick backdrop size guide</p>
            <ul className="mt-2 space-y-1 text-muted">
              <li>
                <strong className="text-ink">5 x 7 ft</strong>: Newborn, cake smash, tight headshots
              </li>
              <li>
                <strong className="text-ink">6 x 8 ft</strong>: Kids milestones, half-body portraits
              </li>
              <li>
                <strong className="text-ink">8 x 8 ft</strong>: Family portraits, standing maternity
              </li>
              <li>
                <strong className="text-ink">8 x 10 ft</strong>: Full wall + floor sweep for studios
              </li>
            </ul>
          </div>
        ) : null}

        {/* Quantity stepper + Add to bag + Buy now */}
        <div className="mt-6 space-y-3">
          {selectedVariant && selectedVariant.stock_qty === 0 ? (
            <BackInStockForm
              productId={product.id}
              variantId={selectedVariant.id}
              sizeLabel={selectedVariant.size_label}
            />
          ) : (
            <>
              <div className="flex items-stretch gap-3">
                <div
                  className="inline-flex shrink-0 items-center rounded-[2px] border border-rule bg-ivory"
                  role="group"
                  aria-label="Quantity"
                >
                  <button
                    type="button"
                    aria-label="Decrease quantity"
                    disabled={qty <= 1 || adding || buyingNow}
                    onClick={() => setQty((q) => Math.max(1, q - 1))}
                    className="flex h-[54px] w-11 items-center justify-center text-ink hover:bg-linen disabled:opacity-40"
                  >
                    <Minus className="h-4 w-4" aria-hidden="true" />
                  </button>
                  <span className="min-w-[2.25rem] text-center font-body text-[15px] font-medium text-ink">
                    {qty}
                  </span>
                  <button
                    type="button"
                    aria-label="Increase quantity"
                    disabled={qty >= maxStock || adding || buyingNow}
                    onClick={() => setQty((q) => Math.min(maxStock, q + 1))}
                    className="flex h-[54px] w-11 items-center justify-center text-ink hover:bg-linen disabled:opacity-40"
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>

                <button
                  type="button"
                  disabled={adding || buyingNow || !selectedVariant}
                  onClick={() => void handleAddToBag()}
                  className={buttonClasses({
                    variant: "primary",
                    size: "md",
                    className: "min-h-[54px] flex-1",
                  })}
                >
                  <ShoppingBag className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>
                    {adding
                      ? "Adding..."
                      : selectedVariant
                        ? "Add to bag"
                        : "Currently unavailable"}
                  </span>
                </button>
              </div>

              <button
                type="button"
                disabled={adding || buyingNow || !selectedVariant}
                onClick={() => void handleBuyNow()}
                className={buttonClasses({
                  variant: "gold",
                  size: "md",
                  fullWidth: true,
                  className: "min-h-[52px]",
                })}
              >
                <Zap className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  {buyingNow
                    ? "Going to checkout..."
                    : `Buy now (${formatInrFromPaise(lineTotalPaise)})`}
                </span>
              </button>
            </>
          )}

          <div className="flex items-stretch gap-2.5">
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => {
                void trackMarketingEvent("whatsapp_click", {
                  source: "product_page",
                  item_id: product.slug,
                  item_variant: selectedVariant?.size_label ?? "standard",
                });
              }}
              className={buttonClasses({
                variant: "outline",
                size: "md",
                className: "min-h-[48px] flex-1",
              })}
            >
              Ask a question on WhatsApp
            </a>
            <button
              type="button"
              aria-pressed={isFav}
              aria-label={
                isFav
                  ? `Remove ${product.name} from favourites`
                  : `Save ${product.name} to favourites`
              }
              title={isFav ? "Saved in favourites" : "Save to favourites"}
              onClick={() => {
                const res = toggleFavourite({
                  productId: product.id,
                  slug: product.slug,
                  name: product.name,
                  startingPricePaise: product.starting_price_paise,
                  thumbKey:
                    safeMedia[0]?.thumb_storage_key ??
                    safeMedia[0]?.object_key ??
                    null,
                });
                setIsFav(res.saved);
                setFeedback({
                  kind: "ok",
                  text: res.saved
                    ? `Saved ${product.name} to your favourites.`
                    : `Removed ${product.name} from your favourites.`,
                });
              }}
              className={cn(
                "inline-flex min-h-[48px] w-[52px] shrink-0 items-center justify-center rounded-[2px] border transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                isFav
                  ? "border-ink bg-ink text-ivory hover:bg-ink-hover"
                  : "border-ink bg-ivory text-ink hover:bg-linen",
              )}
            >
              <Heart
                className="h-5 w-5"
                fill={isFav ? "currentColor" : "none"}
                strokeWidth={1.7}
                aria-hidden="true"
              />
            </button>
          </div>
        </div>

        {feedback ? (
          <div
            role={feedback.kind === "error" ? "alert" : "status"}
            className={cn(
              "mt-4 rounded-[2px] border px-4 py-3 font-body text-[14px]",
              feedback.kind === "ok"
                ? "border-ink/30 bg-linen text-ink"
                : "border-error/40 bg-ivory text-error",
            )}
          >
            <p>{feedback.text}</p>
            {feedback.kind === "ok" ? (
              <Link
                href="/cart"
                className="mt-1 inline-flex font-medium text-ink underline underline-offset-4 hover:text-gold-text"
              >
                View your bag
              </Link>
            ) : null}
          </div>
        ) : null}

        {/* Real active coupons from MySQL (auto-hidden when 0 exist; real ends_at countdown only) */}
        {activeCoupons.length > 0 ? (
          <div className="mt-6 space-y-2.5" aria-label="Available offers">
            <p className="inline-flex items-center gap-1.5 font-body text-[12px] font-semibold uppercase tracking-[0.08em] text-ink">
              <Tag className="h-3.5 w-3.5 text-gold-text" aria-hidden="true" />
              <span>Available offers</span>
            </p>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {activeCoupons.slice(0, 4).map((coupon) => {
                const isCopied = copiedCode === coupon.code;
                const countdown = coupon.ends_at
                  ? formatCountdown(coupon.ends_at, nowMs)
                  : null;
                return (
                  <div
                    key={coupon.code}
                    className="flex flex-col justify-between gap-2 rounded-[2px] border border-rule bg-linen/60 p-3"
                  >
                    <div>
                      <p className="font-body text-[13.5px] font-semibold text-ink">
                        {couponLabel(coupon)}
                      </p>
                      <p className="mt-0.5 font-body text-[12px] text-muted">
                        {coupon.min_order_paise > 0
                          ? `Min. order ${formatInrFromPaise(coupon.min_order_paise)}`
                          : "Applies at checkout"}
                        {coupon.first_order_only ? " (first order)" : ""}
                      </p>
                      {countdown ? (
                        <p className="mt-1 font-body text-[11.5px] font-medium text-gold-text">
                          Ends in {countdown}
                        </p>
                      ) : null}
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleCopyCoupon(coupon.code)}
                      className="inline-flex min-h-[38px] items-center justify-between gap-2 rounded-[2px] border border-dashed border-ink/50 bg-ivory px-2.5 font-body text-[12px] font-semibold text-ink hover:bg-white"
                    >
                      <span>{coupon.code}</span>
                      {isCopied ? (
                        <span className="inline-flex items-center gap-1 text-gold-text">
                          <Check className="h-3.5 w-3.5" aria-hidden="true" />
                          Copied
                        </span>
                      ) : (
                        <Copy className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        ) : null}

        {/* Dynamic PIN delivery check (live API date calculation + real shipping settings) */}
        <div className="mt-6 rounded-[2px] border border-rule bg-ivory p-4">
          <label
            htmlFor="pin-estimate-input"
            className="inline-flex items-center gap-2 font-body text-[13px] font-semibold text-ink"
          >
            <Truck className="h-4 w-4 text-gold-text" aria-hidden="true" />
            <span>Check estimated delivery date</span>
          </label>
          <div className="mt-2 flex flex-wrap gap-2 sm:flex-nowrap">
            <input
              id="pin-estimate-input"
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={pinCode}
              onChange={(e) => setPinCode(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void checkPinEstimate();
                }
              }}
              placeholder="Enter 6-digit PIN (e.g. 395007)"
              className="min-h-[44px] min-w-0 flex-1 rounded-[2px] border border-rule bg-white px-3 font-body text-[16px] text-ink"
            />
            <button
              type="button"
              disabled={pinLoading}
              onClick={() => void checkPinEstimate()}
              className={buttonClasses({
                variant: "outline",
                size: "compact",
                className: "shrink-0",
              })}
            >
              {pinLoading ? "Checking..." : "Check"}
            </button>
          </div>
          {pinError ? (
            <p role="alert" className="mt-2 font-body text-[13px] text-error">
              {pinError}
            </p>
          ) : null}
          {pinResult ? (
            <div className="mt-2.5 rounded-[2px] border border-rule/80 bg-linen/60 p-3 font-body text-[13px] text-ink">
              <p className="font-medium">{pinResult.note}</p>
              <p className="mt-1 text-muted">
                Shipping for this order:{" "}
                <strong className="text-ink">
                  {pinResult.is_free || pinResult.shipping_paise === 0
                    ? "Free"
                    : formatInrFromPaise(pinResult.shipping_paise)}
                </strong>
                {!pinResult.is_free && pinResult.free_shipping_threshold_paise > 0
                  ? ` (free over ${formatInrFromPaise(pinResult.free_shipping_threshold_paise)})`
                  : ""}
              </p>
            </div>
          ) : null}
        </div>

        {/* 2x2 Crafted Duotone Trust Grid (honest promises only) */}
        <div className="mt-6 grid grid-cols-2 gap-3">
          <div className="flex items-start gap-2.5 rounded-[2px] border border-rule bg-ivory p-3">
            <Icon name="washable-fabric" size={24} className="mt-0.5 shrink-0 text-ink" />
            <div>
              <p className="font-body text-[13px] font-semibold leading-tight text-ink">
                Washable matte
              </p>
              <p className="mt-0.5 font-body text-[11.5px] text-muted">
                No studio glare
              </p>
            </div>
          </div>
          <div className="flex items-start gap-2.5 rounded-[2px] border border-rule bg-ivory p-3">
            <Icon name="fifteen-years" size={24} className="mt-0.5 shrink-0 text-ink" />
            <div>
              <p className="font-body text-[13px] font-semibold leading-tight text-ink">
                {siteConfig.brand.yearsInBusiness} years printing
              </p>
              <p className="mt-0.5 font-body text-[11.5px] text-muted">
                Made in Surat
              </p>
            </div>
          </div>
          <div className="flex items-start gap-2.5 rounded-[2px] border border-rule bg-ivory p-3">
            <Icon name="delivery" size={24} className="mt-0.5 shrink-0 text-ink" />
            <div>
              <p className="font-body text-[13px] font-semibold leading-tight text-ink">
                Pan-India courier
              </p>
              <p className="mt-0.5 font-body text-[11.5px] text-muted">
                Packed safely flat
              </p>
            </div>
          </div>
          <div className="flex items-start gap-2.5 rounded-[2px] border border-rule bg-ivory p-3">
            <Icon name="secure-payment" size={24} className="mt-0.5 shrink-0 text-ink" />
            <div>
              <p className="font-body text-[13px] font-semibold leading-tight text-ink">
                Secure checkout
              </p>
              <p className="mt-0.5 font-body text-[11.5px] text-muted">
                UPI, cards, netbanking
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Sticky mobile Add to bag bar */}
      <div className="safe-pb fixed inset-x-0 bottom-0 z-30 border-t border-rule bg-ivory/95 px-4 pt-3 backdrop-blur lg:hidden">
        <div className="flex items-center gap-3">
          <div className="min-w-0">
            <p className="truncate font-body text-[12px] text-muted">
              {selectedVariant?.size_label ?? "Standard"}
              {qty > 1 ? ` x ${qty}` : ""}
            </p>
            <p className="font-display text-[22px] font-medium leading-none text-ink">
              {formatInrFromPaise(lineTotalPaise)}
            </p>
          </div>
          <button
            type="button"
            disabled={adding || buyingNow || !selectedVariant}
            onClick={() => void handleAddToBag()}
            className={buttonClasses({
              variant: "primary",
              size: "compact",
              className: "ml-auto min-h-[44px] flex-1 max-w-[200px]",
            })}
          >
            {adding ? "Adding..." : "Add to bag"}
          </button>
        </div>
      </div>
    </div>
  );
}
