import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { JsonLd } from "@/components/seo/json-ld";
import { ProductCard } from "@/components/shop/product-card";
import { ProductPurchasePanel } from "@/components/shop/product-purchase-panel";
import { RecentlyViewedStrip, RecordRecentlyViewed } from "@/components/shop/recently-viewed";
import { Container } from "@/components/ui/container";
import { ApiError, getProduct } from "@/lib/api-client";
import {
  buildBreadcrumbJsonLd,
  buildMetadata,
  productPreviewKeyFromPrimary,
  SCHEMA_IN_STOCK,
  SCHEMA_NEW_CONDITION,
  SCHEMA_ORG_CONTEXT,
} from "@/lib/seo";
import { ShareButtons } from "@/components/ui/share-buttons";
import { siteConfig } from "@/lib/site-config";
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
  } catch {
    return { title: "Backdrop not found" };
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

        <ProductPurchasePanel product={product} />

        <RecordRecentlyViewed
          item={{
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
                <ProductCard key={item.id} product={item} showMetaRow={false} />
              ))}
            </div>
          </div>
        ) : null}

        <RecentlyViewedStrip excludeSlug={product.slug} />
      </Container>
    </section>
  );
}
