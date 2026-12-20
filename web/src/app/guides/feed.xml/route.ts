import { GUIDES } from "@/lib/guides-content";
import { siteConfig } from "@/lib/site-config";

function escapeXml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

export function GET() {
  const baseUrl = siteConfig.brand.url.replace(/\/+$/, "");
  const itemsXml = GUIDES.map((guide) => {
    const link = `${baseUrl}/guides/${guide.slug}`;
    return [
      "<item>",
      `<title>${escapeXml(guide.title)}</title>`,
      `<link>${escapeXml(link)}</link>`,
      `<guid isPermaLink="true">${escapeXml(link)}</guid>`,
      `<description>${escapeXml(guide.description)}</description>`,
      `<pubDate>${new Date(guide.publishedAt).toUTCString()}</pubDate>`,
      "</item>",
    ].join("");
  }).join("\n");

  const rss = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>${escapeXml(siteConfig.brand.name)} Guides</title>
  <link>${escapeXml(`${baseUrl}/guides`)}</link>
  <description>${escapeXml("Buyer guides on backdrop sizes, matte washable fabric care and studio planning.")}</description>
  <language>en-IN</language>
  ${itemsXml}
</channel>
</rss>`;

  return new Response(rss, {
    headers: {
      "Content-Type": "application/rss+xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
