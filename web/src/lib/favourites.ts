export type FavouriteItem = {
  productId?: number;
  slug: string;
  name: string;
  startingPricePaise: number;
  thumbKey: string | null;
};

const STORAGE_KEY = "bi_favourites_v1";
const MAX_ITEMS = 24;

export function readFavourites(): FavouriteItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is FavouriteItem =>
        Boolean(item) &&
        typeof (item as FavouriteItem).slug === "string" &&
        typeof (item as FavouriteItem).name === "string",
    );
  } catch {
    return [];
  }
}

export function isFavourite(slug: string): boolean {
  return readFavourites().some((entry) => entry.slug === slug);
}

export function toggleFavourite(item: FavouriteItem): {
  saved: boolean;
  items: FavouriteItem[];
} {
  if (typeof window === "undefined") {
    return { saved: false, items: [] };
  }
  const existing = readFavourites();
  const exists = existing.some((entry) => entry.slug === item.slug);
  const next = exists
    ? existing.filter((entry) => entry.slug !== item.slug)
    : [item, ...existing].slice(0, MAX_ITEMS);
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    window.dispatchEvent(
      new CustomEvent("bi-favourites-updated", { detail: { count: next.length } }),
    );
  } catch {
    // Ignore quota or private-mode restrictions.
  }
  return { saved: !exists, items: next };
}
