import type { Metadata } from "next";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";
import { mediaUrl, siteUrl } from "@/lib/urls";

export const SCHEMA_ORG_CONTEXT = "https://schema.org";
export const SCHEMA_IN_STOCK = "https://schema.org/InStock";
export const SCHEMA_NEW_CONDITION = "https://schema.org/NewCondition";

const PREVIEW_DATE = "2026-12-20";
const PREVIEW_YM = "2026-12";

export function staticPreviewKey(pageSlug: string): string {
  return `site/${PREVIEW_YM}/og-${pageSlug}-01-1200w.jpg`;
}

export function collectionPreviewKey(slug: string): string {
  const clean = slug.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  return `collections/${clean}--${PREVIEW_DATE}/${clean}-og-1200w.jpg`;
}

export function guidePreviewKey(slug: string): string {
  const clean = slug.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  return `guides/${clean}--${PREVIEW_DATE}/${clean}-og-1200w.jpg`;
}

export function productPreviewKeyFromPrimary(
  primaryObjectKey: string | null | undefined,
  productSlug: string,
  kind: "og" | "feed" = "og",
): string {
  if (primaryObjectKey && primaryObjectKey.includes("/derived/")) {
    const prefix = primaryObjectKey.slice(0, primaryObjectKey.indexOf("/derived/") + "/derived/".length);
    const clean = productSlug.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
    const suffix = kind === "feed" ? "-feed-1200w.jpg" : "-og-1200w.jpg";
    const budget = Math.min(60, 255 - prefix.length - suffix.length);
    if (budget > 0) {
      return `${prefix}${clean.slice(0, budget).replace(/-+$/, "")}${suffix}`;
    }
  }
  return staticPreviewKey("home");
}

export function productFeedKeyFromPrimary(
  primaryObjectKey: string | null | undefined,
  productSlug: string,
): string {
  return productPreviewKeyFromPrimary(primaryObjectKey, productSlug, "feed");
}

export type BuildMetadataOptions = {
  title: string;
  description: string;
  path: string;
  imageKey: string;
  imageAlt: string;
  type?: "website" | "article";
  noIndex?: boolean;
  absoluteTitle?: boolean;
};

export function buildMetadata(opts: BuildMetadataOptions): Metadata {
  const imageAbsUrl = mediaUrl(opts.imageKey);
  const fullUrl = siteUrl(opts.path);
  return {
    title: opts.absoluteTitle ? { absolute: opts.title } : opts.title,
    description: opts.description,
    alternates: opts.noIndex
      ? undefined
      : {
          canonical: opts.path,
          languages: { "en-IN": opts.path },
        },
    robots: opts.noIndex ? { index: false, follow: false } : undefined,
    openGraph: {
      title: opts.title,
      description: opts.description,
      url: fullUrl,
      type: opts.type ?? "website",
      siteName: siteConfig.brand.name,
      locale: siteConfig.brand.locale,
      images: [
        {
          url: imageAbsUrl,
          width: 1200,
          height: 630,
          type: "image/jpeg",
          alt: opts.imageAlt,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: opts.title,
      description: opts.description,
      images: [{ url: imageAbsUrl, alt: opts.imageAlt }],
    },
  };
}

export function buildOrganizationJsonLd(): Record<string, unknown> {
  return {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "Organization",
    name: siteConfig.brand.name,
    url: siteUrl(),
    logo: siteUrl("/brand/logo-mark.png"),
    telephone: siteConfig.contact.whatsappNumber,
    description: siteConfig.brand.description,
    address: {
      "@type": "PostalAddress",
      addressLocality: siteConfig.brand.city,
      addressRegion: siteConfig.brand.state,
      addressCountry: "IN",
    },
  };
}

export function buildLocalBusinessJsonLd(): Record<string, unknown> {
  return {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "LocalBusiness",
    name: siteConfig.brand.name,
    url: siteUrl(),
    telephone: siteConfig.contact.whatsappNumber,
    image: mediaUrl(staticPreviewKey("home")),
    description: siteConfig.brand.description,
    priceRange: "INR 1299+",
    address: {
      "@type": "PostalAddress",
      ...(cleanPublicValue(siteConfig.contact.addressLine)
        ? { streetAddress: cleanPublicValue(siteConfig.contact.addressLine) }
        : {}),
      addressLocality: siteConfig.brand.city,
      addressRegion: siteConfig.brand.state,
      addressCountry: "IN",
    },
  };
}

export function buildWebsiteSearchJsonLd(): Record<string, unknown> {
  return {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "WebSite",
    name: siteConfig.brand.name,
    url: siteUrl(),
    inLanguage: siteConfig.brand.hreflang,
    potentialAction: {
      "@type": "SearchAction",
      target: {
        "@type": "EntryPoint",
        urlTemplate: siteUrl("/shop?q={search_term_string}"),
      },
      "query-input": "required name=search_term_string",
    },
  };
}

export function buildBreadcrumbJsonLd(
  items: Array<{ name: string; path: string }>,
): Record<string, unknown> {
  return {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, idx) => ({
      "@type": "ListItem",
      position: idx + 1,
      name: item.name,
      item: siteUrl(item.path),
    })),
  };
}
