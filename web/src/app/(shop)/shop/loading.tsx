import { Container } from "@/components/ui/container";

export default function ShopLoading() {
  return (
    <section className="py-10 lg:py-14" aria-busy="true" aria-label="Loading shop">
      <Container>
        <div className="mb-8 h-14 w-64 rounded-[2px] bg-linen" />
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:gap-10">
          <div className="space-y-4 lg:col-span-3">
            <div className="h-48 w-full rounded-[2px] bg-linen" />
            <div className="h-36 w-full rounded-[2px] bg-linen" />
          </div>
          <div className="grid grid-cols-2 gap-5 lg:col-span-9 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, idx) => (
              <div key={idx} className="space-y-3">
                <div className="aspect-[4/5] w-full rounded-[2px] bg-placeholder" />
                <div className="h-5 w-3/4 rounded-[2px] bg-linen" />
                <div className="h-4 w-1/2 rounded-[2px] bg-linen" />
              </div>
            ))}
          </div>
        </div>
      </Container>
    </section>
  );
}
