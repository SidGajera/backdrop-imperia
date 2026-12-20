import { buildCatalogFeedXml } from "@/lib/product-feed";

export const dynamic = "force-dynamic";

export async function GET() {
  const xml = await buildCatalogFeedXml("Backdrop Imperia - Google Merchant Center Feed");
  return new Response(xml, {
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "Cache-Control": "public, max-age=1800",
    },
  });
}
