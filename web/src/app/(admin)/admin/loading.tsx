import { Container } from "@/components/ui/container";

export default function AdminLoading() {
  return (
    <section className="py-10 lg:py-14" aria-busy="true" aria-label="Loading admin">
      <Container className="space-y-6">
        <div className="h-12 w-64 rounded-[2px] bg-linen" />
        <div className="h-12 w-full rounded-[2px] bg-linen" />
        <div className="h-80 w-full rounded-[2px] bg-linen" />
      </Container>
    </section>
  );
}
