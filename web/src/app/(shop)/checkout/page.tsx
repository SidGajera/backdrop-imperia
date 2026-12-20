import type { Metadata } from "next";
import { CheckoutView } from "@/components/shop/checkout-view";
import { Container } from "@/components/ui/container";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const metadata: Metadata = buildMetadata({
  title: "Checkout",
  description: "Complete your Backdrop Imperia order with UPI, cards, or NetBanking.",
  path: "/checkout",
  imageKey: staticPreviewKey("checkout"),
  imageAlt: "Backdrop Imperia checkout",
  noIndex: true,
});

export default function CheckoutPage() {
  return (
    <section className="py-10 lg:py-16">
      <Container>
        <h1 className="mb-8 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[60px]">
          Checkout
        </h1>
        <CheckoutView />
      </Container>
    </section>
  );
}
