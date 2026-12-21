import type { Metadata, Viewport } from "next";
import { Cormorant_Garamond, Hanken_Grotesk } from "next/font/google";
import { headers } from "next/headers";
import { AnnouncementBar } from "@/components/layout/announcement-bar";
import { Footer } from "@/components/layout/footer";
import { Header } from "@/components/layout/header";
import { HideOnAdmin } from "@/components/layout/hide-on-admin";
import { AnalyticsProvider } from "@/components/marketing/analytics-provider";
import { ConsentBanner } from "@/components/marketing/consent-banner";
import { JsonLd } from "@/components/seo/json-ld";
import { NavigationProgress } from "@/components/ui/navigation-progress";
import { FirstOrderPopup } from "@/components/ui/first-order-popup";
import { OfflineBanner } from "@/components/ui/offline-banner";
import { getCmsBundle } from "@/lib/api-client";
import {
  buildLocalBusinessJsonLd,
  buildOrganizationJsonLd,
  buildWebsiteSearchJsonLd,
  staticPreviewKey,
} from "@/lib/seo";
import { siteConfig } from "@/lib/site-config";
import { mediaUrl } from "@/lib/urls";
import "@/styles/globals.css";

const cormorant = Cormorant_Garamond({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
  display: "swap",
  variable: "--font-cormorant",
});

const hanken = Hanken_Grotesk({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
  variable: "--font-hanken",
});

export const viewport: Viewport = {
  themeColor: "#12241D",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export const metadata: Metadata = {
  metadataBase: new URL(siteConfig.brand.url),
  title: {
    default: `${siteConfig.brand.name} | Washable Photography Backdrops, Printed in Surat`,
    template: `%s | ${siteConfig.brand.name}`,
  },
  description: siteConfig.brand.description,
  alternates: {
    canonical: "/",
    languages: {
      "en-IN": "/",
    },
  },
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/brand/icon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/brand/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/brand/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: [
      { url: "/brand/icon-180.png", sizes: "180x180", type: "image/png" },
    ],
  },
  openGraph: {
    type: "website",
    locale: siteConfig.brand.locale,
    siteName: siteConfig.brand.name,
    title: `${siteConfig.brand.name} | Washable Photography Backdrops`,
    description: siteConfig.brand.description,
    url: "/",
    images: [
      {
        url: mediaUrl(staticPreviewKey("home")),
        width: 1200,
        height: 630,
        type: "image/jpeg",
        alt: `${siteConfig.brand.name} | ${siteConfig.brand.tagline}`,
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: `${siteConfig.brand.name} | Washable Photography Backdrops`,
    description: siteConfig.brand.description,
    images: [
      {
        url: mediaUrl(staticPreviewKey("home")),
        alt: `${siteConfig.brand.name} | ${siteConfig.brand.tagline}`,
      },
    ],
  },
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Reading request headers ensures Next.js renders every route dynamically
  // with the per-request CSP nonce stamped on hydration scripts.
  await headers();
  const cms = await getCmsBundle({ next: { revalidate: 30 } });
  const headerMenu = cms?.menus?.header_main;
  const footerShop = cms?.menus?.footer_shop;
  const footerCompany = cms?.menus?.footer_company;
  const footerHelp = cms?.menus?.footer_help;
  return (
    <html
      lang={siteConfig.brand.hreflang}
      className={`${cormorant.variable} ${hanken.variable}`}
    >
      <body className="flex min-h-dvh flex-col bg-ivory font-body text-ink">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-[2px] focus:bg-ink focus:px-4 focus:py-3 focus:text-sm focus:font-medium focus:text-ivory focus:outline-2 focus:outline-offset-2 focus:outline-gold-light"
        >
          Skip to main content
        </a>
        <JsonLd
          data={[
            buildOrganizationJsonLd(),
            buildLocalBusinessJsonLd(),
            buildWebsiteSearchJsonLd(),
          ]}
        />
        <NavigationProgress />
        <OfflineBanner />
        <HideOnAdmin>
          <AnnouncementBar />
          <Header menuItems={headerMenu} />
        </HideOnAdmin>
        <main id="main-content" className="flex-1">
          {children}
        </main>
        <HideOnAdmin>
          <Footer
            shopLinks={footerShop}
            companyLinks={footerCompany}
            helpLinks={footerHelp}
          />
          <FirstOrderPopup />
          <AnalyticsProvider />
          <ConsentBanner />
        </HideOnAdmin>
      </body>
    </html>
  );
}
