import { Container } from "@/components/ui/container";

export default function CollectionLoading() {
  return (
    <section className="py-10 lg:py-14" aria-busy="true" aria-label="Loading collection">
      <Container>
        <div className="h-14 w-72 rounded-[2px] bg-linen" />
        <div className="mt-4 h-6 w-96 max-w-full rounded-[2px] bg-linen" />
        <div className="mt-10 grid grid-cols-2 gap-5 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, idx) => (
            <div key={idx} className="space-y-3">
              <div className="aspect-[4/5] w-full rounded-[2px] bg-placeholder" />
              <div className="h-5 w-3/4 rounded-[2px] bg-linen" />
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
