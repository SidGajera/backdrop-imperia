"use client";

import { useEffect, useState } from "react";
import { Container } from "@/components/ui/container";
import { getPublicSiteSettings } from "@/lib/api-client";
import { buildWhatsAppUrl, siteConfig } from "@/lib/site-config";

type PromoItem = {
  text: string;
  ends_at?: string;
};

function parseValidPromos(raw: string | undefined): string[] {
  if (!raw || !raw.trim()) return [];
  try {
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    const todayIso = new Date().toISOString().slice(0, 10);
    return parsed
      .filter((entry): entry is PromoItem => Boolean(entry) && typeof (entry as PromoItem).text === "string")
      .filter((entry) => !entry.ends_at || entry.ends_at >= todayIso)
      .map((entry) => entry.text.trim())
      .filter(Boolean);
  } catch {
    return [];
  }
}

export function AnnouncementBar() {
  const [promos, setPromos] = useState<string[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);

  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I would like to ask about custom sizes or an urgent shoot.",
  );

  useEffect(() => {
    let cancelled = false;
    getPublicSiteSettings()
      .then((settings) => {
        if (cancelled) return;
        const valid = parseValidPromos(settings.promo_bar_items_json);
        if (valid.length > 0) {
          setPromos(valid);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (promos.length <= 1) return;
    const id = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % promos.length);
    }, 6000);
    return () => window.clearInterval(id);
  }, [promos.length]);

  const leftText = promos.length > 0 ? promos[activeIndex % promos.length] : siteConfig.announcement.left;

  return (
    <div className="bg-ink text-ivory">
      <Container className="flex min-h-[36px] items-center justify-center px-3 py-2 text-center text-[12px] font-medium leading-snug tracking-[0.02em] sm:px-6 sm:text-[12.5px] lg:justify-between">
        <p className="hidden lg:block">{leftText}</p>

        <a
          href={whatsappUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-[2px] text-ivory transition-colors hover:text-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
        >
          <span className="lg:hidden">
            {promos.length > 0 ? leftText : siteConfig.announcement.mobile}
          </span>
          <span className="hidden lg:inline">
            {siteConfig.announcement.rightPrefix}
            {siteConfig.contact.whatsappNumber}
          </span>
        </a>
      </Container>
    </div>
  );
}
