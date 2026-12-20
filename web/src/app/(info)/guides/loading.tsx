import { Container } from "@/components/ui/container";

export default function GuidesLoading() {
  return (
    <section className="py-12 lg:py-16" aria-busy="true" aria-label="Loading guides">
      <Container className="space-y-6">
        <div className="h-14 w-64 rounded-[2px] bg-linen" />
        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          {Array.from({ length: 3 }).map((_, idx) => (
            <div key={idx} className="h-48 w-full rounded-[2px] bg-linen" />
          ))}
        </div>
      </Container>
    </section>
  );
}
