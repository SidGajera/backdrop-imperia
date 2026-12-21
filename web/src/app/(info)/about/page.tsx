import type { Metadata } from "next";
import Link from "next/link";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon, type IconName } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import { listProducts } from "@/lib/api-client";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: "Our Story",
  description:
    "Printed to order in Surat, Gujarat. Over 15 years in the backdrop business with 50,000+ deliveries and 2,500+ studios supplied.",
  path: "/about",
  imageKey: staticPreviewKey("about"),
  imageAlt: "About Backdrop Imperia, Surat",
});

const VALUES: ReadonlyArray<{ title: string; body: string; icon: IconName }> = [
  {
    title: "Honest sizes",
    body: "The size and print you see is the size and print you get. We confirm both before you pay.",
    icon: "custom-size",
  },
  {
    title: "Fabric that lasts",
    body: "Washable and wrinkle resistant, so one backdrop serves many shoots.",
    icon: "washable-fabric",
  },
  {
    title: "A real person replies",
    body: "Questions go to WhatsApp and a person answers, not a bot.",
    icon: "whatsapp-support",
  },
];

export default async function AboutPage() {
  let workshopMedia = null;
  try {
    const res = await listProducts(
      { collection: "texture", sort: "featured", page: 1, page_size: 4 },
      { next: { revalidate: 60 } },
    );
    workshopMedia = res.items.find((p) => p.primary_media)?.primary_media ?? null;
  } catch {
    workshopMedia = null;
  }

  return (
    <>
      <section className="py-12 lg:py-20">
        <Container className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <Eyebrow>Our story</Eyebrow>
            <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[66px]">
              Made in Surat, for the people who make memories.
            </h1>
            {cleanPublicValue(siteConfig.story.placeholderBody) ? (
              <p className="mt-6 max-w-[490px] font-body text-[16px] leading-[1.7] text-muted">
                {cleanPublicValue(siteConfig.story.placeholderBody)}
              </p>
            ) : null}
          </div>
          <div className="lg:col-span-6">
            <div className="relative aspect-[4/4] w-full overflow-hidden rounded-[2px] border border-rule bg-placeholder">
              {workshopMedia ? (
                <MediaImage
                  objectKey={workshopMedia.object_key}
                  alt={workshopMedia.alt_text}
                  fill
                  priority
                  blurDataURL={workshopMedia.blur_data_url ?? undefined}
                  sizes="(max-width: 1024px) 100vw, 50vw"
                  className="object-cover"
                />
              ) : null}
            </div>
          </div>
        </Container>
      </section>

      <section className="bg-ink py-12 text-ivory lg:py-16">
        <Container className="grid grid-cols-1 gap-8 text-center sm:grid-cols-3">
          <div>
            <p className="font-display text-[48px] font-medium leading-none">
              {siteConfig.brand.yearsInBusiness}
            </p>
            <p className="mt-2 font-body text-[14px] text-ivory/80">
              years printing backdrops
            </p>
          </div>
          <div>
            <p className="font-display text-[48px] font-medium leading-none">
              {siteConfig.brand.deliveriesMade}
            </p>
            <p className="mt-2 font-body text-[14px] text-ivory/80">
              deliveries made
            </p>
          </div>
          <div>
            <p className="font-display text-[48px] font-medium leading-none">
              {siteConfig.brand.studiosSupplied}
            </p>
            <p className="mt-2 font-body text-[14px] text-ivory/80">
              studios we supply
            </p>
          </div>
        </Container>
      </section>

      <section className="py-14 lg:py-20">
        <Container>
          <h2 className="font-display text-[40px] font-medium leading-[1.05] text-ink sm:text-[48px]">
            What we stand for
          </h2>
          <div className="mt-9 grid grid-cols-1 gap-8 sm:grid-cols-3">
            {VALUES.map((item) => (
              <div key={item.title} className="border-t border-ink pt-5">
                <Icon name={item.icon} size={36} className="mb-3 text-ink" />
                <h3 className="font-display text-[28px] font-medium text-ink">
                  {item.title}
                </h3>
                <p className="mt-2 font-body text-[15px] leading-[1.65] text-muted">
                  {item.body}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-14 flex flex-col gap-6 rounded-[2px] bg-linen p-8 lg:flex-row lg:items-center lg:justify-between lg:p-12">
            <div>
              <h2 className="font-display text-[36px] font-medium leading-[1.05] text-ink">
                Visit or message us
              </h2>
              {cleanPublicValue(siteConfig.contact.fullAddress) ? (
                <p className="mt-2 font-body text-[15px] text-muted">
                  {cleanPublicValue(siteConfig.contact.fullAddress)}
                </p>
              ) : (
                <p className="mt-2 font-body text-[15px] text-muted">
                  {siteConfig.brand.city}, {siteConfig.brand.state}
                </p>
              )}
              {cleanPublicValue(siteConfig.contact.hours) ? (
                <p className="mt-1 font-body text-[14px] text-muted">
                  Open {cleanPublicValue(siteConfig.contact.hours)}
                </p>
              ) : null}
            </div>
            <Link
              href="/custom"
              className={buttonClasses({
                variant: "primary",
                size: "md",
                className: "shrink-0",
              })}
            >
              Start a custom order
            </Link>
          </div>
        </Container>
      </section>
    </>
  );
}
