import { siteConfig } from "@/lib/site-config";

export type PolicySection = {
  id: string;
  title: string;
  bullets: string[];
};

export const POLICIES_CONTENT: PolicySection[] = [
  {
    id: "shipping",
    title: "Shipping and returns",
    bullets: [
      `Delivery time: ${siteConfig.business.deliveryDaysByCity}`,
      `Delivery charges: ${siteConfig.policies.shippingCharges}`,
      `Damaged or wrong print: ${siteConfig.policies.replacementPolicy}`,
      `Returns and refunds: ${siteConfig.policies.returnsAndRefunds}`,
      `Custom prints: ${siteConfig.policies.madeToOrderTerms}`,
    ],
  },
  {
    id: "privacy",
    title: "Privacy",
    bullets: [
      "What we collect: name, phone, address and order details needed to print, deliver and support your order.",
      "Why we collect it: to confirm size and delivery date, issue GST invoices, ship your order and answer enquiries.",
      `We do not sell your data. ${siteConfig.policies.dataPolicy}`,
      `India DPDP Act rights: request access, correction or deletion of your personal data by emailing ${siteConfig.contact.email}.`,
      "Cookies and analytics: marketing tags stay blocked until you opt in via the consent banner.",
    ],
  },
  {
    id: "terms",
    title: "Terms of sale",
    bullets: [
      "Orders are confirmed after we agree size, print preview and delivery date.",
      `Prices are in Indian rupees (INR). ${siteConfig.business.taxTerms}`,
      `Payment: ${siteConfig.business.paymentTerms}`,
      `Governing law: ${siteConfig.policies.jurisdiction}`,
    ],
  },
];

export const POLICIES_FOOTER_NOTE = "Have these reviewed by a lawyer before launch.";

function parseLines(raw: string | undefined): string[] {
  if (!raw) return [];
  return raw
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*[-*•]\s*/, "").trim())
    .filter(Boolean);
}

export function resolvePoliciesFromSettings(settings: Record<string, string>): {
  sections: PolicySection[];
  footerNote: string;
} {
  const shippingBullets = parseLines(settings.policy_shipping_body);
  const privacyBullets = parseLines(settings.policy_privacy_body);
  const termsBullets = parseLines(settings.policy_terms_body);

  const fallbackShipping: PolicySection = POLICIES_CONTENT[0] ?? {
    id: "shipping",
    title: "Shipping and returns",
    bullets: [],
  };
  const fallbackPrivacy: PolicySection = POLICIES_CONTENT[1] ?? {
    id: "privacy",
    title: "Privacy",
    bullets: [],
  };
  const fallbackTerms: PolicySection = POLICIES_CONTENT[2] ?? {
    id: "terms",
    title: "Terms of sale",
    bullets: [],
  };

  const sections: PolicySection[] = [
    {
      id: "shipping",
      title: settings.policy_shipping_title?.trim() || fallbackShipping.title,
      bullets: shippingBullets.length > 0 ? shippingBullets : fallbackShipping.bullets,
    },
    {
      id: "privacy",
      title: settings.policy_privacy_title?.trim() || fallbackPrivacy.title,
      bullets: privacyBullets.length > 0 ? privacyBullets : fallbackPrivacy.bullets,
    },
    {
      id: "terms",
      title: settings.policy_terms_title?.trim() || fallbackTerms.title,
      bullets: termsBullets.length > 0 ? termsBullets : fallbackTerms.bullets,
    },
  ];

  return {
    sections,
    footerNote: settings.policy_footer_note?.trim() || POLICIES_FOOTER_NOTE,
  };
}
