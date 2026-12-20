import type { MetadataRoute } from "next";
import { listCollections, listProducts } from "@/lib/api-client";
import { GUIDES } from "@/lib/guides-content";
import { siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const baseUrl = siteConfig.brand.url.replace(/\/+$/, "");
  const now = new Date();

  const staticRoutes: MetadataRoute.Sitemap = [
    { url: `${baseUrl}/`, lastModified: now, changeFrequency: "weekly", priority: 1.0 },
    { url: `${baseUrl}/shop`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${baseUrl}/studios`, lastModified: now, changeFrequency: "monthly", priority: 0.8 },
    { url: `${baseUrl}/custom`, lastModified: now, changeFrequency: "monthly", priority: 0.8 },
    { url: `${baseUrl}/about`, lastModified: now, changeFrequency: "monthly", priority: 0.6 },
    { url: `${baseUrl}/contact`, lastModified: now, changeFrequency: "monthly", priority: 0.6 },
    { url: `${baseUrl}/faq`, lastModified: now, changeFrequency: "monthly", priority: 0.6 },
    { url: `${baseUrl}/policies`, lastModified: now, changeFrequency: "yearly", priority: 0.4 },
    { url: `${baseUrl}/guides`, lastModified: now, changeFrequency: "weekly", priority: 0.7 },
  ];

  const guideRoutes: MetadataRoute.Sitemap = GUIDES.map((guide) => ({
    url: `${baseUrl}/guides/${guide.slug}`,
    lastModified: new Date(guide.publishedAt),
    changeFrequency: "monthly",
    priority: 0.6,
  }));

  let collectionRoutes: MetadataRoute.Sitemap = [];
  let productRoutes: MetadataRoute.Sitemap = [];

  try {
    const collections = await listCollections({ cache: "no-store" });
    collectionRoutes = collections.map((col) => ({
      url: `${baseUrl}/collections/${col.slug}`,
      lastModified: now,
      changeFrequency: "weekly",
      priority: 0.8,
    }));
  } catch {
    collectionRoutes = [];
  }

  try {
    let page = 1;
    let totalPages = 1;
    const collected: MetadataRoute.Sitemap = [];
    while (page <= totalPages && page <= 20) {
      const res = await listProducts(
        { page, page_size: 48, sort: "featured" },
        { cache: "no-store" },
      );
      totalPages = res.total_pages;
      for (const item of res.items) {
        collected.push({
          url: `${baseUrl}/product/${item.slug}`,
          lastModified: new Date(item.created_at),
          changeFrequency: "weekly",
          priority: 0.9,
        });
      }
      page += 1;
    }
    productRoutes = collected;
  } catch {
    productRoutes = [];
  }

  return [...staticRoutes, ...collectionRoutes, ...productRoutes, ...guideRoutes];
}
