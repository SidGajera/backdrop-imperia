"use client";

import Link from "next/link";
import { Star } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { MediaImage } from "@/components/ui/media-image";
import { trackMarketingEvent } from "@/lib/analytics";
import {
  formatInrFromPaise,
  getApiBaseUrl,
  type ProductDetail,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { buildWhatsAppUrl, siteConfig } from "@/lib/site-config";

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
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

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
    if (!selectedVariant) return;
    setAdding(true);
    setFeedback(null);
    try {
      const response = await fetch(`${getApiBaseUrl()}/api/v1/cart/items`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          variant_id: selectedVariant.id,
          quantity: 1,
        }),
      });
      if (!response.ok) {
        const text = await response.text().catch(() => "Could not add item to bag.");
        setFeedback({ kind: "error", text: text || "Could not add item to bag." });
        return;
      }
      const cart = (await response.json()) as { item_count: number };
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
    } catch {
      setFeedback({
        kind: "error",
        text: "Could not reach the store server. Please try again.",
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
              objectKey={activeMedia.object_key}
              alt={activeMedia.alt_text}
              fill
              priority
              blurDataURL={activeMedia.blur_data_url ?? undefined}
              sizes="(max-width: 1024px) 100vw, 58vw"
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

        <div className="mt-4 grid grid-cols-4 gap-3">
          {safeMedia.length > 0
            ? safeMedia.slice(0, 4).map((media, idx) => (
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
                    objectKey={media.object_key}
                    alt={media.alt_text}
                    fill
                    sizes="140px"
                    className="object-cover"
                  />
                </button>
              ))
            : [0, 1, 2, 3].map((slot) => (
                <div
                  key={slot}
                  aria-hidden="true"
                  className={cn(
                    "aspect-square rounded-[2px] border bg-placeholder",
                    slot === 0 ? "border-ink" : "border-rule",
                  )}
                />
              ))}
        </div>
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
            For the selected size. Taxes and delivery: {siteConfig.business.taxTerms}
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

        <Link
          href="/custom"
          className="mt-4 inline-flex min-h-[36px] items-center font-body text-[13.5px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
        >
          Need another size? Send us the wall
        </Link>

        <div className="mt-6 flex flex-col gap-3">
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
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="font-semibold text-ink">Delivery</dt>
            <dd className="text-right text-muted">{siteConfig.business.deliveryDaysByCity}</dd>
          </div>
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="font-semibold text-ink">If it is not right</dt>
            <dd className="text-right text-muted">{siteConfig.policies.productReturnSummary}</dd>
          </div>
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="font-semibold text-ink">Care</dt>
            <dd className="text-right text-muted">
              Washable. {siteConfig.business.washSteps}
            </dd>
          </div>
          <div className="flex items-start justify-between gap-4 py-4">
            <dt className="font-semibold text-ink">Fabric and print</dt>
            <dd className="text-right text-muted">{siteConfig.business.gsmAndPrintType}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
