import { Container } from "@/components/ui/container";
import { buildWhatsAppUrl, siteConfig } from "@/lib/site-config";

export function AnnouncementBar() {
  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I would like to ask about custom sizes or an urgent shoot.",
  );

  return (
    <div className="bg-ink text-ivory">
      <Container className="flex min-h-[36px] items-center justify-center px-3 py-2 text-center text-[12px] font-medium leading-snug tracking-[0.02em] sm:px-6 sm:text-[12.5px] lg:justify-between">
        <p className="hidden lg:block">{siteConfig.announcement.left}</p>

        <a
          href={whatsappUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-[2px] text-ivory transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
        >
          <span className="lg:hidden">{siteConfig.announcement.mobile}</span>
          <span className="hidden lg:inline">
            {siteConfig.announcement.rightPrefix}
            {siteConfig.contact.whatsappNumber}
          </span>
        </a>
      </Container>
    </div>
  );
}
