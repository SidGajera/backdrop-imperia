import type { Metadata } from "next";
import { CartView } from "@/components/shop/cart-view";
import { Container } from "@/components/ui/container";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const metadata: Metadata = buildMetadata({
  title: "Your bag",
  description: "Review your selected Backdrop Imperia backdrops before checkout.",
  path: "/cart",
  imageKey: staticPreviewKey("cart"),
  imageAlt: "Your Backdrop Imperia bag",
  noIndex: true,
});

export default function CartPage() {
  return (
    <section className="py-10 lg:py-16">
      <Container>
        <h1 className="mb-8 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[60px]">
          Your bag
        </h1>
        <CartView />
      </Container>
    </section>
  );
}
