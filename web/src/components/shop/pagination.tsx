import Link from "next/link";
import { cn } from "@/lib/cn";

type PaginationProps = {
  currentPage: number;
  totalPages: number;
  totalItems?: number;
  pageSize?: number;
  basePath?: string;
  baseQuery: Record<string, string | string[] | undefined>;
};

export function buildPageHref(
  baseQuery: Record<string, string | string[] | undefined>,
  page: number,
  basePath = "/shop",
): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(baseQuery)) {
    if (key === "page" || value === undefined) continue;
    if (Array.isArray(value)) {
      for (const entry of value) {
        if (entry) params.append(key, entry);
      }
    } else if (value) {
      params.set(key, value);
    }
  }
  if (page > 1) {
    params.set("page", String(page));
  }
  const qs = params.toString();
  return `${basePath}${qs ? `?${qs}` : ""}`;
}

/**
 * Windowed page list per PROMPT.md 1.17:
 * Always keeps total page buttons <= 9 (Previous/Next excluded):
 * [1, ellipsis?, ...window(current-2..current+2), ellipsis?, last]
 */
export function computePageWindow(
  currentPage: number,
  totalPages: number,
): Array<number | "ellipsis"> {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, i) => i + 1);
  }
  const items: Array<number | "ellipsis"> = [1];
  const windowStart = Math.max(2, currentPage - 2);
  const windowEnd = Math.min(totalPages - 1, currentPage + 2);

  if (windowStart > 2) {
    items.push("ellipsis");
  }
  for (let p = windowStart; p <= windowEnd; p += 1) {
    items.push(p);
  }
  if (windowEnd < totalPages - 1) {
    items.push("ellipsis");
  }
  items.push(totalPages);
  return items;
}

export function Pagination({
  currentPage,
  totalPages,
  totalItems,
  pageSize,
  basePath = "/shop",
  baseQuery,
}: PaginationProps) {
  if (totalPages <= 1) return null;

  const hasPrev = currentPage > 1;
  const hasNext = currentPage < totalPages;
  const tokens = computePageWindow(currentPage, totalPages);

  const showingLabel =
    typeof totalItems === "number" && typeof pageSize === "number" && totalItems > 0
      ? `Showing ${(currentPage - 1) * pageSize + 1} to ${Math.min(
          currentPage * pageSize,
          totalItems,
        )} of ${totalItems}`
      : null;

  return (
    <nav
      aria-label="Pagination"
      className="mt-12 flex flex-col items-center gap-4 border-t border-rule pt-8"
    >
      {showingLabel ? (
        <p className="font-body text-[13px] text-muted">{showingLabel}</p>
      ) : null}

      {/* Desktop windowed pagination (max 9 page buttons) */}
      <div className="hidden flex-wrap items-center justify-center gap-1.5 sm:flex">
        {hasPrev ? (
          <Link
            href={buildPageHref(baseQuery, currentPage - 1, basePath)}
            rel="prev"
            className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] text-ink transition-colors hover:border-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            Previous
          </Link>
        ) : (
          <span
            aria-disabled="true"
            className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule/70 bg-ivory px-4 font-body text-[14px] text-muted/60"
          >
            Previous
          </span>
        )}

        {tokens.map((tok, idx) =>
          tok === "ellipsis" ? (
            <span
              key={`ellipsis-${idx}`}
              aria-hidden="true"
              className="inline-flex min-h-[44px] min-w-[32px] items-center justify-center font-body text-[14px] text-muted"
            >
              …
            </span>
          ) : (
            <Link
              key={tok}
              href={buildPageHref(baseQuery, tok, basePath)}
              aria-current={tok === currentPage ? "page" : undefined}
              className={cn(
                "inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-[2px] border px-3 font-body text-[14px] tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                tok === currentPage
                  ? "border-ink bg-ink font-semibold text-ivory"
                  : "border-rule bg-ivory text-ink hover:border-ink",
              )}
            >
              {tok}
            </Link>
          ),
        )}

        {hasNext ? (
          <Link
            href={buildPageHref(baseQuery, currentPage + 1, basePath)}
            rel="next"
            className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] text-ink transition-colors hover:border-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            Next
          </Link>
        ) : (
          <span
            aria-disabled="true"
            className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule/70 bg-ivory px-4 font-body text-[14px] text-muted/60"
          >
            Next
          </span>
        )}
      </div>

      {/* Mobile compact pagination: Page N of M + Prev/Next + Load more */}
      <div className="flex w-full flex-col gap-3 sm:hidden">
        <div className="flex items-center justify-between gap-2">
          {hasPrev ? (
            <Link
              href={buildPageHref(baseQuery, currentPage - 1, basePath)}
              rel="prev"
              className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] font-medium text-ink"
            >
              Previous
            </Link>
          ) : (
            <span
              aria-disabled="true"
              className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-[2px] border border-rule/60 bg-ivory px-4 font-body text-[14px] text-muted/60"
            >
              Previous
            </span>
          )}

          <span className="shrink-0 px-2 font-body text-[13px] font-medium text-ink">
            Page {currentPage} of {totalPages}
          </span>

          {hasNext ? (
            <Link
              href={buildPageHref(baseQuery, currentPage + 1, basePath)}
              rel="next"
              className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] font-medium text-ink"
            >
              Next
            </Link>
          ) : (
            <span
              aria-disabled="true"
              className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-[2px] border border-rule/60 bg-ivory px-4 font-body text-[14px] text-muted/60"
            >
              Next
            </span>
          )}
        </div>

        {hasNext ? (
          <Link
            href={buildPageHref(baseQuery, currentPage + 1, basePath)}
            className="inline-flex min-h-[44px] w-full items-center justify-center rounded-[2px] bg-ink px-4 font-body text-[14px] font-medium text-ivory"
          >
            Load more backdrops
          </Link>
        ) : null}
      </div>
    </nav>
  );
}
