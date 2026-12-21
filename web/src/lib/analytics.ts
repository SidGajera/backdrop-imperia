import { sendMarketingEvent } from "@/lib/api-client";

export const CONSENT_STORAGE_KEY = "bi_marketing_consent";
export const ATTRIBUTION_STORAGE_KEY = "bi_attribution";

export type ConsentValue = "accepted" | "rejected";

export type MarketingEventName =
  | "view_item"
  | "view_item_list"
  | "search"
  | "add_to_cart"
  | "begin_checkout"
  | "add_payment_info"
  | "purchase"
  | "generate_lead"
  | "whatsapp_click"
  | "hero_slide_view"
  | "hero_cta_click"
  | "hero_chip_click";

declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: (...args: unknown[]) => void;
    fbq?: (...args: unknown[]) => void;
    clarity?: (...args: unknown[]) => void;
  }
}

export function readConsent(): ConsentValue | null {
  if (typeof window === "undefined") return null;
  try {
    const val = window.localStorage.getItem(CONSENT_STORAGE_KEY);
    return val === "accepted" || val === "rejected" ? val : null;
  } catch {
    return null;
  }
}

export function hasMarketingConsent(): boolean {
  return readConsent() === "accepted";
}

export function saveConsent(value: ConsentValue): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(CONSENT_STORAGE_KEY, value);
  window.dispatchEvent(new CustomEvent("bi-consent-updated", { detail: { value } }));
}

export function captureAttributionFromUrl(): void {
  if (typeof window === "undefined") return;
  const params = new URLSearchParams(window.location.search);
  const keys = ["utm_source", "utm_medium", "utm_campaign", "fbclid", "gclid"] as const;
  const existingRaw = window.sessionStorage.getItem(ATTRIBUTION_STORAGE_KEY);
  const existing = existingRaw ? (JSON.parse(existingRaw) as Record<string, string>) : {};
  let changed = false;
  for (const key of keys) {
    const value = params.get(key);
    if (value) {
      existing[key] = value;
      changed = true;
    }
  }
  if (changed) {
    window.sessionStorage.setItem(ATTRIBUTION_STORAGE_KEY, JSON.stringify(existing));
  }
}

export function readAttribution(): Record<string, string> {
  if (typeof window === "undefined") return {};
  try {
    const raw = window.sessionStorage.getItem(ATTRIBUTION_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Record<string, string>) : {};
  } catch {
    return {};
  }
}

export function generateEventId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `evt-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

const META_NAME_MAP: Record<MarketingEventName, string> = {
  view_item: "ViewContent",
  view_item_list: "ViewCategory",
  search: "Search",
  add_to_cart: "AddToCart",
  begin_checkout: "InitiateCheckout",
  add_payment_info: "AddPaymentInfo",
  purchase: "Purchase",
  generate_lead: "Lead",
  whatsapp_click: "Contact",
  hero_slide_view: "ViewContent",
  hero_cta_click: "ViewContent",
  hero_chip_click: "ViewContent",
};

export async function trackMarketingEvent(
  eventName: MarketingEventName,
  params: Record<string, unknown> = {},
  explicitEventId?: string,
): Promise<{ dispatched: boolean; eventId: string }> {
  const eventId = explicitEventId ?? generateEventId();
  if (!hasMarketingConsent()) {
    return { dispatched: false, eventId };
  }

  if (typeof window.gtag === "function") {
    window.gtag("event", eventName, { ...params, event_id: eventId });
  }
  if (typeof window.fbq === "function") {
    window.fbq("track", META_NAME_MAP[eventName], params, { eventID: eventId });
  }

  try {
    await sendMarketingEvent({
      event_name: eventName,
      event_id: eventId,
      consent_granted: true,
      source_url: window.location.href,
      params,
    });
  } catch {
    // Non-blocking analytics send.
  }
  return { dispatched: true, eventId };
}
