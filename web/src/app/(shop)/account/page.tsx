import { AccountDashboard } from "@/components/account/account-dashboard";
import { Container } from "@/components/ui/container";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata = buildMetadata({
  title: "My Account | Backdrop Imperia",
  description: "Manage your Backdrop Imperia orders, saved addresses, shortlist and privacy settings.",
  path: "/account",
  imageKey: staticPreviewKey("home"),
  imageAlt: "Backdrop Imperia customer account",
  noIndex: true,
  absoluteTitle: true,
});

export default function AccountPage() {
  return (
    <section className="py-12 lg:py-16">
      <Container>
        <AccountDashboard />
      </Container>
    </section>
  );
}
