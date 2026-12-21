import Link from "next/link";
import { NewsletterForm } from "@/components/forms/newsletter-form";
import { Container } from "@/components/ui/container";
import { Logo } from "@/components/ui/logo";
import { buildWhatsAppUrl, cleanPublicValue, siteConfig } from "@/lib/site-config";

export function Footer() {
  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I have a question about a backdrop.",
  );

  return (
    <footer className="bg-ink text-ivory">
      <Container className="py-14 lg:py-16">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-8">
          <div className="lg:col-span-4 lg:pr-8">
            <Link
              href="/"
              className="inline-flex min-h-[44px] items-center rounded-[2px] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-light"
              aria-label={`${siteConfig.brand.name} home`}
            >
              <Logo tone="dark" className="h-[26px] sm:h-[28px]" />
            </Link>
            <p className="mt-4 max-w-[300px] font-body text-[14px] leading-[1.65] text-ivory/80">
              {siteConfig.brand.description}
            </p>
            <div className="mt-6 max-w-[340px]">
              <h2 className="mb-2 font-body text-[11.5px] font-medium uppercase leading-none tracking-[1.6px] text-gold-light">
                New design notes
              </h2>
              <NewsletterForm tone="dark" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-8 sm:grid-cols-4 lg:col-span-8 lg:gap-6">
            <div>
              <h2 className="font-body text-[11.5px] font-medium uppercase leading-none tracking-[1.6px] text-gold-light">
                Shop
              </h2>
              <ul className="mt-3">
                {siteConfig.navigation.footer.shop.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h2 className="font-body text-[11.5px] font-medium uppercase leading-none tracking-[1.6px] text-gold-light">
                Company
              </h2>
              <ul className="mt-3">
                {siteConfig.navigation.footer.company.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h2 className="font-body text-[11.5px] font-medium uppercase leading-none tracking-[1.6px] text-gold-light">
                Help
              </h2>
              <ul className="mt-3">
                {siteConfig.navigation.footer.help.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
                <li>
                  <Link
                    href="/planner"
                    className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                  >
                    Shoot Planner
                  </Link>
                </li>
                <li>
                  <Link
                    href="/reviews"
                    className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                  >
                    Verified reviews
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="font-body text-[11.5px] font-medium uppercase leading-none tracking-[1.6px] text-gold-light">
                Contact
              </h2>
              <ul className="mt-3">
                <li>
                  <Link
                    href="/contact"
                    className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                  >
                    Contact us
                  </Link>
                </li>
                <li className="flex min-h-[44px] items-center font-body text-[14px] text-ivory/85">
                  {siteConfig.brand.city}, {siteConfig.brand.state}
                </li>
                {cleanPublicValue(siteConfig.contact.addressLine) ? (
                  <li className="flex min-h-[44px] items-center font-body text-[14px] text-ivory/85">
                    {cleanPublicValue(siteConfig.contact.addressLine)}
                  </li>
                ) : null}
                <li>
                  <a
                    href={whatsappUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[44px] items-center font-body text-[14px] text-ivory/90 transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                  >
                    WhatsApp {siteConfig.contact.whatsappNumber}
                  </a>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div className="mt-12 flex flex-col gap-4 border-t border-dark-rule pt-6 font-body text-[12.5px] text-ivory/70 sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; {siteConfig.brand.name}</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <Link
              href="/policies#shipping"
              className="inline-flex min-h-[44px] items-center transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
            >
              Shipping and returns
            </Link>
            <span aria-hidden="true">&middot;</span>
            <Link
              href="/policies#privacy"
              className="inline-flex min-h-[44px] items-center transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
            >
              Privacy
            </Link>
            <span aria-hidden="true">&middot;</span>
            <Link
              href="/policies#terms"
              className="inline-flex min-h-[44px] items-center transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
            >
              Terms
            </Link>
          </div>
        </div>
      </Container>
    </footer>
  );
}
