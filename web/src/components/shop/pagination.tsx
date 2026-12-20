import Link from "next/link";
import { cn } from "@/lib/cn";

type PaginationProps = {
  currentPage: number;
  totalPages: number;
  baseQuery: Record<string, string | string[] | undefined>;
};

function buildPageHref(
  baseQuery: Record<string, string | string[] | undefined>,
  page: number,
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
  return `/shop${qs ? `?${qs}` : ""}`;
}

export function Pagination({
  currentPage,
  totalPages,
  baseQuery,
}: PaginationProps) {
  if (totalPages <= 1) return null;

  const pages = Array.from({ length: totalPages }, (_, index) => index + 1);
  const hasPrev = currentPage > 1;
  const hasNext = currentPage < totalPages;

  return (
    <nav
      aria-label="Pagination"
      className="mt-12 flex flex-wrap items-center justify-center gap-2"
    >
      {hasPrev ? (
        <Link
          href={buildPageHref(baseQuery, currentPage - 1)}
          rel="prev"
          className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] text-ink transition-colors hover:border-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          Previous
        </Link>
      ) : (
        <span
          aria-disabled="true"
          className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule/70 bg-ivory px-4 font-body text-[14px] text-muted/50"
        >
          Previous
        </span>
      )}

      {pages.map((page) => {
        const isCurrent = page === currentPage;
        return (
          <Link
            key={page}
            href={buildPageHref(baseQuery, page)}
            aria-current={isCurrent ? "page" : undefined}
            className={cn(
              "inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-[2px] border px-3 font-body text-[14px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
              isCurrent
                ? "border-ink bg-ink font-medium text-ivory"
                : "border-rule bg-ivory text-ink hover:border-ink",
            )}
          >
            {page}
          </Link>
        );
      })}

      {hasNext ? (
        <Link
          href={buildPageHref(baseQuery, currentPage + 1)}
          rel="next"
          className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[14px] text-ink transition-colors hover:border-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        >
          Next
        </Link>
      ) : (
        <span
          aria-disabled="true"
          className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule/70 bg-ivory px-4 font-body text-[14px] text-muted/50"
        >
          Next
        </span>
      )}
    </nav>
  );
}
