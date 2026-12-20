import { Container } from "@/components/ui/container";

export default function ProductLoading() {
  return (
    <section className="py-8 lg:py-12" aria-busy="true" aria-label="Loading product">
      <Container className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-7">
          <div className="aspect-[4/3] w-full rounded-[2px] bg-placeholder lg:aspect-[4/5]" />
        </div>
        <div className="space-y-5 lg:col-span-5">
          <div className="h-4 w-32 rounded-[2px] bg-linen" />
          <div className="h-14 w-4/5 rounded-[2px] bg-linen" />
          <div className="h-12 w-36 rounded-[2px] bg-linen" />
          <div className="flex gap-2.5">
            {Array.from({ length: 3 }).map((_, idx) => (
              <div key={idx} className="h-12 w-24 rounded-[2px] bg-linen" />
            ))}
          </div>
          <div className="h-14 w-full rounded-[2px] bg-linen" />
          <div className="h-14 w-full rounded-[2px] bg-linen" />
        </div>
      </Container>
    </section>
  );
}
