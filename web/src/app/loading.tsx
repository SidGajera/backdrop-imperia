import { Container } from "@/components/ui/container";

export default function HomeLoading() {
  return (
    <section className="py-12 lg:py-16" aria-busy="true" aria-label="Loading page">
      <Container className="grid grid-cols-1 gap-10 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-6">
          <div className="h-4 w-48 rounded-[2px] bg-linen" />
          <div className="h-16 w-4/5 rounded-[2px] bg-linen" />
          <div className="h-20 w-full rounded-[2px] bg-linen" />
          <div className="flex gap-3 pt-2">
            <div className="h-12 w-52 rounded-[2px] bg-linen" />
            <div className="h-12 w-44 rounded-[2px] bg-linen" />
          </div>
        </div>
        <div className="aspect-[4/5] w-full rounded-[2px] bg-placeholder lg:col-span-6" />
      </Container>
    </section>
  );
}
