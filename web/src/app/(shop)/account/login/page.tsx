import { Suspense } from "react";
import { SignInCard } from "@/components/account/sign-in-card";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata = buildMetadata({
  title: "Sign in | Backdrop Imperia",
  description: "Sign in with a one-time email code to view your orders, addresses and shortlist.",
  path: "/account/login",
  imageKey: staticPreviewKey("home"),
  imageAlt: "Backdrop Imperia account sign in",
  noIndex: true,
  absoluteTitle: true,
});

export default function AccountLoginPage() {
  return (
    <section className="py-12 lg:py-20">
      <Container>
        <div className="mx-auto max-w-[460px] text-center">
          <Eyebrow className="justify-center">Your account</Eyebrow>
          <h1 className="mt-4 font-display text-[44px] font-medium leading-[1.02] text-ink sm:text-[54px]">
            Sign in with email
          </h1>
          <p className="mt-3 font-body text-[15px] text-muted">
            No password required. View orders, download GST invoices, and keep a shortlist.
          </p>
        </div>
        <div className="mt-8">
          <Suspense fallback={<div className="mx-auto h-64 max-w-[460px] rounded-[2px] bg-linen" />}>
            <SignInCard />
          </Suspense>
        </div>
      </Container>
    </section>
  );
}
