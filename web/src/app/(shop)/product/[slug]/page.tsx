import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ChevronDown, Star } from "lucide-react";
import { JsonLd } from "@/components/seo/json-ld";
import { ProductCard } from "@/components/shop/product-card";
import { ProductPurchasePanel } from "@/components/shop/product-purchase-panel";
import { RecentlyViewedStrip, RecordRecentlyViewed } from "@/components/shop/recently-viewed";
import { Container } from "@/components/ui/container";
import {
  ApiError,
  getActiveCoupons,
  getProduct,
  getProductReviews,
  logServerFetchError,
} from "@/lib/api-client";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";
import {
  buildBreadcrumbJsonLd,
  buildMetadata,
  productPreviewKeyFromPrimary,
  SCHEMA_IN_STOCK,
  SCHEMA_NEW_CONDITION,
  SCHEMA_ORG_CONTEXT,
} from "@/lib/seo";
import { ShareButtons } from "@/components/ui/share-buttons";
import { siteUrl } from "@/lib/urls";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  try {
    const product = await getProduct(slug, { cache: "no-store" });
    const fullTitle =
      product.seo_title ??
      `${product.name} Photography Backdrop for ${product.occasion}, Washable Fabric | ${siteConfig.brand.name}`;
    const previewKey = productPreviewKeyFromPrimary(
      product.media[0]?.object_key,
      product.slug,
    );
    return buildMetadata({
      title: fullTitle,
      description: product.seo_description ?? product.short_description,
      path: `/product/${product.slug}`,
      imageKey: previewKey,
      imageAlt: `${product.name} photography backdrop preview`,
      absoluteTitle: true,
    });
  } catch (err) {
    if (!(err instanceof ApiError && err.isNotFound)) {
      logServerFetchError(`/product/${slug}`, `/api/v1/products/${slug}`, err);
    }
    return { title: "Backdrop unavailable" };
  }
}

export default async function ProductPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug: rawSlug } = await params;
  const slug = (() => {
    try {
      return decodeURIComponent(rawSlug).trim();
    } catch {
      return rawSlug.trim();
    }
  })();
  let product;
  try {
    product = await getProduct(slug, { cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError && err.isNotFound) {
      notFound();
    }
    throw err;
  }

  const [activeCoupons, reviewsData] = await Promise.all([
    getActiveCoupons({ next: { revalidate: 30 } }),
    getProductReviews(product.slug, { next: { revalidate: 30 } }),
  ]);

  const videoItems = (product.media ?? []).filter((m) => m.asset_type === "video");
  const productUrl = siteUrl(`/product/${product.slug}`);
  const lowPrice = (product.starting_price_paise / 100).toFixed(2);
  const firstVariant = product.variants[0];

  const productJsonLd: Record<string, unknown> = {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "Product",
    name: product.name,
    description: product.short_description,
    sku: firstVariant?.sku ?? product.slug,
    brand: {
      "@type": "Brand",
      name: siteConfig.brand.name,
    },
    image:
      product.media.length > 0
        ? product.media.map((m) => m.public_url)
        : [siteUrl("/brand/og-default.png")],
    offers: {
      "@type": "Offer",
      url: productUrl,
      priceCurrency: "INR",
      price: lowPrice,
      availability: SCHEMA_IN_STOCK,
      itemCondition: SCHEMA_NEW_CONDITION,
      seller: {
        "@type": "Organization",
        name: siteConfig.brand.name,
      },
    },
  };

  // Only emit AggregateRating when real verified reviews exist in MySQL.
  const reviewCount = product.review_summary.review_count ?? 0;
  const avgRating = product.review_summary.average_rating;
  if (reviewCount > 0 && typeof avgRating === "number") {
    productJsonLd.aggregateRating = {
      "@type": "AggregateRating",
      ratingValue: avgRating.toFixed(1),
      reviewCount,
    };
  }

  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Shop", path: "/shop" },
    { name: product.name, path: `/product/${product.slug}` },
  ]);

  return (
    <section className="py-8 lg:py-12">
      <JsonLd data={[breadcrumb, productJsonLd]} />
      <Container>
        <nav aria-label="Breadcrumb" className="mb-6 font-body text-[13px] text-muted">
          <ol className="flex items-center gap-2">
            <li>
              <Link href="/shop" className="transition-colors hover:text-ink">
                Shop
              </Link>
            </li>
            <li aria-hidden="true">/</li>
            <li className="text-ink" aria-current="page">
              {product.name}
            </li>
          </ol>
        </nav>

        <ProductPurchasePanel product={product} activeCoupons={activeCoupons} />

        {/* 2-column Description + Specifications table */}
        <div className="mt-14 grid grid-cols-1 gap-8 border-t border-rule pt-10 lg:mt-16 lg:grid-cols-12 lg:gap-12 lg:pt-12">
          <div className="lg:col-span-7">
            <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ink sm:text-[38px]">
              About this backdrop
            </h2>
            <p className="mt-4 whitespace-pre-line font-body text-[15.5px] leading-[1.7] text-muted">
              {product.description?.trim() || product.short_description}
            </p>
            <div className="mt-6 space-y-2.5">
              <details className="group rounded-[2px] border border-rule bg-ivory">
                <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between gap-4 px-4 font-body text-[14.5px] font-semibold text-ink">
                  <span>How to hang and light</span>
                  <ChevronDown className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
                </summary>
                <p className="border-t border-rule/70 px-4 py-3 font-body text-[14px] leading-[1.6] text-muted">
                  Clip to a standard backdrop stand or tape along a flat wall. The matte finish cuts specular glare from softboxes, umbrellas and window daylight.
                </p>
              </details>
              <details className="group rounded-[2px] border border-rule bg-ivory">
                <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between gap-4 px-4 font-body text-[14.5px] font-semibold text-ink">
                  <span>Wash and care instructions</span>
                  <ChevronDown className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
                </summary>
                <p className="border-t border-rule/70 px-4 py-3 font-body text-[14px] leading-[1.6] text-muted">
                  {product.care_instructions?.trim() ||
                    cleanPublicValue(siteConfig.business.washSteps) ||
                    "Gentle cold wash, hang flat to dry away from harsh direct heat. Low-heat steam from the reverse side removes fold creases."}
                </p>
              </details>
              <details className="group rounded-[2px] border border-rule bg-ivory">
                <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between gap-4 px-4 font-body text-[14.5px] font-semibold text-ink">
                  <span>Shipping, delivery and returns</span>
                  <ChevronDown className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
                </summary>
                <p className="border-t border-rule/70 px-4 py-3 font-body text-[14px] leading-[1.6] text-muted">
                  Printed to order in Surat and dispatched across India. Use the PIN code checker above for an estimated arrival window.{" "}
                  <Link href="/policies#shipping" className="text-ink underline underline-offset-4 hover:text-gold-text">
                    Read shipping and return terms
                  </Link>
                  .
                </p>
              </details>
              <details className="group rounded-[2px] border border-rule bg-ivory">
                <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between gap-4 px-4 font-body text-[14.5px] font-semibold text-ink">
                  <span>Need a custom wall or floor size?</span>
                  <ChevronDown className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
                </summary>
                <p className="border-t border-rule/70 px-4 py-3 font-body text-[14px] leading-[1.6] text-muted">
                  Share your exact width and height on the{" "}
                  <Link href="/custom" className="text-ink underline underline-offset-4 hover:text-gold-text">
                    custom size page
                  </Link>{" "}
                  or try the{" "}
                  <Link href="/planner" className="text-ink underline underline-offset-4 hover:text-gold-text">
                    Shoot Planner
                  </Link>{" "}
                  before printing.
                </p>
              </details>
            </div>
          </div>

          <div className="lg:col-span-5">
            <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ink sm:text-[38px]">
              Specifications
            </h2>
            <dl className="mt-4 divide-y divide-rule rounded-[2px] border border-rule bg-ivory font-body text-[14px]">
              <div className="flex justify-between gap-4 px-4 py-3.5">
                <dt className="font-medium text-muted">Occasion</dt>
                <dd className="text-right text-ink">{product.occasion}</dd>
              </div>
              {product.style ? (
                <div className="flex justify-between gap-4 px-4 py-3.5">
                  <dt className="font-medium text-muted">Style</dt>
                  <dd className="text-right text-ink">{product.style}</dd>
                </div>
              ) : null}
              <div className="flex justify-between gap-4 px-4 py-3.5">
                <dt className="font-medium text-muted">Sizes</dt>
                <dd className="text-right text-ink">
                  {product.variants.length > 0
                    ? product.variants.map((v) => v.size_label).join(", ")
                    : "Custom on request"}
                </dd>
              </div>
              {firstVariant?.sku ? (
                <div className="flex justify-between gap-4 px-4 py-3.5">
                  <dt className="font-medium text-muted">Starting SKU</dt>
                  <dd className="text-right font-mono text-[13px] text-ink">{firstVariant.sku}</dd>
                </div>
              ) : null}
              {cleanPublicValue(siteConfig.business.gsmAndPrintType) || product.fabric_details ? (
                <div className="flex justify-between gap-4 px-4 py-3.5">
                  <dt className="font-medium text-muted">Fabric & print</dt>
                  <dd className="text-right text-ink">
                    {product.fabric_details || cleanPublicValue(siteConfig.business.gsmAndPrintType)}
                  </dd>
                </div>
              ) : (
                <div className="flex justify-between gap-4 px-4 py-3.5">
                  <dt className="font-medium text-muted">Material</dt>
                  <dd className="text-right text-ink">Washable matte fabric</dd>
                </div>
              )}
              <div className="flex justify-between gap-4 px-4 py-3.5">
                <dt className="font-medium text-muted">HSN code</dt>
                <dd className="text-right text-ink">{product.hsn_code || "6307"}</dd>
              </div>
              <div className="flex justify-between gap-4 px-4 py-3.5">
                <dt className="font-medium text-muted">Printed in</dt>
                <dd className="text-right text-ink">Surat, Gujarat</dd>
              </div>
            </dl>
          </div>
        </div>

        {/* Watch & shop video strip (only renders when real video assets exist in MySQL) */}
        {videoItems.length > 0 ? (
          <div className="mt-14 border-t border-rule pt-10 lg:mt-16 lg:pt-12">
            <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ink sm:text-[38px]">
              See it in action
            </h2>
            <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {videoItems.map((vid) => (
                <div key={vid.id} className="overflow-hidden rounded-[2px] border border-rule bg-ink">
                  <video
                    src={vid.public_url}
                    controls
                    preload="metadata"
                    className="aspect-[9/16] w-full object-cover"
                    aria-label={vid.alt_text || product.name}
                  />
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {/* Verified customer reviews (real MySQL records only, never fabricated) */}
        <div id="verified-reviews" className="mt-14 border-t border-rule pt-10 lg:mt-16 lg:pt-12">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ink sm:text-[38px]">
                Customer reviews
              </h2>
              <p className="mt-1 font-body text-[14px] text-muted">
                {reviewsData.review_count > 0 && reviewsData.average_rating !== null
                  ? `${reviewsData.average_rating.toFixed(1)} out of 5 from ${reviewsData.review_count} verified buyers`
                  : "Verified buyer reviews appear here after delivery."}
              </p>
            </div>
            <Link
              href="/reviews"
              className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ink underline underline-offset-4 hover:text-gold-text"
            >
              See all store reviews
            </Link>
          </div>
          {reviewsData.items.length > 0 ? (
            <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {reviewsData.items.map((rev) => (
                <article
                  key={rev.id}
                  className="rounded-[2px] border border-rule bg-ivory p-5"
                >
                  <div className="flex items-center gap-1 text-gold-text" aria-label={`${rev.rating} out of 5 stars`}>
                    {Array.from({ length: 5 }).map((_, idx) => (
                      <Star
                        key={idx}
                        className="h-3.5 w-3.5"
                        fill={idx < rev.rating ? "currentColor" : "none"}
                        strokeWidth={1.6}
                      />
                    ))}
                  </div>
                  <p className="mt-3 font-body text-[14.5px] leading-[1.6] text-ink">
                    {rev.body}
                  </p>
                  <p className="mt-3 font-body text-[12.5px] text-muted">
                    {rev.reviewer_name}
                    {rev.reviewer_location ? ` (${rev.reviewer_location})` : ""}
                  </p>
                </article>
              ))}
            </div>
          ) : null}
        </div>

        <RecordRecentlyViewed
          item={{
            productId: product.id,
            slug: product.slug,
            name: product.name,
            startingPricePaise: product.starting_price_paise,
            thumbKey:
              product.media[0]?.thumb_storage_key ?? product.media[0]?.object_key ?? null,
          }}
        />

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-rule pt-5">
          <span className="font-body text-[13px] font-medium text-muted">
            Share this backdrop
          </span>
          <ShareButtons
            title={product.name}
            path={`/product/${product.slug}`}
            sizeLabel={firstVariant?.size_label}
          />
        </div>

        {product.related.length > 0 ? (
          <div className="mt-16 border-t border-rule pt-12 lg:mt-20 lg:pt-16">
            <div className="flex items-end justify-between gap-4">
              <h2 className="font-display text-[36px] font-medium leading-[1.05] text-ink sm:text-[46px]">
                Often shot with
              </h2>
              <Link
                href="/shop"
                className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
              >
                All backdrops
              </Link>
            </div>
            <div className="mt-8 grid grid-cols-2 gap-x-4 gap-y-8 lg:grid-cols-3 lg:gap-x-6">
              {product.related.map((item) => (
                <ProductCard key={item.id} product={item} />
              ))}
            </div>
          </div>
        ) : null}

        <RecentlyViewedStrip excludeSlug={product.slug} />
      </Container>
    </section>
  );
}
