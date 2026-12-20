import Link from "next/link";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Icon } from "@/components/ui/icon";

export default function NotFound() {
  return (
    <section className="py-20 lg:py-28">
      <Container className="max-w-[600px] text-center">
        <Icon name="empty-results" size={64} className="mx-auto mb-3 text-ink" />
        <p className="font-display text-[120px] font-medium leading-none tracking-[-0.03em] text-gold-text sm:text-[152px]">
          404
        </p>
        <h1 className="mt-2 font-display text-[44px] font-medium leading-[1.06] text-ink sm:text-[54px]">
          This wall is bare.
        </h1>
        <p className="mx-auto mt-4 max-w-[380px] font-body text-[16px] leading-[1.6] text-muted">
          The page you wanted is not here. Try the shop or message us.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link
            href="/shop"
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            Shop backdrops
          </Link>
          <Link
            href="/contact"
            className={buttonClasses({ variant: "outline", size: "md" })}
          >
            Contact us
          </Link>
        </div>
      </Container>
    </section>
  );
}
