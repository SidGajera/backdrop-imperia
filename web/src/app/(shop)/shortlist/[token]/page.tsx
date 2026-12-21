import Link from "next/link";
import { notFound } from "next/navigation";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { MediaImage } from "@/components/ui/media-image";
import { formatInrFromPaise, getPublicShortlist } from "@/lib/api-client";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata = buildMetadata({
  title: "Shared Shortlist | Backdrop Imperia",
  description: "A curated list of photography backdrops shared from Backdrop Imperia.",
  path: "/shortlist",
  imageKey: staticPreviewKey("shop"),
  imageAlt: "Shared Backdrop Imperia shortlist",
  noIndex: true,
  absoluteTitle: true,
});

export default async function PublicShortlistPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const data = await getPublicShortlist(token);
  if (!data) notFound();

  return (
    <section className="py-12 lg:py-16">
      <Container>
        <Eyebrow>Shared shortlist</Eyebrow>
        <h1 className="mt-3 font-display text-[42px] font-medium leading-none text-ink">
          {data.name}
        </h1>
        <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((item) => (
            <Link
              key={item.product_id}
              href={`/product/${item.slug}`}
              className="group rounded-[2px] border border-rule bg-linen p-4 transition-colors hover:border-ink"
            >
              <div className="relative aspect-[4/3] overflow-hidden rounded-[2px] bg-placeholder">
                {item.thumb_key ? (
                  <MediaImage
                    objectKey={item.thumb_key}
                    variant="thumb"
                    alt={item.name}
                    fill
                    className="object-cover"
                  />
                ) : null}
              </div>
              <p className="mt-3 font-display text-[24px] text-ink group-hover:text-gold-text">
                {item.name}
              </p>
              <p className="font-body text-[14px] text-muted">
                {formatInrFromPaise(item.starting_price_paise)}
              </p>
            </Link>
          ))}
        </div>
      </Container>
    </section>
  );
}
