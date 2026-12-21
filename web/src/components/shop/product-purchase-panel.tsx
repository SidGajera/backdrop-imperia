"use client";

import Link from "next/link";
import { Star } from "lucide-react";
import { useEffect, useState } from "react";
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
  type ProductDetail,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { buildWhatsAppUrl, cleanPublicValue, siteConfig } from "@/lib/site-config";

type ProductPurchasePanelProps = {
  product: ProductDetail;
};

export function ProductPurchasePanel({ product }: ProductPurchasePanelProps) {
  const safeVariants = product.variants ?? [];
  const safeMedia = product.media ?? [];
  const [selectedVariantId, setSelectedVariantId] = useState<number>(
    safeVariants[0]?.id ?? 0,
  );
  const [activeMediaIndex, setActiveMediaIndex] = useState(0);
  const [adding, setAdding] = useState(false);
  const [sizeGuideOpen, setSizeGuideOpen] = useState(false);
  const [pinCode, setPinCode] = useState("");
  const [pinEstimate, setPinEstimate] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  function checkPinEstimate() {
    const clean = pinCode.replace(/\D/g, "");
    if (clean.length !== 6) {
      setPinEstimate("Enter a valid 6-digit Indian PIN code.");
      return;
    }
    if (clean.startsWith("395") || clean.startsWith("394")) {
      setPinEstimate("Surat local area: printed to order, fastest dispatch via local courier or pickup.");
    } else if (clean.startsWith("38") || clean.startsWith("39") || clean.startsWith("40")) {
      setPinEstimate("Gujarat & West India: typical dispatch from Surat in 2 to 4 days after print.");
    } else {
      const days = cleanPublicValue(siteConfig.business.deliveryDaysByCity);
      setPinEstimate(
        days
          ? `Pan-India courier from Surat. ${days}`
          : "Pan-India courier from Surat. Exact delivery date confirmed on WhatsApp.",
      );
    }
  }

  const selectedVariant =
    safeVariants.find((v) => v.id === selectedVariantId) ?? safeVariants[0];
  const activeMedia = safeMedia[activeMediaIndex] ?? null;

  const productUrl = `${siteConfig.brand.url.replace(/\/+$/, "")}/product/${product.slug}`;
  const whatsappUrl = buildWhatsAppUrl(
    `Hello Backdrop Imperia, I have a question about ${product.name} (${selectedVariant?.size_label ?? "standard size"}). ${productUrl}`,
  );

  useEffect(() => {
    void trackMarketingEvent("view_item", {
      item_id: product.slug,
      item_name: product.name,
      currency: "INR",
      value: (product.starting_price_paise ?? 0) / 100,
    });
  }, [product.slug, product.name, product.starting_price_paise]);

  async function handleAddToBag() {
    if (!selectedVariant || adding) return;
    setAdding(true);
    setFeedback(null);
    try {
      const cart = await addCartItem(selectedVariant.id, 1);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: cart.item_count } }),
      );
      void trackMarketingEvent("add_to_cart", {
        item_id: selectedVariant.sku,
        item_name: product.name,
        item_variant: selectedVariant.size_label,
        currency: "INR",
        value: selectedVariant.price_paise / 100,
        quantity: 1,
      });
      setFeedback({
        kind: "ok",
        text: `Added ${product.name} (${selectedVariant.size_label}) to your bag.`,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text:
          err instanceof ApiError
            ? err.message
            : "Could not add item to bag. Please try again.",
      });
    } finally {
      setAdding(false);
    }
  }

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
            {product.badge ? ` \u00B7 ${product.badge}` : ""}
          </Eyebrow>
          {product.badge ? <Badge variant="gold" className="hidden">{product.badge}</Badge> : null}
        </div>

        <h1 className="mt-3 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[58px]">
          {product.name}
        </h1>

        <div className="mt-3 flex items-center gap-2 font-body text-[13.5px] text-muted">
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
              <span>
                {product.review_summary.average_rating.toFixed(1)} (
                {product.review_summary.review_count} verified reviews)
              </span>
            </>
          ) : (
            <span>No verified reviews yet</span>
          )}
        </div>

        <p className="mt-5 font-body text-[16px] leading-[1.65] text-muted">
          {product.short_description}
        </p>

        <div className="mt-7">
          <p className="font-display text-[42px] font-medium leading-none text-ink">
            {formatInrFromPaise(
              selectedVariant?.price_paise ?? product.starting_price_paise,
            )}
          </p>
          <p className="mt-1.5 font-body text-[13px] text-muted">
            For the selected size.
            {cleanPublicValue(siteConfig.business.taxTerms)
              ? ` Taxes and delivery: ${cleanPublicValue(siteConfig.business.taxTerms)}`
              : " GST invoice included."}
          </p>
        </div>

        <fieldset className="mt-7">
          <legend className="font-body text-[13px] font-semibold text-ink">Size</legend>
          {safeVariants.length > 0 ? (
            <div className="mt-2.5 flex flex-wrap gap-2.5">
              {safeVariants.map((variant) => {
              const active = variant.id === selectedVariant?.id;
              return (
                <button
                  key={variant.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setSelectedVariantId(variant.id);
                    setFeedback(null);
                  }}
                  className={cn(
                    "min-h-[46px] min-w-[88px] rounded-[2px] border px-4 font-body text-[14px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                    active
                      ? "border-ink bg-ink font-medium text-ivory"
                      : "border-ink bg-ivory text-ink hover:bg-linen",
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

        <div className="mt-4 flex flex-wrap items-center gap-5">
          <Link
            href="/custom"
            className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
          >
            Need another size? Send us the wall
          </Link>
          <button
            type="button"
            onClick={() => setSizeGuideOpen((prev) => !prev)}
            className="inline-flex min-h-[44px] items-center font-body text-[14px] text-muted underline underline-offset-4 hover:text-ink"
          >
            {sizeGuideOpen ? "Hide size guide" : "Size guide"}
          </button>
        </div>

        {sizeGuideOpen ? (
          <div className="mt-3 rounded-[2px] border border-rule bg-linen p-4 font-body text-[13px] text-ink">
            <p className="font-semibold">Quick backdrop size guide</p>
            <ul className="mt-2 space-y-1 text-muted">
              <li><strong className="text-ink">5 x 7 ft</strong>: Newborn, cake smash, tight headshots</li>
              <li><strong className="text-ink">6 x 8 ft</strong>: Kids milestones, half-body portraits</li>
              <li><strong className="text-ink">8 x 8 ft</strong>: Family portraits, standing maternity</li>
              <li><strong className="text-ink">8 x 10 ft</strong>: Full wall + floor sweep for studios</li>
            </ul>
          </div>
        ) : null}

        <div className="mt-5 rounded-[2px] border border-rule bg-ivory p-4">
          <label htmlFor="pin-estimate-input" className="font-body text-[13px] font-semibold text-ink">
            Check delivery by PIN code
          </label>
          <div className="mt-2 flex flex-wrap gap-2 sm:flex-nowrap">
            <input
              id="pin-estimate-input"
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={pinCode}
              onChange={(e) => setPinCode(e.target.value)}
              placeholder="e.g. 395007"
              className="min-h-[44px] min-w-0 flex-1 rounded-[2px] border border-rule bg-white px-3 font-body text-[16px] text-ink"
            />
            <button
              type="button"
              onClick={checkPinEstimate}
              className={buttonClasses({ variant: "outline", size: "compact", className: "shrink-0" })}
            >
              Check
            </button>
          </div>
          {pinEstimate ? (
            <p className="mt-2 font-body text-[13px] text-muted">{pinEstimate}</p>
          ) : null}
        </div>

        <div className="mt-6 flex flex-col gap-3">
          {selectedVariant && selectedVariant.stock_qty === 0 ? (
            <BackInStockForm
              productId={product.id}
              variantId={selectedVariant.id}
              sizeLabel={selectedVariant.size_label}
            />
          ) : (
            <button
              type="button"
              disabled={adding || !selectedVariant}
              onClick={handleAddToBag}
              className={buttonClasses({
                variant: "primary",
                size: "lg",
                fullWidth: true,
                className: "min-h-[56px]",
              })}
            >
              {adding ? "Adding..." : selectedVariant ? "Add to bag" : "Currently unavailable"}
            </button>
          )}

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
              size: "lg",
              fullWidth: true,
              className: "min-h-[56px]",
            })}
          >
            Ask a question on WhatsApp
          </a>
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

        <dl className="mt-8 divide-y divide-rule border-y border-rule font-body text-[14px]">
          {cleanPublicValue(siteConfig.business.deliveryDaysByCity) ? (
            <div className="flex items-start justify-between gap-4 py-4">
              <dt className="inline-flex shrink-0 items-center gap-2 font-semibold text-ink">
                <Icon name="delivery" size={20} className="text-ink" />
                <span>Delivery</span>
              </dt>
              <dd className="text-right text-muted">
                {cleanPublicValue(siteConfig.business.deliveryDaysByCity)}
              </dd>
            </div>
          ) : null}
          {cleanPublicValue(siteConfig.policies.productReturnSummary) ? (
            <div className="flex items-start justify-between gap-4 py-4">
              <dt className="inline-flex shrink-0 items-center gap-2 font-semibold text-ink">
                <Icon name="easy-returns" size={20} className="text-ink" />
                <span>If it is not right</span>
              </dt>
              <dd className="text-right text-muted">
                {cleanPublicValue(siteConfig.policies.productReturnSummary)}
              </dd>
            </div>
          ) : null}
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="inline-flex shrink-0 items-center gap-2 font-semibold text-ink">
              <Icon name="washable-fabric" size={20} className="text-ink" />
              <span>Care</span>
            </dt>
            <dd className="text-right text-muted">
              Washable.{cleanPublicValue(siteConfig.business.washSteps) ? ` ${cleanPublicValue(siteConfig.business.washSteps)}` : ""}
            </dd>
          </div>
          {cleanPublicValue(siteConfig.business.gsmAndPrintType) ? (
            <div className="flex items-start justify-between gap-4 py-4">
              <dt className="inline-flex shrink-0 items-center gap-2 font-semibold text-ink">
                <Icon name="quality-check" size={20} className="text-ink" />
                <span>Fabric and print</span>
              </dt>
              <dd className="text-right text-muted">
                {cleanPublicValue(siteConfig.business.gsmAndPrintType)}
              </dd>
            </div>
          ) : null}
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="inline-flex shrink-0 items-center gap-2 font-semibold text-ink">
              <Icon name="secure-payment" size={20} className="text-ink" />
              <span>Payments</span>
            </dt>
            <dd className="text-right text-muted">UPI, Cards, NetBanking via Razorpay</dd>
          </div>
        </dl>
      </div>

      {/* Sticky mobile Add to bag bar */}
      <div className="safe-pb fixed inset-x-0 bottom-0 z-30 border-t border-rule bg-ivory/95 px-4 pt-3 backdrop-blur lg:hidden">
        <div className="flex items-center gap-3">
          <div className="min-w-0">
            <p className="truncate font-body text-[12px] text-muted">
              {selectedVariant?.size_label ?? "Standard"}
            </p>
            <p className="font-display text-[22px] font-medium leading-none text-ink">
              {formatInrFromPaise(selectedVariant?.price_paise ?? product.starting_price_paise)}
            </p>
          </div>
          <button
            type="button"
            disabled={adding || !selectedVariant}
            onClick={handleAddToBag}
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
