"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { MediaImage } from "@/components/ui/media-image";
import { formatInrFromPaise } from "@/lib/api-client";

const STORAGE_KEY = "bi_recently_viewed_v1";
const MAX_ITEMS = 6;

export type RecentlyViewedItem = {
  slug: string;
  name: string;
  startingPricePaise: number;
  thumbKey: string | null;
};

function readStored(): RecentlyViewedItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is RecentlyViewedItem =>
        Boolean(item) &&
        typeof (item as RecentlyViewedItem).slug === "string" &&
        typeof (item as RecentlyViewedItem).name === "string",
    );
  } catch {
    return [];
  }
}

export function RecordRecentlyViewed({ item }: { item: RecentlyViewedItem }) {
  useEffect(() => {
    try {
      const existing = readStored().filter((entry) => entry.slug !== item.slug);
      const next = [item, ...existing].slice(0, MAX_ITEMS);
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota or private mode restrictions.
    }
  }, [item]);

  return null;
}

export function RecentlyViewedStrip({ excludeSlug }: { excludeSlug?: string }) {
  const [items, setItems] = useState<RecentlyViewedItem[]>([]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      const list = readStored().filter((entry) => entry.slug !== excludeSlug);
      setItems(list);
    }, 0);
    return () => window.clearTimeout(id);
  }, [excludeSlug]);

  if (items.length === 0) return null;

  return (
    <section
      aria-label="Recently viewed backdrops"
      className="mt-14 border-t border-rule pt-10"
    >
      <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ink sm:text-[38px]">
        Recently viewed
      </h2>
      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {items.map((item) => (
          <Link
            key={item.slug}
            href={`/product/${item.slug}`}
            className="group block focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
          >
            <div className="relative aspect-[4/5] overflow-hidden rounded-[2px] border border-rule bg-placeholder">
              {item.thumbKey ? (
                <MediaImage
                  objectKey={item.thumbKey}
                  variant="thumb"
                  alt={item.name}
                  fill
                  sizes="(max-width: 640px) 45vw, 180px"
                  className="object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                />
              ) : null}
            </div>
            <p className="mt-2 truncate font-display text-[18px] text-ink group-hover:text-gold-text">
              {item.name}
            </p>
            <p className="font-body text-[12.5px] text-muted">
              From {formatInrFromPaise(item.startingPricePaise)}
            </p>
          </Link>
        ))}
      </div>
    </section>
  );
}
