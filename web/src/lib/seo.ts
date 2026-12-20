import { siteConfig } from "@/lib/site-config";
import { siteUrl } from "@/lib/urls";

export const SCHEMA_ORG_CONTEXT = "https://schema.org";
export const SCHEMA_IN_STOCK = "https://schema.org/InStock";
export const SCHEMA_NEW_CONDITION = "https://schema.org/NewCondition";

export function buildOrganizationJsonLd(): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: siteConfig.brand.name,
    url: siteUrl(),
    logo: siteUrl("/brand/logo-mark.png"),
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
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    name: siteConfig.brand.name,
    url: siteUrl(),
    image: siteUrl("/brand/og-default.png"),
    description: siteConfig.brand.description,
    priceRange: "INR 1299+",
    address: {
      "@type": "PostalAddress",
      streetAddress: siteConfig.contact.addressLine,
      addressLocality: siteConfig.brand.city,
      addressRegion: siteConfig.brand.state,
      addressCountry: "IN",
    },
  };
}

export function buildWebsiteSearchJsonLd(): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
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
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, idx) => ({
      "@type": "ListItem",
      position: idx + 1,
      name: item.name,
      item: siteUrl(item.path),
    })),
  };
}
