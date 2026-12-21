import type { Metadata } from "next";
import { CustomBriefForm } from "@/components/forms/custom-brief-form";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export const metadata: Metadata = buildMetadata({
  title: "Custom Size Backdrops & Urgent Shoots",
  description:
    "Send your wall size, theme and shoot date. We confirm price, print preview and delivery date before you pay.",
  path: "/custom",
  imageKey: staticPreviewKey("custom"),
  imageAlt: "Custom size photography backdrops printed in Surat",
});

const STEPS = [
  {
    num: "01",
    title: "Send your brief",
    body: "Theme, wall size, shoot date and city.",
  },
  {
    num: "02",
    title: "We confirm on WhatsApp",
    body: "Price, print preview and delivery date, before you pay.",
  },
  {
    num: "03",
    title: "Printed and delivered",
    body: "Made to order in Surat and sent to your door.",
  },
] as const;

export default function CustomSizePage() {
  return (
    <section className="py-12 lg:py-20">
      <Container className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <Eyebrow>Custom size and urgent shoots</Eyebrow>
          <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[66px]">
            Tell us the wall and the date.
          </h1>
          <p className="mt-5 max-w-[460px] font-body text-[16px] leading-[1.65] text-muted">
            {cleanPublicValue(siteConfig.contact.replyTime)
              ? `A person reads your brief and replies on WhatsApp within ${cleanPublicValue(siteConfig.contact.replyTime)}. If we cannot make it in time, we say so before you pay.`
              : "A person reads your brief and replies on WhatsApp. If we cannot make it in time, we say so before you pay."}
          </p>

          <ol className="mt-9 divide-y divide-rule border-y border-rule">
            {STEPS.map((step) => (
              <li key={step.num} className="flex gap-5 py-5">
                <span className="font-display text-[22px] font-medium leading-none text-gold-text">
                  {step.num}
                </span>
                <div>
                  <h2 className="font-body text-[15px] font-semibold text-ink">
                    {step.title}
                  </h2>
                  <p className="mt-1 font-body text-[14px] text-muted">
                    {step.body}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <div className="lg:col-span-6">
          <CustomBriefForm />
        </div>
      </Container>
    </section>
  );
}
