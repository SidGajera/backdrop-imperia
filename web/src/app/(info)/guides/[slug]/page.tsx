import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { JsonLd } from "@/components/seo/json-ld";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { ShareButtons } from "@/components/ui/share-buttons";
import { getCmsGuideBySlug } from "@/lib/api-client";
import { GUIDES, getGuideBySlug } from "@/lib/guides-content";
import {
  buildBreadcrumbJsonLd,
  buildMetadata,
  guidePreviewKey,
  SCHEMA_ORG_CONTEXT,
} from "@/lib/seo";
import { siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export function generateStaticParams() {
  return GUIDES.map((g) => ({ slug: g.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const cmsGuide = await getCmsGuideBySlug(slug);
  const guide = cmsGuide
    ? {
        slug: cmsGuide.slug,
        title: cmsGuide.title,
        description: cmsGuide.description,
        publishedAt: cmsGuide.published_at ?? "2026-12-01",
        sections: cmsGuide.sections_json,
      }
    : getGuideBySlug(slug);
  if (!guide) return { title: "Guide not found" };
  return buildMetadata({
    title: guide.title,
    description: guide.description,
    path: `/guides/${guide.slug}`,
    imageKey: guidePreviewKey(guide.slug),
    imageAlt: `${guide.title} guide preview`,
    type: "article",
  });
}

export default async function GuideDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const cmsGuide = await getCmsGuideBySlug(slug);
  const guide = cmsGuide
    ? {
        slug: cmsGuide.slug,
        title: cmsGuide.title,
        description: cmsGuide.description,
        publishedAt: cmsGuide.published_at ?? "2026-12-01",
        sections: cmsGuide.sections_json,
      }
    : getGuideBySlug(slug);
  if (!guide) notFound();

  const baseUrl = siteConfig.brand.url.replace(/\/+$/, "");
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Guides", path: "/guides" },
    { name: guide.title, path: `/guides/${guide.slug}` },
  ]);
  const articleJsonLd = {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "Article",
    headline: guide.title,
    description: guide.description,
    datePublished: guide.publishedAt,
    inLanguage: siteConfig.brand.hreflang,
    author: { "@type": "Organization", name: siteConfig.brand.name },
    mainEntityOfPage: `${baseUrl}/guides/${guide.slug}`,
  };

  return (
    <article className="py-12 lg:py-20">
      <JsonLd data={[breadcrumb, articleJsonLd]} />
      <Container className="max-w-[780px]">
        <Link
          href="/guides"
          className="inline-flex min-h-[40px] items-center font-body text-[13.5px] text-muted underline underline-offset-4 hover:text-ink"
        >
          Back to all guides
        </Link>

        <Eyebrow className="mt-6">Buyer guide</Eyebrow>
        <h1 className="mt-3 font-display text-[44px] font-medium leading-[1.02] tracking-[-0.02em] text-ink sm:text-[58px]">
          {guide.title}
        </h1>
        <p className="mt-4 font-body text-[16.5px] leading-[1.65] text-muted">
          {guide.description}
        </p>

        <div className="mt-6">
          <ShareButtons title={guide.title} path={`/guides/${guide.slug}`} />
        </div>

        <div className="mt-10 space-y-8 border-t border-rule pt-8">
          {guide.sections.map((section) => (
            <section key={section.heading}>
              <h2 className="font-display text-[32px] font-medium leading-tight text-ink">
                {section.heading}
              </h2>
              <div className="mt-3 space-y-4 font-body text-[16px] leading-[1.7] text-muted">
                {section.paragraphs.map((p) => (
                  <p key={p}>{p}</p>
                ))}
              </div>
            </section>
          ))}
        </div>
      </Container>
    </article>
  );
}
