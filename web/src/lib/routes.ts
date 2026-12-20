export const ROUTES = {
  home: "/",
  shop: "/shop",
  product: (slug: string) => `/product/${encodeURIComponent(slug)}`,
  collection: (slug: string) => `/collections/${encodeURIComponent(slug)}`,
  cart: "/cart",
  checkout: "/checkout",
  confirmed: (orderNumber?: string, via?: string) => {
    const params = new URLSearchParams();
    if (orderNumber) params.set("order", orderNumber);
    if (via) params.set("via", via);
    const qs = params.toString();
    return qs ? `/confirmed?${qs}` : "/confirmed";
  },
  studios: "/studios",
  custom: "/custom",
  about: "/about",
  contact: "/contact",
  faq: "/faq",
  policies: "/policies",
  guides: "/guides",
  guide: (slug: string) => `/guides/${encodeURIComponent(slug)}`,
  admin: "/admin",
  adminLogin: "/admin/login",
  mediaTest: "/media-test",
  googleMerchantFeed: "/feeds/google-merchant.xml",
  metaCatalogFeed: "/feeds/meta-catalog.xml",
  guidesRssFeed: "/guides/feed.xml",
} as const;
