import type { Metadata } from "next";
import Link from "next/link";
import { JsonLd } from "@/components/seo/json-ld";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { getCmsGuides } from "@/lib/api-client";
import { GUIDES } from "@/lib/guides-content";
import { buildBreadcrumbJsonLd, buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  ...buildMetadata({
    title: "Backdrop Buyer Guides",
    description:
      "Practical guides on photography backdrop sizes, washable matte fabric care and planning studio sets.",
    path: "/guides",
    imageKey: staticPreviewKey("guides"),
    imageAlt: "Backdrop Imperia photography guides",
  }),
  alternates: {
    canonical: "/guides",
    languages: { "en-IN": "/guides" },
    types: { "application/rss+xml": "/guides/feed.xml" },
  },
};

export default async function GuidesIndexPage() {
  const cmsGuides = await getCmsGuides();
  const guides =
    cmsGuides.length > 0
      ? cmsGuides.map((g) => ({
          slug: g.slug,
          title: g.title,
          description: g.description,
          readingMinutes: g.reading_minutes,
        }))
      : GUIDES;
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Guides", path: "/guides" },
  ]);

  return (
    <section className="py-12 lg:py-20">
      <JsonLd data={breadcrumb} />
      <Container>
        <Eyebrow>Guides</Eyebrow>
        <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[64px]">
          Practical notes for better shoots.
        </h1>
        <p className="mt-4 max-w-[540px] font-body text-[16px] leading-[1.65] text-muted">
          Straightforward answers on sizing, lighting, fabric care and rotating
          studio sets.{" "}
          <Link href="/guides/feed.xml" className="underline underline-offset-4 hover:text-ink">
            RSS feed
          </Link>
          .
        </p>

        <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
          {guides.map((guide) => (
            <Link
              key={guide.slug}
              href={`/guides/${guide.slug}`}
              className="group flex flex-col justify-between rounded-[2px] border border-rule bg-linen p-7 transition-colors hover:border-ink"
            >
              <div>
                <p className="font-body text-[12px] uppercase tracking-[1.4px] text-gold-text">
                  {guide.readingMinutes} min read
                </p>
                <h2 className="mt-3 font-display text-[30px] font-medium leading-[1.1] text-ink group-hover:text-gold-text">
                  {guide.title}
                </h2>
                <p className="mt-3 font-body text-[14.5px] leading-[1.6] text-muted">
                  {guide.description}
                </p>
              </div>
              <span className="mt-6 inline-flex font-body text-[13.5px] font-medium text-ink underline underline-offset-4">
                Read guide
              </span>
            </Link>
          ))}
        </div>
      </Container>
    </section>
  );
}
