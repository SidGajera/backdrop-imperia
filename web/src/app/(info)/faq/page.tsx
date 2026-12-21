import type { Metadata } from "next";
import Link from "next/link";
import { Plus } from "lucide-react";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { getCmsFaqs } from "@/lib/api-client";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: "Frequently Asked Questions",
  description:
    "Answers about ordering, sizes, washable fabric care, delivery times across India and returns.",
  path: "/faq",
  imageKey: staticPreviewKey("faq"),
  imageAlt: "Backdrop Imperia FAQ",
});

const FAQ_GROUPS = [
  {
    heading: "Ordering",
    items: [
      {
        q: "How do I place an order?",
        a: "Add your backdrop and size to the bag and check out online, or choose Confirm on WhatsApp if you prefer to verify size and delivery date with us first.",
      },
      {
        q: "Can I order a custom design?",
        a: "Yes. Share your wall size, shoot date and reference design on our Custom size page and we confirm pricing before production begins.",
      },
    ],
  },
  {
    heading: "Sizes and printing",
    items: [
      {
        q: "Which sizes do you print?",
        a: "Standard sizes are 5 x 7 ft, 6 x 8 ft, 8 x 8 ft and 8 x 10 ft. Custom wall and floor sizes are printed on request.",
      },
      {
        q: "What is the fabric?",
        a: `Matte, washable, wrinkle resistant fabric designed for zero studio glare.${cleanPublicValue(siteConfig.business.gsmAndPrintType) ? ` ${cleanPublicValue(siteConfig.business.gsmAndPrintType)}` : ""}`,
      },
    ],
  },
  {
    heading: "Care",
    items: [
      {
        q: "How do I wash a backdrop?",
        a: `Every backdrop is washable.${cleanPublicValue(siteConfig.business.washSteps) ? ` ${cleanPublicValue(siteConfig.business.washSteps)}` : " Cold gentle wash and air dry flat."}`,
      },
      {
        q: "How do I remove creases?",
        a: "Hang the backdrop flat before your shoot or use gentle low steam from the reverse side.",
      },
    ],
  },
  {
    heading: "Delivery",
    items: [
      {
        q: "How long does delivery take?",
        a: `Printed to order in Surat${cleanPublicValue(siteConfig.business.productionTime) ? ` (usually ${cleanPublicValue(siteConfig.business.productionTime)})` : ""}.${cleanPublicValue(siteConfig.business.deliveryDaysByCity) ? ` City delivery timelines: ${cleanPublicValue(siteConfig.business.deliveryDaysByCity)}` : " Tracking is shared on WhatsApp once dispatched."}`,
      },
      {
        q: "Do you deliver across India?",
        a: "Yes, we ship to studios and families across India with tracking shared on WhatsApp.",
      },
    ],
  },
  {
    heading: "Returns",
    items: [
      {
        q: "What if the print is wrong or damaged?",
        a:
          cleanPublicValue(siteConfig.policies.replacementPolicy) ??
          "Message us on WhatsApp with photos of any print defect or damage so we can review and replace it.",
      },
      {
        q: "Can I cancel an order?",
        a:
          cleanPublicValue(siteConfig.policies.madeToOrderTerms) ??
          "Custom and made-to-order backdrops begin printing after confirmation. Message us quickly on WhatsApp for any change.",
      },
    ],
  },
] as const;

export default async function FaqPage() {
  const cmsFaqs = await getCmsFaqs();
  const nonHomeFaqs = cmsFaqs.filter((f) => f.group_name.toLowerCase() !== "home");
  const groupsMap = new Map<string, Array<{ q: string; a: string }>>();
  for (const row of nonHomeFaqs) {
    const list = groupsMap.get(row.group_name) ?? [];
    list.push({ q: row.question, a: row.answer });
    groupsMap.set(row.group_name, list);
  }
  const faqGroups =
    groupsMap.size > 0
      ? Array.from(groupsMap.entries()).map(([heading, items]) => ({ heading, items }))
      : FAQ_GROUPS.map((g) => ({ heading: g.heading, items: [...g.items] }));

  const faqJsonLd = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: faqGroups.flatMap((group) =>
      group.items.map((item) => ({
        "@type": "Question",
        name: item.q,
        acceptedAnswer: {
          "@type": "Answer",
          text: item.a,
        },
      })),
    ),
  };

  return (
    <section className="py-12 lg:py-20">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(faqJsonLd) }}
      />
      <Container>
        <Eyebrow>Help</Eyebrow>
        <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[66px]">
          Questions, answered.
        </h1>

        <div className="mt-12 divide-y divide-ink border-t border-ink">
          {faqGroups.map((group) => (
            <div
              key={group.heading}
              className="grid grid-cols-1 gap-6 py-10 lg:grid-cols-12"
            >
              <div className="lg:col-span-4">
                <h2 className="font-display text-[32px] font-medium leading-tight text-ink">
                  {group.heading}
                </h2>
              </div>
              <div className="divide-y divide-rule lg:col-span-8">
                {group.items.map((item) => (
                  <details key={item.q} className="group py-1">
                    <summary className="flex min-h-[56px] cursor-pointer list-none items-center justify-between gap-4 font-display text-[24px] font-medium text-ink transition-colors hover:text-gold-text [&::-webkit-details-marker]:hidden">
                      <span>{item.q}</span>
                      <Plus
                        className="h-5 w-5 shrink-0 text-gold-text transition-transform duration-150 group-open:rotate-45"
                        strokeWidth={1.6}
                        aria-hidden="true"
                      />
                    </summary>
                    <p className="pb-5 font-body text-[15px] leading-[1.65] text-muted">
                      {item.a}
                    </p>
                  </details>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-12 flex flex-col gap-6 rounded-[2px] bg-linen p-8 lg:flex-row lg:items-center lg:justify-between lg:p-12">
          <h2 className="font-display text-[36px] font-medium leading-[1.05] text-ink">
            Still unsure? Ask us directly.
          </h2>
          <Link
            href="/contact"
            className={buttonClasses({
              variant: "primary",
              size: "md",
              className: "shrink-0",
            })}
          >
            Contact us
          </Link>
        </div>
      </Container>
    </section>
  );
}
