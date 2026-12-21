import { listProducts } from "@/lib/api-client";
import { productFeedKeyFromPrimary, staticPreviewKey } from "@/lib/seo";
import { siteConfig } from "@/lib/site-config";
import { mediaUrl, siteUrl } from "@/lib/urls";

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

export async function buildCatalogFeedXml(channelTitle: string): Promise<string> {
  const storeRoot = siteUrl();
  let itemsXml = "";

  try {
    const res = await listProducts(
      { page: 1, page_size: 48, sort: "featured" },
      { cache: "no-store" },
    );
    itemsXml = res.items
      .map((item) => {
        const link = siteUrl(`/product/${item.slug}`);
        const feedKey = productFeedKeyFromPrimary(item.primary_media?.object_key, item.slug);
        const image = item.primary_media?.object_key
          ? mediaUrl(feedKey)
          : mediaUrl(staticPreviewKey("shop"));
        const price = `${(item.starting_price_paise / 100).toFixed(2)} INR`;
        return [
          "<item>",
          `<g:id>${escapeXml(String(item.id))}</g:id>`,
          `<g:title>${escapeXml(item.name)}</g:title>`,
          `<g:description>${escapeXml(item.short_description)}</g:description>`,
          `<g:link>${escapeXml(link)}</g:link>`,
          `<g:image_link>${escapeXml(image)}</g:image_link>`,
          `<g:availability>in_stock</g:availability>`,
          `<g:condition>new</g:condition>`,
          `<g:price>${escapeXml(price)}</g:price>`,
          `<g:brand>${escapeXml(siteConfig.brand.name)}</g:brand>`,
          `<g:product_type>${escapeXml(item.occasion)}</g:product_type>`,
          "</item>",
        ].join("");
      })
      .join("\n");
  } catch {
    itemsXml = "";
  }

  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">
<channel>
  <title>${escapeXml(channelTitle)}</title>
  <link>${escapeXml(storeRoot)}</link>
  <description>${escapeXml(siteConfig.brand.description)}</description>
  ${itemsXml}
</channel>
</rss>`;
}
