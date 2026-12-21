import { Container } from "@/components/ui/container";

export default function AccountLoading() {
  return (
    <section className="py-12 lg:py-16">
      <Container>
        <div className="h-12 w-64 animate-pulse rounded-[2px] bg-linen" />
        <div className="mt-8 h-64 animate-pulse rounded-[2px] bg-linen" />
      </Container>
    </section>
  );
}
