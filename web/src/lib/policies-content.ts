import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export type PolicySection = {
  id: string;
  title: string;
  bullets: string[];
};

function makeBullet(prefix: string, raw: string | null | undefined): string | null {
  const clean = cleanPublicValue(raw);
  if (!clean) return null;
  return prefix ? `${prefix}${clean}` : clean;
}

export const POLICIES_CONTENT: PolicySection[] = [
  {
    id: "shipping",
    title: "Shipping and returns",
    bullets: [
      makeBullet("Delivery time: ", siteConfig.business.deliveryDaysByCity) ??
        "Delivery time: Printed to order in Surat and dispatched by courier.",
      makeBullet("Delivery charges: ", siteConfig.policies.shippingCharges) ??
        "Delivery charges: Shown clearly at checkout before payment.",
      makeBullet("Damaged or wrong print: ", siteConfig.policies.replacementPolicy) ??
        "Damaged or wrong print: Contact us on WhatsApp with photos for review.",
      makeBullet("Returns and refunds: ", siteConfig.policies.returnsAndRefunds),
      makeBullet("Custom prints: ", siteConfig.policies.madeToOrderTerms),
    ].filter((x): x is string => Boolean(x)),
  },
  {
    id: "privacy",
    title: "Privacy",
    bullets: [
      "What we collect: name, phone, address and order details needed to print, deliver and support your order.",
      "Why we collect it: to confirm size and delivery date, issue GST invoices, ship your order and answer enquiries.",
      makeBullet("We do not sell your data. ", siteConfig.policies.dataPolicy) ??
        "We do not sell your personal data.",
      cleanPublicValue(siteConfig.contact.email)
        ? `India DPDP Act rights: request access, correction or deletion of your personal data by emailing ${cleanPublicValue(siteConfig.contact.email)}.`
        : "India DPDP Act rights: request access, correction or deletion of your personal data from your account page or on WhatsApp.",
      "Cookies and analytics: marketing tags stay blocked until you opt in via the consent banner.",
    ],
  },
  {
    id: "terms",
    title: "Terms of sale",
    bullets: [
      "Orders are confirmed after we agree size, print preview and delivery date.",
      makeBullet("Prices are in Indian rupees (INR). ", siteConfig.business.taxTerms) ??
        "Prices are in Indian rupees (INR).",
      makeBullet("Payment: ", siteConfig.business.paymentTerms),
      makeBullet("Governing law: ", siteConfig.policies.jurisdiction),
    ].filter((x): x is string => Boolean(x)),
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
