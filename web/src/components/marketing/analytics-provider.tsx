"use client";

import { useEffect } from "react";
import { captureAttributionFromUrl, hasMarketingConsent } from "@/lib/analytics";

function injectScript(id: string, src: string): void {
  if (document.getElementById(id)) return;
  const script = document.createElement("script");
  script.id = id;
  script.async = true;
  script.src = src;
  document.head.appendChild(script);
}

function loadConsentedTags(): void {
  const ga4Id = process.env.NEXT_PUBLIC_GA4_MEASUREMENT_ID?.trim();
  const adsId = process.env.NEXT_PUBLIC_GOOGLE_ADS_ID?.trim();
  const metaId = process.env.NEXT_PUBLIC_META_PIXEL_ID?.trim();
  const clarityId = process.env.NEXT_PUBLIC_CLARITY_ID?.trim();

  if (ga4Id || adsId) {
    const primary = ga4Id || adsId || "";
    injectScript("bi-gtag-js", `https://www.googletagmanager.com/gtag/js?id=${primary}`);
    window.dataLayer = window.dataLayer ?? [];
    window.gtag = function gtag(...args: unknown[]) {
      window.dataLayer?.push(args);
    };
    window.gtag("js", new Date());
    if (ga4Id) window.gtag("config", ga4Id, { anonymize_ip: true });
    if (adsId) window.gtag("config", adsId);
  }

  if (metaId && !document.getElementById("bi-meta-pixel")) {
    const fbqFn = function fbq(...args: unknown[]) {
      (fbqFn as unknown as { queue: unknown[] }).queue.push(args);
    } as unknown as {
      (...args: unknown[]): void;
      queue: unknown[];
      loaded: boolean;
      version: string;
    };
    fbqFn.queue = [];
    fbqFn.loaded = true;
    fbqFn.version = "2.0";
    window.fbq = fbqFn;
    injectScript("bi-meta-pixel", "https://connect.facebook.net/en_US/fbevents.js");
    window.fbq("init", metaId);
    window.fbq("track", "PageView");
  }

  if (clarityId && !document.getElementById("bi-clarity")) {
    window.clarity = function clarity(...args: unknown[]) {
      (window.clarity as unknown as { q: unknown[] }).q.push(args);
    };
    (window.clarity as unknown as { q: unknown[] }).q = [];
    injectScript("bi-clarity", `https://www.clarity.ms/tag/${clarityId}`);
  }
}

export function AnalyticsProvider() {
  useEffect(() => {
    captureAttributionFromUrl();

    if (hasMarketingConsent()) {
      loadConsentedTags();
    }

    function onConsentChange(event: Event) {
      const value = (event as CustomEvent<{ value?: string }>).detail?.value;
      if (value === "accepted") {
        loadConsentedTags();
      }
    }

    window.addEventListener("bi-consent-updated", onConsentChange);
    return () => window.removeEventListener("bi-consent-updated", onConsentChange);
  }, []);

  return null;
}
