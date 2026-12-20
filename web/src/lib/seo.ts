import { siteConfig } from "@/lib/site-config";

const baseUrl = siteConfig.brand.url.replace(/\/+$/, "");

export function buildOrganizationJsonLd(): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: siteConfig.brand.name,
    url: baseUrl,
    logo: `${baseUrl}/brand/logo-mark.png`,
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
    url: baseUrl,
    image: `${baseUrl}/brand/og-default.png`,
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
    url: baseUrl,
    inLanguage: siteConfig.brand.hreflang,
    potentialAction: {
      "@type": "SearchAction",
      target: {
        "@type": "EntryPoint",
        urlTemplate: `${baseUrl}/shop?q={search_term_string}`,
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
      item: `${baseUrl}${item.path}`,
    })),
  };
}
