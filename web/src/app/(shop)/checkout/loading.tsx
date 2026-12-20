import { Container } from "@/components/ui/container";

export default function CheckoutLoading() {
  return (
    <section className="py-10 lg:py-14" aria-busy="true" aria-label="Loading checkout">
      <Container className="grid grid-cols-1 gap-10 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <div className="h-12 w-56 rounded-[2px] bg-linen" />
          <div className="h-40 w-full rounded-[2px] bg-linen" />
          <div className="h-56 w-full rounded-[2px] bg-linen" />
        </div>
        <div className="h-80 w-full rounded-[2px] bg-linen lg:col-span-4" />
      </Container>
    </section>
  );
}
