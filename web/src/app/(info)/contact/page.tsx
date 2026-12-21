import type { Metadata } from "next";
import { ContactForm } from "@/components/forms/contact-form";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon } from "@/components/ui/icon";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export const metadata: Metadata = buildMetadata({
  title: "Contact Us",
  description:
    "Reach Backdrop Imperia in Surat on WhatsApp, phone or email for backdrop orders, custom sizes and studio sets.",
  path: "/contact",
  imageKey: staticPreviewKey("contact"),
  imageAlt: "Contact Backdrop Imperia on WhatsApp",
});

const CONTACT_ROWS = [
  { label: "WhatsApp", value: cleanPublicValue(siteConfig.contact.whatsappNumber) },
  { label: "Phone", value: cleanPublicValue(siteConfig.contact.phone) },
  { label: "Email", value: cleanPublicValue(siteConfig.contact.email) },
  { label: "Workshop", value: cleanPublicValue(siteConfig.contact.fullAddress) },
  { label: "Hours", value: cleanPublicValue(siteConfig.contact.hours) },
].filter((row): row is { label: string; value: string } => Boolean(row.value));

export default function ContactPage() {
  const replyTime = cleanPublicValue(siteConfig.contact.replyTime);
  return (
    <section className="py-12 lg:py-20">
      <Container className="grid grid-cols-1 gap-12 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <Eyebrow>Contact us</Eyebrow>
          <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[66px]">
            Talk to a person, not a form.
          </h1>
          <p className="mt-5 max-w-[440px] font-body text-[16px] leading-[1.65] text-muted">
            WhatsApp is the fastest way to reach us.
            {replyTime ? ` We usually reply within ${replyTime}.` : ""}
          </p>

          <dl className="mt-9 divide-y divide-rule border-y border-rule font-body text-[15px]">
            {CONTACT_ROWS.map((row) => (
              <div
                key={row.label}
                className="flex flex-col gap-1 py-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4"
              >
                <dt className="inline-flex items-center gap-2 text-muted">
                  {row.label === "WhatsApp" ? (
                    <Icon name="whatsapp-support" size={20} className="text-ink" />
                  ) : null}
                  <span>{row.label}</span>
                </dt>
                <dd className="font-medium text-ink sm:text-right">{row.value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="lg:col-span-6">
          <ContactForm />
        </div>
      </Container>
    </section>
  );
}
