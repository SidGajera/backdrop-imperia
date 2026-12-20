"use client";

import { useRouter } from "next/navigation";
import { Search, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { trackMarketingEvent } from "@/lib/analytics";
import type { ProductSort } from "@/lib/api-client";

export type ActiveChip = {
  id: string;
  label: string;
  href: string;
};

type ShopSearchBoxProps = {
  initialQuery: string;
  selectedOccasions: string[];
  selectedStyles: string[];
  selectedSizes: string[];
  selectedPrice: string;
  currentSort: ProductSort;
  currentCollection?: string;
};

export function ShopSearchBox({
  initialQuery,
  selectedOccasions,
  selectedStyles,
  selectedSizes,
  selectedPrice,
  currentSort,
  currentCollection,
}: ShopSearchBoxProps) {
  const router = useRouter();
  const [query, setQuery] = useState(initialQuery);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    const trimmed = query.trim();
    if (trimmed) {
      params.set("q", trimmed);
      void trackMarketingEvent("search", { search_term: trimmed });
    }
    if (currentCollection) params.set("collection", currentCollection);
    if (currentSort !== "featured") params.set("sort", currentSort);
    if (selectedPrice && selectedPrice !== "any") params.set("price", selectedPrice);
    for (const v of selectedOccasions) params.append("occasion", v);
    for (const v of selectedStyles) params.append("style", v);
    for (const v of selectedSizes) params.append("size", v);
    const qs = params.toString();
    router.push(`/shop${qs ? `?${qs}` : ""}`);
  }

  return (
    <form
      onSubmit={handleSubmit}
      role="search"
      aria-label="Search backdrops"
      className="relative w-full max-w-[440px]"
    >
      <label htmlFor="shop-search-input" className="sr-only">
        Search backdrops
      </label>
      <Search
        className="pointer-events-none absolute top-1/2 left-4 h-[18px] w-[18px] -translate-y-1/2 text-muted"
        strokeWidth={1.6}
        aria-hidden="true"
      />
      <input
        id="shop-search-input"
        type="search"
        name="q"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Search jungle, castle, boho, maternity..."
        className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory pr-4 pl-11 font-body text-[15px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
      />
    </form>
  );
}

type ShopToolbarProps = {
  showingText: string;
  sort: ProductSort;
  chips: ActiveChip[];
  currentQuery: string;
  selectedOccasions: string[];
  selectedStyles: string[];
  selectedSizes: string[];
  selectedPrice: string;
  currentCollection?: string;
};

const SORT_OPTIONS: Array<{ value: ProductSort; label: string }> = [
  { value: "featured", label: "Featured" },
  { value: "newest", label: "Newest" },
  { value: "price_asc", label: "Price: low to high" },
  { value: "price_desc", label: "Price: high to low" },
  { value: "name_asc", label: "Name: A to Z" },
];

export function ShopToolbar({
  showingText,
  sort,
  chips,
  currentQuery,
  selectedOccasions,
  selectedStyles,
  selectedSizes,
  selectedPrice,
  currentCollection,
}: ShopToolbarProps) {
  const router = useRouter();

  function handleSortChange(nextSort: string) {
    const params = new URLSearchParams();
    if (currentQuery) params.set("q", currentQuery);
    if (currentCollection) params.set("collection", currentCollection);
    if (nextSort !== "featured") params.set("sort", nextSort);
    if (selectedPrice && selectedPrice !== "any") params.set("price", selectedPrice);
    for (const v of selectedOccasions) params.append("occasion", v);
    for (const v of selectedStyles) params.append("style", v);
    for (const v of selectedSizes) params.append("size", v);
    const qs = params.toString();
    router.push(`/shop${qs ? `?${qs}` : ""}`);
  }

  return (
    <div className="mb-7 space-y-4">
      <div className="flex flex-col gap-3 border-t border-rule pt-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="font-body text-[14px] text-muted">{showingText}</p>
        <div className="flex items-center gap-3">
          <label
            htmlFor="shop-sort-select"
            className="font-body text-[13.5px] text-muted"
          >
            Sort by
          </label>
          <select
            id="shop-sort-select"
            value={sort}
            onChange={(event) => handleSortChange(event.target.value)}
            className="min-h-[44px] rounded-[2px] border border-ink bg-ivory px-3 pr-8 font-body text-[14px] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            {SORT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {chips.length > 0 ? (
        <div
          aria-label="Active filters"
          className="flex flex-wrap items-center gap-2"
        >
          {chips.map((chip) => (
            <button
              key={chip.id}
              type="button"
              onClick={() => router.push(chip.href)}
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-[2px] border border-rule bg-linen px-3 font-body text-[13px] text-ink transition-colors hover:border-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
            >
              <span>{chip.label}</span>
              <X className="h-3.5 w-3.5" strokeWidth={1.8} aria-hidden="true" />
              <span className="sr-only">Remove filter</span>
            </button>
          ))}
          <button
            type="button"
            onClick={() => router.push("/shop")}
            className="min-h-[36px] px-2 font-body text-[13px] text-muted underline underline-offset-4 hover:text-ink"
          >
            Clear all
          </button>
        </div>
      ) : null}
    </div>
  );
}
