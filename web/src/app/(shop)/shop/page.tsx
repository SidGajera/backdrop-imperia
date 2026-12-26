import type { Metadata } from "next";
import { headers } from "next/headers";
import Link from "next/link";
import { ListViewTracker } from "@/components/marketing/list-view-tracker";
import { JsonLd } from "@/components/seo/json-ld";
import { Pagination } from "@/components/shop/pagination";
import { ProductCard } from "@/components/shop/product-card";
import { RecentlyViewedStrip } from "@/components/shop/recently-viewed";
import { ShopFilters } from "@/components/shop/shop-filters";
import {
  ShopSearchBox,
  ShopToolbar,
  type ActiveChip,
} from "@/components/shop/shop-toolbar";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Icon } from "@/components/ui/icon";
import { listProducts, logServerFetchError, type ProductSort } from "@/lib/api-client";
import { buildBreadcrumbJsonLd, buildMetadata, staticPreviewKey } from "@/lib/seo";
import { PRICE_OPTIONS } from "@/lib/shop-constants";
import { buildWhatsAppUrl } from "@/lib/site-config";

export const dynamic = "force-dynamic";

const DESKTOP_PAGE_SIZE = 24;
const MOBILE_PAGE_SIZE = 12;
const POPULAR_COLLECTIONS = [
  { label: "Newborn", href: "/collections/newborn" },
  { label: "Birthday", href: "/collections/birthday" },
  { label: "Maternity", href: "/collections/maternity" },
  { label: "Festival", href: "/collections/festival" },
] as const;
const VALID_SORTS = new Set<ProductSort>([
  "featured",
  "newest",
  "price_asc",
  "price_desc",
  "name_asc",
]);

type RawSearchParams = Record<string, string | string[] | undefined>;

function toList(raw: string | string[] | undefined): string[] {
  if (!raw) return [];
  const arr = Array.isArray(raw) ? raw : [raw];
  return arr
    .flatMap((entry) => entry.split(","))
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean);
}

function toSingle(raw: string | string[] | undefined): string {
  if (!raw) return "";
  return (Array.isArray(raw) ? (raw[0] ?? "") : raw).trim();
}

function hasFilterParams(params: RawSearchParams): boolean {
  return Boolean(
    toSingle(params.q) ||
      toList(params.occasion).length > 0 ||
      toList(params.style).length > 0 ||
      toList(params.size).length > 0 ||
      (toSingle(params.price) && toSingle(params.price) !== "any") ||
      (toSingle(params.sort) && toSingle(params.sort) !== "featured") ||
      toSingle(params.collection),
  );
}

function buildShopHref(state: {
  q?: string;
  collection?: string;
  sort?: ProductSort;
  price?: string;
  occasions?: string[];
  styles?: string[];
  sizes?: string[];
}): string {
  const params = new URLSearchParams();
  if (state.q) params.set("q", state.q);
  if (state.collection) params.set("collection", state.collection);
  if (state.sort && state.sort !== "featured") params.set("sort", state.sort);
  if (state.price && state.price !== "any") params.set("price", state.price);
  for (const v of state.occasions ?? []) params.append("occasion", v);
  for (const v of state.styles ?? []) params.append("style", v);
  for (const v of state.sizes ?? []) params.append("size", v);
  const qs = params.toString();
  return `/shop${qs ? `?${qs}` : ""}`;
}

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Promise<RawSearchParams>;
}): Promise<Metadata> {
  const params = await searchParams;
  const filtered = hasFilterParams(params);
  const pageRaw = Number(toSingle(params.page) || "1");
  const page = Number.isFinite(pageRaw) && pageRaw > 1 ? Math.floor(pageRaw) : 1;

  const canonical = filtered
    ? "/shop"
    : page > 1
      ? `/shop?page=${page}`
      : "/shop";

  const baseMeta = buildMetadata({
    title:
      page > 1 && !filtered
        ? `All Backdrops, Page ${page}`
        : "All Photography Backdrops",
    description:
      "Browse washable photography backdrops printed to order in Surat. Filter by occasion, style, price and size.",
    path: canonical,
    imageKey: staticPreviewKey("shop"),
    imageAlt: "All Backdrop Imperia photography backdrops",
  });
  return {
    ...baseMeta,
    robots: filtered ? { index: false, follow: true } : { index: true, follow: true },
  };
}

export default async function ShopPage({
  searchParams,
}: {
  searchParams: Promise<RawSearchParams>;
}) {
  const raw = await searchParams;
  const ua = (await headers()).get("user-agent") ?? "";
  const isMobile = /mobile|android|iphone/i.test(ua);
  const rawPageSize = Number(toSingle(raw.page_size) || "0");
  const pageSize =
    rawPageSize === 12 || rawPageSize === 24 || rawPageSize === 48
      ? rawPageSize
      : isMobile
        ? MOBILE_PAGE_SIZE
        : DESKTOP_PAGE_SIZE;
  const q = toSingle(raw.q);
  const selectedOccasions = toList(raw.occasion);
  const selectedStyles = toList(raw.style);
  const selectedSizes = toList(raw.size);
  const selectedPrice = toSingle(raw.price) || "any";
  const collectionSlug = toSingle(raw.collection) || undefined;
  const rawSort = toSingle(raw.sort) as ProductSort;
  const sort: ProductSort = VALID_SORTS.has(rawSort) ? rawSort : "featured";
  const pageNum = Number(toSingle(raw.page) || "1");
  const page = Number.isFinite(pageNum) && pageNum >= 1 ? Math.min(50, Math.floor(pageNum)) : 1;

  const priceOption =
    PRICE_OPTIONS.find((opt) => opt.key === selectedPrice) ?? PRICE_OPTIONS[0];

  let data;
  let apiError: string | null = null;
  try {
    data = await listProducts(
      {
        q: q || undefined,
        occasion: selectedOccasions,
        style: selectedStyles,
        collection: collectionSlug,
        size: selectedSizes,
        min_price_paise: priceOption.min,
        max_price_paise: priceOption.max,
        sort,
        page,
        page_size: pageSize,
      },
      { cache: "no-store" },
    );
  } catch (err) {
    logServerFetchError("/shop", "/api/v1/products", err);
    apiError = "We could not load backdrops right now. Please try again in a moment.";
    data = {
      items: [],
      total: 0,
      page: 1,
      page_size: pageSize,
      total_pages: 1,
      facets: { occasions: [], styles: [], sizes: [] },
    };
  }

  const startIdx = data.total === 0 ? 0 : (data.page - 1) * data.page_size + 1;
  const endIdx = Math.min(data.page * data.page_size, data.total);
  const showingText =
    data.total === 0
      ? "Showing 0 backdrops"
      : `Showing ${startIdx} to ${endIdx} of ${data.total} backdrops`;

  const baseState = {
    q,
    collection: collectionSlug,
    sort,
    price: selectedPrice,
    occasions: selectedOccasions,
    styles: selectedStyles,
    sizes: selectedSizes,
  };

  const chips: ActiveChip[] = [];
  if (q) {
    chips.push({
      id: `q-${q}`,
      label: `Search: "${q}"`,
      href: buildShopHref({ ...baseState, q: "" }),
    });
  }
  for (const occ of selectedOccasions) {
    const label = data.facets.occasions.find((f) => f.value === occ)?.label ?? occ;
    chips.push({
      id: `occ-${occ}`,
      label,
      href: buildShopHref({
        ...baseState,
        occasions: selectedOccasions.filter((v) => v !== occ),
      }),
    });
  }
  for (const st of selectedStyles) {
    const label = data.facets.styles.find((f) => f.value === st)?.label ?? st;
    chips.push({
      id: `style-${st}`,
      label,
      href: buildShopHref({
        ...baseState,
        styles: selectedStyles.filter((v) => v !== st),
      }),
    });
  }
  if (priceOption.key !== "any") {
    chips.push({
      id: `price-${priceOption.key}`,
      label: priceOption.label,
      href: buildShopHref({ ...baseState, price: "any" }),
    });
  }
  for (const sz of selectedSizes) {
    chips.push({
      id: `size-${sz}`,
      label: `Size: ${sz} ft`,
      href: buildShopHref({
        ...baseState,
        sizes: selectedSizes.filter((v) => v !== sz),
      }),
    });
  }

  const activeFilters = hasFilterParams(raw);
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Shop", path: "/shop" },
  ]);

  return (
    <section className="py-8 lg:py-12">
      <JsonLd data={breadcrumb} />
      <Container>
        <nav aria-label="Breadcrumb" className="font-body text-[13px] text-muted">
          <ol className="flex items-center gap-2">
            <li>
              <Link href="/" className="transition-colors hover:text-ink">
                Home
              </Link>
            </li>
            <li aria-hidden="true">/</li>
            <li className="text-ink" aria-current="page">
              Shop
            </li>
          </ol>
        </nav>

        <div className="mt-5 flex flex-col gap-6 pb-8 lg:flex-row lg:items-end lg:justify-between lg:pb-10">
          <div>
            <h1 className="font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[60px] lg:text-[68px]">
              All backdrops
            </h1>
            <p className="mt-3 max-w-[440px] font-body text-[15.5px] leading-[1.6] text-muted">
              Printed on washable fabric and made to your size. Pick the moment,
              narrow it down, order on WhatsApp or add to bag.
            </p>
          </div>
          <ShopSearchBox
            key={q}
            initialQuery={q}
            selectedOccasions={selectedOccasions}
            selectedStyles={selectedStyles}
            selectedSizes={selectedSizes}
            selectedPrice={selectedPrice}
            currentSort={sort}
            currentCollection={collectionSlug}
          />
        </div>

        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:gap-10">
          <div className="lg:col-span-3">
            <ShopFilters
              facets={data.facets}
              selectedOccasions={selectedOccasions}
              selectedStyles={selectedStyles}
              selectedSizes={selectedSizes}
              selectedPrice={selectedPrice}
              currentQuery={q}
              currentSort={sort}
              currentCollection={collectionSlug}
              hasActiveFilters={activeFilters}
            />
          </div>

          <div className="lg:col-span-9">
            <ShopToolbar
              showingText={showingText}
              sort={sort}
              chips={chips}
              currentQuery={q}
              selectedOccasions={selectedOccasions}
              selectedStyles={selectedStyles}
              selectedSizes={selectedSizes}
              selectedPrice={selectedPrice}
              currentCollection={collectionSlug}
            />

            {apiError ? (
              <div
                role="alert"
                className="rounded-[2px] border border-rule bg-linen p-8 text-center"
              >
                <p className="font-body text-[15px] text-ink">{apiError}</p>
                <div className="mt-4 flex flex-wrap justify-center gap-3">
                  <Link
                    href={buildShopHref(baseState)}
                    className={buttonClasses({ variant: "primary", size: "md" })}
                  >
                    Try again
                  </Link>
                  <Link
                    href="/shop"
                    className={buttonClasses({ variant: "outline", size: "md" })}
                  >
                    Reset filters
                  </Link>
                </div>
              </div>
            ) : data.items.length === 0 ? (
              <div className="rounded-[2px] border border-rule bg-linen px-6 py-14 text-center">
                <Icon name="empty-results" size={56} className="mx-auto mb-4 text-ink" />
                <h2 className="font-display text-[34px] font-medium leading-[1.08] text-ink">
                  No backdrops match those filters.
                </h2>
                <p className="mx-auto mt-3 max-w-[440px] font-body text-[15px] text-muted">
                  Try removing one of the filters or ask us to print a custom theme
                  in your wall size.
                </p>
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {POPULAR_COLLECTIONS.map((c) => (
                    <Link
                      key={c.href}
                      href={c.href}
                      className="inline-flex min-h-[40px] items-center rounded-[2px] border border-rule bg-ivory px-4 font-body text-[13px] text-ink hover:border-ink"
                    >
                      {c.label}
                    </Link>
                  ))}
                </div>
                <div className="mt-7 flex flex-wrap justify-center gap-3">
                  <Link
                    href="/shop"
                    className={buttonClasses({ variant: "primary", size: "md" })}
                  >
                    Clear all filters
                  </Link>
                  <Link
                    href="/custom"
                    className={buttonClasses({ variant: "outline", size: "md" })}
                  >
                    Ask for a custom print
                  </Link>
                  <a
                    href={buildWhatsAppUrl(
                      q
                        ? `Hello Backdrop Imperia, I searched for "${q}" and did not find a match.`
                        : "Hello Backdrop Imperia, help me find a backdrop theme.",
                    )}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonClasses({ variant: "gold", size: "md" })}
                  >
                    Ask on WhatsApp
                  </a>
                </div>
              </div>
            ) : (
              <>
                <h2 className="sr-only">Backdrop catalog</h2>
                <div className="grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-x-5 lg:grid-cols-3 lg:gap-y-10">
                  <ListViewTracker
                    listId={collectionSlug ?? "shop"}
                    listName={collectionSlug ? `Collection: ${collectionSlug}` : "Shop Catalog"}
                    itemIds={data.items.map((p) => p.slug)}
                  />
                  {data.items.map((product, index) => (
                    <ProductCard
                      key={product.id}
                      product={product}
                      priority={index === 0}
                    />
                  ))}
                </div>

                <Pagination
                  currentPage={data.page}
                  totalPages={data.total_pages}
                  totalItems={data.total}
                  pageSize={data.page_size}
                  basePath="/shop"
                  baseQuery={raw}
                />
              </>
            )}
          </div>
        </div>

        <RecentlyViewedStrip />

        <div className="mt-16 flex flex-col gap-6 rounded-[2px] bg-linen p-8 lg:mt-20 lg:flex-row lg:items-center lg:justify-between lg:p-12">
          <div>
            <h2 className="font-display text-[36px] font-medium leading-[1.05] text-ink sm:text-[42px]">
              Cannot see your theme?
            </h2>
            <p className="mt-2 max-w-[540px] font-body text-[15px] leading-[1.6] text-muted">
              Send us the design or the idea. We print custom themes and custom
              sizes, and confirm the price before you pay.
            </p>
          </div>
          <Link
            href="/custom"
            className={buttonClasses({
              variant: "primary",
              size: "md",
              className: "shrink-0",
            })}
          >
            Ask for a custom print
          </Link>
        </div>
      </Container>
    </section>
  );
}
