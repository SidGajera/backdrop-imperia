import type { Metadata } from "next";
import { StudioEnquiryForm } from "@/components/forms/studio-enquiry-form";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon, type IconName } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import { listProducts } from "@/lib/api-client";
import { buildWhatsAppUrl, cleanPublicValue, siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: "Studio Backdrop Sets (3, 6 or 12 Themes)",
  description:
    "Coordinated washable photography backdrop sets sized to your studio floor. Trusted by 2,500+ studios across India.",
  path: "/studios",
  imageKey: staticPreviewKey("studios"),
  imageAlt: "Backdrop Imperia studio backdrop sets",
});

const TIERS = [
  {
    key: "starter",
    eyebrow: "Starter",
    count: "3",
    subtitle: "themes of your choice",
    featured: false,
    price: cleanPublicValue(siteConfig.business.studioSets.starterPrice),
    saving: cleanPublicValue(siteConfig.business.studioSets.starterSaving),
    bullets: ["One corner refreshed", "Sizes matched to your floor"],
  },
  {
    key: "working",
    eyebrow: "Working studio",
    count: "6",
    subtitle: "themes of your choice",
    featured: true,
    price: cleanPublicValue(siteConfig.business.studioSets.workingPrice),
    saving: cleanPublicValue(siteConfig.business.studioSets.workingSaving),
    bullets: ["Two corners, mixed themes", "Priority printing"],
  },
  {
    key: "full",
    eyebrow: "Full floor",
    count: "12",
    subtitle: "themes of your choice",
    featured: false,
    price: cleanPublicValue(siteConfig.business.studioSets.fullFloorPrice),
    saving: cleanPublicValue(siteConfig.business.studioSets.fullFloorSaving),
    bullets: ["Every set refreshed", "Priority printing and delivery"],
  },
] as const;

const STUDIO_PERKS: ReadonlyArray<{ title: string; body: string; icon: IconName }> = [
  {
    title: "Studio rate",
    body: `Bundle pricing on every set.${cleanPublicValue(siteConfig.business.bundleTerms) ? ` ${cleanPublicValue(siteConfig.business.bundleTerms)}` : ""}`,
    icon: "studio-sets",
  },
  {
    title: "Your sizes",
    body: "We print to the wall and floor sizes your studio already uses.",
    icon: "custom-size",
  },
  {
    title: "Fast repeats",
    body: `Re-order a worn theme without waiting in a queue.${cleanPublicValue(siteConfig.business.repeatOrderTime) ? ` ${cleanPublicValue(siteConfig.business.repeatOrderTime)}` : ""}`,
    icon: "delivery",
  },
  {
    title: "Washable fabric",
    body: "Baby shoots are messy. Wash it and the set is ready for the next booking.",
    icon: "washable-fabric",
  },
];

export default async function StudiosPage() {
  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I would like studio set pricing for my floor plan.",
  );
  let studioMedia = null;
  try {
    const res = await listProducts(
      { collection: "luxury", sort: "featured", page: 1, page_size: 4 },
      { next: { revalidate: 60 } },
    );
    studioMedia = res.items.find((p) => p.primary_media)?.primary_media ?? null;
  } catch {
    studioMedia = null;
  }

  return (
    <>
      <section className="bg-ink py-14 text-ivory lg:py-20">
        <Container className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <Eyebrow tone="dark">For photographers and studios</Eyebrow>
            <h1 className="mt-4 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ivory sm:text-[62px]">
              Studio sets, made to match your floor.
            </h1>
            <p className="mt-5 max-w-[460px] font-body text-[16px] leading-[1.65] text-ivory/80">
              Trusted by {siteConfig.brand.studiosSupplied} studios, with{" "}
              {siteConfig.brand.yearsInBusiness} years and{" "}
              {siteConfig.brand.deliveriesMade} deliveries behind every set. Pick
              3, 6 or 12 themes and we print them in the sizes your studio uses.
            </p>
            <div className="mt-8">
              <a
                href="#studio-enquiry"
                className={buttonClasses({ variant: "gold", size: "md" })}
              >
                Ask for set pricing
              </a>
            </div>
          </div>
          <div className="lg:col-span-6">
            <div className="relative aspect-[16/10] w-full overflow-hidden rounded-[2px] border border-dark-rule bg-placeholder">
              {studioMedia ? (
                <MediaImage
                  objectKey={studioMedia.object_key}
                  alt={studioMedia.alt_text}
                  fill
                  priority
                  blurDataURL={studioMedia.blur_data_url ?? undefined}
                  sizes="(max-width: 1024px) 100vw, 50vw"
                  className="object-cover"
                />
              ) : null}
            </div>
          </div>
        </Container>
      </section>

      <section className="py-14 lg:py-20">
        <Container>
          <h2 className="font-display text-[40px] font-medium leading-[1.05] text-ink sm:text-[50px]">
            Choose your set
          </h2>

          <div className="mt-9 grid grid-cols-1 gap-6 lg:grid-cols-3">
            {TIERS.map((tier) => (
              <div
                key={tier.key}
                className={
                  tier.featured
                    ? "flex flex-col rounded-[2px] border border-ink bg-ink p-8 text-ivory"
                    : "flex flex-col rounded-[2px] border border-ink bg-ivory p-8 text-ink"
                }
              >
                <p
                  className={
                    tier.featured
                      ? "font-body text-[11.5px] font-medium uppercase tracking-[1.6px] text-gold-light"
                      : "font-body text-[11.5px] font-medium uppercase tracking-[1.6px] text-gold-text"
                  }
                >
                  {tier.eyebrow}
                </p>
                <p className="mt-5 font-display text-[64px] font-medium leading-none">
                  {tier.count}
                </p>
                <p
                  className={
                    tier.featured
                      ? "mt-2 font-body text-[14px] font-medium text-ivory/90"
                      : "mt-2 font-body text-[14px] font-medium text-ink"
                  }
                >
                  {tier.subtitle}
                </p>

                <ul
                  className={
                    tier.featured
                      ? "mt-6 flex-1 space-y-2 border-t border-dark-rule pt-6 font-body text-[14px] text-ivory/85"
                      : "mt-6 flex-1 space-y-2 border-t border-rule pt-6 font-body text-[14px] text-muted"
                  }
                >
                  {tier.bullets.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                  {tier.price ? <li>Set price: {tier.price}</li> : null}
                  {tier.saving ? <li>Bundle saving: {tier.saving}</li> : null}
                </ul>

                <a
                  href="#studio-enquiry"
                  className={buttonClasses({
                    variant: tier.featured ? "gold" : "outline",
                    size: "md",
                    fullWidth: true,
                    className: "mt-8",
                  })}
                >
                  Ask about this set
                </a>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section className="border-t border-rule py-14 lg:py-20">
        <Container className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <h2 className="font-display text-[40px] font-medium leading-[1.06] text-ink">
              What studios get
            </h2>
            <p className="mt-4 font-body text-[15px] leading-[1.65] text-muted">
              The same fabric as our retail range, at a studio rate, with the
              sizes and themes you actually shoot.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-8 sm:grid-cols-2 lg:col-span-8">
            {STUDIO_PERKS.map((perk) => (
              <div key={perk.title} className="border-t border-ink pt-4">
                <Icon name={perk.icon} size={34} className="mb-3 text-ink" />
                <h3 className="font-display text-[26px] font-medium text-ink">
                  {perk.title}
                </h3>
                <p className="mt-2 font-body text-[14.5px] leading-[1.6] text-muted">
                  {perk.body}
                </p>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section id="studio-enquiry" className="border-t border-rule py-14 lg:py-20">
        <Container className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <Eyebrow>Studio enquiry</Eyebrow>
            <h2 className="mt-3 font-display text-[42px] font-medium leading-[1.05] text-ink">
              Tell us your floor plan.
            </h2>
            <p className="mt-4 font-body text-[15.5px] leading-[1.65] text-muted">
              Send the wall sizes and the themes you want. We reply with a set
              price and a delivery date.
            </p>
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClasses({
                variant: "outline",
                size: "md",
                className: "mt-6",
              })}
            >
              Message us on WhatsApp
            </a>
          </div>
          <div className="lg:col-span-7">
            <StudioEnquiryForm />
          </div>
        </Container>
      </section>
    </>
  );
}
