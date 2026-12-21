import type { Metadata } from "next";
import { ShootPlanner } from "@/components/planner/shoot-planner";
import { JsonLd } from "@/components/seo/json-ld";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { buildBreadcrumbJsonLd, buildMetadata, staticPreviewKey } from "@/lib/seo";

export const metadata: Metadata = buildMetadata({
  title: "Shoot Planner: Pick Your Backdrop Size",
  description:
    "Enter your wall width, ceiling height and shoot type to get a practical backdrop size recommendation before you order.",
  path: "/planner",
  imageKey: staticPreviewKey("custom"),
  imageAlt: "Backdrop Imperia Shoot Planner",
});

export default function ShootPlannerPage() {
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Shoot Planner", path: "/planner" },
  ]);

  return (
    <section className="py-12 lg:py-20">
      <JsonLd data={breadcrumb} />
      <Container>
        <Eyebrow>Shoot Planner</Eyebrow>
        <h1 className="mt-4 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[62px]">
          Plan the right size before you print.
        </h1>
        <p className="mt-4 max-w-[580px] font-body text-[16px] leading-[1.65] text-muted">
          Pick the kind of shoot you are preparing and enter your wall space.
          We will suggest a ready size or tell you when a custom drop makes more sense.
        </p>

        <div className="mt-10 border-t border-rule pt-10">
          <ShootPlanner />
        </div>
      </Container>
    </section>
  );
}
