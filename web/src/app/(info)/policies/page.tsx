import type { Metadata } from "next";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { getPublicSiteSettings } from "@/lib/api-client";
import { resolvePoliciesFromSettings } from "@/lib/policies-content";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: "Policies (Shipping, Privacy, Terms)",
  description:
    "Plain-language shipping and returns, privacy policy (India DPDP Act aware), and terms of sale for Backdrop Imperia.",
  path: "/policies",
  imageKey: staticPreviewKey("policies"),
  imageAlt: "Backdrop Imperia policies and terms",
});

export default async function PoliciesPage() {
  const settings = await getPublicSiteSettings();
  const { sections, footerNote } = resolvePoliciesFromSettings(settings);

  return (
    <section className="py-12 lg:py-20">
      <Container className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        <aside className="lg:col-span-3">
          <div className="lg:sticky lg:top-28">
            <Eyebrow>Policies</Eyebrow>
            <nav aria-label="Policy sections" className="mt-4 flex flex-col space-y-1">
              {sections.map((section) => (
                <a
                  key={section.id}
                  href={`#${section.id}`}
                  className="inline-flex min-h-[44px] items-center font-body text-[15px] text-ink transition-colors hover:text-gold-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                >
                  {section.title}
                </a>
              ))}
            </nav>
          </div>
        </aside>

        <div className="lg:col-span-9">
          <h1 className="font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[64px]">
            Plain terms, no fine print.
          </h1>

          <div className="mt-10 divide-y divide-ink border-t border-ink">
            {sections.map((section) => (
              <section key={section.id} id={section.id} className="scroll-mt-28 py-10">
                <h2 className="font-display text-[36px] font-medium leading-tight text-ink">
                  {section.title}
                </h2>
                <ul className="mt-5 list-disc space-y-3 pl-5 font-body text-[15.5px] leading-[1.65] text-muted">
                  {section.bullets.map((bullet, idx) => (
                    <li key={`${section.id}-${idx}`}>{bullet}</li>
                  ))}
                </ul>
              </section>
            ))}
          </div>

          {footerNote ? (
            <p className="mt-6 font-body text-[13px] text-muted">{footerNote}</p>
          ) : null}
        </div>
      </Container>
    </section>
  );
}
