import { publicEnv } from "@/lib/env";

export const siteConfig = {
  brand: {
    name: "Backdrop Imperia",
    tagline: "Designed for every frame",
    description:
      "Premium washable photography backdrops, printed to order in Surat for newborn, birthday and maternity shoots.",
    shortDescription:
      "Washable, wrinkle resistant fabric backdrops for newborn, birthday and maternity shoots.",
    city: "Surat",
    state: "Gujarat",
    country: "India",
    locale: "en_IN",
    hreflang: "en-IN",
    url: publicEnv.NEXT_PUBLIC_SITE_URL,
    mediaCdnUrl: publicEnv.NEXT_PUBLIC_MEDIA_BASE_URL,
    startingPriceInr: 1299,
    startingPriceLabel: "Rs. 1,299",
    startingPriceFormatted: "From \u20B91,299",
    yearsInBusiness: "15+",
    deliveriesMade: "50,000+",
    studiosSupplied: "2,500+",
  },

  contact: {
    whatsappNumber: "+91 98185 35326",
    whatsappDigits: "919818535326",
    phone: "+91 98185 35326",
    email: "[YOUR EMAIL]",
    addressLine: "[YOUR ADDRESS]",
    fullAddress: "[YOUR ADDRESS], Surat, Gujarat",
    hours: "[YOUR HOURS]",
    replyTime: "[YOUR REPLY TIME]",
  },

  business: {
    gstin: "[YOUR GSTIN]",
    deliveryChargeLabel: "[YOUR DELIVERY CHARGE]",
    deliveryDaysByCity: "[YOUR DAYS BY CITY]",
    productionTime: "[YOUR PRODUCTION TIME]",
    repeatOrderTime: "[YOUR REPEAT TIME]",
    paymentMethods: "[YOUR PAYMENT METHODS]",
    paymentGateway: "[YOUR PAYMENT GATEWAY]",
    paymentTerms: "[YOUR PAYMENT TERMS]",
    taxTerms: "[YOUR TAX TERMS]",
    fabricAndPrintShort: "[YOUR FABRIC AND PRINT IN ONE LINE]",
    gsmAndPrintType: "[YOUR GSM AND PRINT TYPE]",
    washSteps: "[YOUR WASH STEPS]",
    bundleTerms: "[YOUR BUNDLE TERMS]",
    studioSets: {
      starterPrice: "[YOUR PRICE]",
      starterSaving: "[YOUR %]",
      workingPrice: "[YOUR PRICE]",
      workingSaving: "[YOUR %]",
      fullFloorPrice: "[YOUR PRICE]",
      fullFloorSaving: "[YOUR %]",
    },
  },

  policies: {
    shortReturnPolicy:
      "[YOUR RETURN AND REPLACEMENT POLICY, IN TWO PLAIN SENTENCES.]",
    productReturnSummary: "[YOUR POLICY]",
    replacementPolicy: "[YOUR REPLACEMENT POLICY]",
    returnsAndRefunds: "[YOUR TERMS AND TIMELINE]",
    madeToOrderTerms: "[YOUR TERMS FOR MADE-TO-ORDER ITEMS]",
    shippingCharges: "[YOUR CHARGES]",
    dataPolicy: "[YOUR DATA POLICY]",
    jurisdiction: "[YOUR JURISDICTION]",
  },

  story: {
    placeholderBody:
      "[WRITE YOUR TRUE STORY HERE: why you started, who you print for, and what you got tired of seeing in other backdrops. Two honest short paragraphs beat a long polished one.]",
  },

  navigation: {
    main: [
      { label: "Shop", href: "/shop" },
      { label: "For studios", href: "/studios" },
      { label: "Custom size", href: "/custom" },
      { label: "Our story", href: "/about" },
      { label: "Contact", href: "/contact" },
    ],
    footer: {
      shop: [
        { label: "All backdrops", href: "/shop" },
        { label: "Newborn", href: "/collections/newborn" },
        { label: "Birthday", href: "/collections/birthday" },
        { label: "Maternity", href: "/collections/maternity" },
      ],
      company: [
        { label: "For studios", href: "/studios" },
        { label: "Custom size", href: "/custom" },
        { label: "Our story", href: "/about" },
        { label: "Your bag", href: "/cart" },
      ],
      help: [
        { label: "FAQ", href: "/faq" },
        { label: "Shipping and returns", href: "/policies#shipping" },
        { label: "Privacy", href: "/policies#privacy" },
        { label: "Terms", href: "/policies#terms" },
      ],
    },
  },

  announcement: {
    left: "Printed to order in Surat",
    rightPrefix: "Custom sizes and urgent shoots: WhatsApp ",
    mobile: "Custom sizes and urgent shoots on WhatsApp",
  },
} as const;

export function whatsappLink(message?: string): string {
  const digits = siteConfig.contact.whatsappDigits.replace(/\D/g, "");
  const root = publicEnv.NEXT_PUBLIC_WHATSAPP_BASE_URL.replace(/\/+$/, "");
  const base = digits ? `${root}/${digits}` : `${root}/`;
  if (!message) return base;
  return `${base}?text=${encodeURIComponent(message)}`;
}

/**
 * Returns true if a config value is blank or contains an unfilled placeholder
 * such as "[YOUR ...]" or "[WRITE YOUR ...]".
 */
export function isPlaceholderValue(value: string | null | undefined): boolean {
  if (!value) return true;
  const trimmed = value.trim();
  if (!trimmed) return true;
  return (
    /^\[YOUR\b/i.test(trimmed) ||
    /^\[WRITE YOUR\b/i.test(trimmed) ||
    trimmed.includes("[YOUR ") ||
    trimmed.includes("[WRITE YOUR ")
  );
}

/**
 * Returns the trimmed value when real, or null for empty / "[YOUR ...]" placeholders.
 * Customers must never see a placeholder string in rendered UI.
 */
export function cleanPublicValue(value: string | null | undefined): string | null {
  if (isPlaceholderValue(value)) return null;
  return (value ?? "").trim();
}

export function buildWhatsAppUrl(message?: string): string {
  return whatsappLink(message);
}
