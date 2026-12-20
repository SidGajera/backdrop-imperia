"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import type { CatalogFacets } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { PRICE_OPTIONS } from "@/lib/shop-constants";

type ShopFiltersProps = {
  facets: CatalogFacets;
  selectedOccasions: string[];
  selectedStyles: string[];
  selectedSizes: string[];
  selectedPrice: string;
  currentQuery: string;
  currentSort: string;
  currentCollection?: string;
  hasActiveFilters: boolean;
};

function normalizeSizeParam(label: string): string {
  return label.toLowerCase().replace("ft", "").replace(/\s+/g, "").trim();
}

export function ShopFilters({
  facets,
  selectedOccasions,
  selectedStyles,
  selectedSizes,
  selectedPrice,
  currentQuery,
  currentSort,
  currentCollection,
  hasActiveFilters,
}: ShopFiltersProps) {
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  function buildUrl(overrides: {
    occasions?: string[];
    styles?: string[];
    sizes?: string[];
    price?: string;
  }): string {
    const params = new URLSearchParams();
    if (currentQuery) params.set("q", currentQuery);
    if (currentCollection) params.set("collection", currentCollection);
    if (currentSort && currentSort !== "featured") params.set("sort", currentSort);
    const price = overrides.price ?? selectedPrice;
    if (price && price !== "any") params.set("price", price);
    for (const v of overrides.occasions ?? selectedOccasions) params.append("occasion", v);
    for (const v of overrides.styles ?? selectedStyles) params.append("style", v);
    for (const v of overrides.sizes ?? selectedSizes) params.append("size", v);
    const qs = params.toString();
    return `/shop${qs ? `?${qs}` : ""}`;
  }

  function toggleMultiValue(key: "occasion" | "style" | "size", value: string) {
    if (key === "occasion") {
      const next = selectedOccasions.includes(value)
        ? selectedOccasions.filter((v) => v !== value)
        : [...selectedOccasions, value];
      router.push(buildUrl({ occasions: next }));
    } else if (key === "style") {
      const next = selectedStyles.includes(value)
        ? selectedStyles.filter((v) => v !== value)
        : [...selectedStyles, value];
      router.push(buildUrl({ styles: next }));
    } else {
      const next = selectedSizes.includes(value)
        ? selectedSizes.filter((v) => v !== value)
        : [...selectedSizes, value];
      router.push(buildUrl({ sizes: next }));
    }
  }

  function setPriceKey(key: string) {
    router.push(buildUrl({ price: key }));
  }

  function clearAll() {
    router.push("/shop");
    setMobileOpen(false);
  }

  const filterBody = (
    <div className="space-y-7">
      <div className="flex items-center justify-between border-b border-rule pb-3">
        <h2 className="font-display text-[24px] font-medium leading-none text-ink">
          Filters
        </h2>
        {hasActiveFilters ? (
          <button
            type="button"
            onClick={clearAll}
            className="min-h-[44px] font-body text-[13px] text-muted underline underline-offset-4 transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            Clear all
          </button>
        ) : (
          <span className="font-body text-[13px] text-muted">Clear all</span>
        )}
      </div>

      <fieldset>
        <legend className="font-body text-[11.5px] font-semibold uppercase tracking-[1.5px] text-ink">
          Occasion
        </legend>
        <div className="mt-3 space-y-1">
          {facets.occasions.map((opt) => {
            const checked = selectedOccasions.includes(opt.value);
            return (
              <label
                key={opt.value}
                className="flex min-h-[38px] cursor-pointer items-center justify-between gap-2 font-body text-[14px] text-ink transition-colors hover:text-gold-text"
              >
                <span className="flex items-center gap-2.5">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleMultiValue("occasion", opt.value)}
                    className="h-4 w-4 rounded-[2px] border border-ink accent-ink"
                  />
                  <span>{opt.label}</span>
                </span>
                <span className="text-[12.5px] text-muted">{opt.count}</span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <fieldset className="border-t border-rule pt-6">
        <legend className="font-body text-[11.5px] font-semibold uppercase tracking-[1.5px] text-ink">
          Style
        </legend>
        <div className="mt-3 space-y-1">
          {facets.styles.map((opt) => {
            const checked = selectedStyles.includes(opt.value);
            return (
              <label
                key={opt.value}
                className="flex min-h-[38px] cursor-pointer items-center justify-between gap-2 font-body text-[14px] text-ink transition-colors hover:text-gold-text"
              >
                <span className="flex items-center gap-2.5">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleMultiValue("style", opt.value)}
                    className="h-4 w-4 rounded-[2px] border border-ink accent-ink"
                  />
                  <span>{opt.label}</span>
                </span>
                <span className="text-[12.5px] text-muted">{opt.count}</span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <fieldset className="border-t border-rule pt-6">
        <legend className="font-body text-[11.5px] font-semibold uppercase tracking-[1.5px] text-ink">
          Price
        </legend>
        <div className="mt-3 space-y-1">
          {PRICE_OPTIONS.map((opt) => {
            const checked = selectedPrice === opt.key;
            return (
              <label
                key={opt.key}
                className="flex min-h-[38px] cursor-pointer items-center gap-2.5 font-body text-[14px] text-ink transition-colors hover:text-gold-text"
              >
                <input
                  type="radio"
                  name="price"
                  checked={checked}
                  onChange={() => setPriceKey(opt.key)}
                  className="h-4 w-4 border border-ink accent-ink"
                />
                <span>{opt.label}</span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <fieldset className="border-t border-rule pt-6">
        <legend className="font-body text-[11.5px] font-semibold uppercase tracking-[1.5px] text-ink">
          Size
        </legend>
        <div className="mt-3 flex flex-wrap gap-2">
          {facets.sizes.map((opt) => {
            const paramValue = normalizeSizeParam(opt.value);
            const active = selectedSizes.includes(paramValue);
            return (
              <button
                key={opt.value}
                type="button"
                aria-pressed={active}
                onClick={() => toggleMultiValue("size", paramValue)}
                className={cn(
                  "min-h-[44px] rounded-[2px] border px-3 font-body text-[13px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                  active
                    ? "border-ink bg-ink text-ivory"
                    : "border-ink bg-ivory text-ink hover:bg-linen",
                )}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </fieldset>

      <div className="pt-2">
        <Link
          href="/custom"
          className={buttonClasses({
            variant: "primary",
            size: "md",
            fullWidth: true,
            className: "text-[14px]",
          })}
        >
          Need a custom size?
        </Link>
      </div>
    </div>
  );

  return (
    <>
      <div className="mb-6 lg:hidden">
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          className={buttonClasses({
            variant: "outline",
            size: "compact",
            fullWidth: true,
            className: "justify-between px-4",
          })}
        >
          <span className="inline-flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
            <span>Filters</span>
          </span>
          {mobileOpen ? (
            <X className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
          ) : (
            <span className="text-[12.5px] text-muted">
              {hasActiveFilters ? "Active" : "Show"}
            </span>
          )}
        </button>
        {mobileOpen ? (
          <div className="mt-4 rounded-[2px] border border-rule bg-ivory p-5">
            {filterBody}
          </div>
        ) : null}
      </div>

      <aside className="hidden lg:block">{filterBody}</aside>
    </>
  );
}
