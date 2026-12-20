import type { Metadata } from "next";
import { CheckoutView } from "@/components/shop/checkout-view";
import { Container } from "@/components/ui/container";

export const metadata: Metadata = {
  title: "Checkout",
  robots: { index: false, follow: false },
};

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
