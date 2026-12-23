"use client";

import { Heart } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ProductCardActions } from "@/components/shop/product-card-actions";
import { MediaImage } from "@/components/ui/media-image";
import { formatInrFromPaise } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { readFavourites, type FavouriteItem } from "@/lib/favourites";

const STORAGE_KEY = "bi_recently_viewed_v1";
const MAX_ITEMS = 6;

export type RecentlyViewedItem = {
  productId?: number;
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
  const [recentItems, setRecentItems] = useState<RecentlyViewedItem[]>([]);
  const [favItems, setFavItems] = useState<FavouriteItem[]>([]);
  const [tab, setTab] = useState<"recent" | "favourites">("recent");

  useEffect(() => {
    const syncAll = () => {
      setRecentItems(readStored().filter((entry) => entry.slug !== excludeSlug));
      setFavItems(readFavourites());
    };
    const timer = window.setTimeout(syncAll, 0);
    window.addEventListener("bi-favourites-updated", syncAll);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("bi-favourites-updated", syncAll);
    };
  }, [excludeSlug]);

  if (recentItems.length === 0 && favItems.length === 0) return null;

  const activeTab =
    tab === "recent" && recentItems.length === 0 && favItems.length > 0
      ? "favourites"
      : tab;
  const visibleItems = activeTab === "favourites" ? favItems : recentItems;

  return (
    <section
      aria-label="Recently viewed and favourite backdrops"
      className="mt-14 border-t border-rule pt-10"
    >
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div
          role="tablist"
          aria-label="Browse your lists"
          className="flex flex-wrap items-center gap-2"
        >
          <button
            type="button"
            role="tab"
            id="strip-tab-recent"
            aria-selected={activeTab === "recent"}
            aria-controls="strip-panel-items"
            onClick={() => setTab("recent")}
            className={cn(
              "inline-flex min-h-[44px] items-center rounded-full border px-5 font-body text-[14px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
              activeTab === "recent"
                ? "border-ink bg-ink text-ivory"
                : "border-rule bg-ivory text-ink hover:border-ink",
            )}
          >
            Recently viewed ({recentItems.length})
          </button>

          <button
            type="button"
            role="tab"
            id="strip-tab-favourites"
            aria-selected={activeTab === "favourites"}
            aria-controls="strip-panel-items"
            onClick={() => setTab("favourites")}
            className={cn(
              "inline-flex min-h-[44px] items-center gap-1.5 rounded-full border px-5 font-body text-[14px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
              activeTab === "favourites"
                ? "border-ink bg-ink text-ivory"
                : "border-rule bg-ivory text-ink hover:border-ink",
            )}
          >
            <Heart
              className="h-4 w-4"
              fill={favItems.length > 0 ? "currentColor" : "none"}
              strokeWidth={1.7}
              aria-hidden="true"
            />
            <span>Favourites ({favItems.length})</span>
          </button>
        </div>
      </div>

      <div id="strip-panel-items" role="tabpanel" className="mt-6">
        {visibleItems.length > 0 ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {visibleItems.map((item) => (
              <article key={item.slug} className="group block">
                <Link
                  href={`/product/${item.slug}`}
                  className="block focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
                >
                  <div className="relative aspect-[4/5] overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                    {item.thumbKey ? (
                      <MediaImage
                        objectKey={item.thumbKey}
                        variant="thumb"
                        alt={item.name}
                        fill
                        sizes="(max-width: 640px) 45vw, 240px"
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
                <ProductCardActions
                  productId={item.productId}
                  productSlug={item.slug}
                  productName={item.name}
                  startingPricePaise={item.startingPricePaise}
                  thumbKey={item.thumbKey}
                />
              </article>
            ))}
          </div>
        ) : (
          <div className="rounded-[2px] border border-dashed border-rule bg-ivory p-8 text-center">
            <p className="font-body text-[14.5px] text-muted">
              {activeTab === "favourites"
                ? "Tap the heart icon on any backdrop to save it to your favourites."
                : "Backdrops you open appear here automatically."}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
