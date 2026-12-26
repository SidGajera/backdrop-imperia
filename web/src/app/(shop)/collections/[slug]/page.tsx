import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ListViewTracker } from "@/components/marketing/list-view-tracker";
import { JsonLd } from "@/components/seo/json-ld";
import { Pagination } from "@/components/shop/pagination";
import { ProductCard } from "@/components/shop/product-card";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { ApiError, getCollection, listProducts, logServerFetchError } from "@/lib/api-client";
import {
  buildBreadcrumbJsonLd,
  buildMetadata,
  collectionPreviewKey,
  SCHEMA_ORG_CONTEXT,
} from "@/lib/seo";
import { siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

type RawSearchParams = { page?: string; sort?: string; size?: string; price?: string };

export async function generateMetadata({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<RawSearchParams>;
}): Promise<Metadata> {
  const { slug } = await params;
  const sp = await searchParams;
  const hasFilters = Boolean(sp.sort || sp.size || sp.price);
  const page = Number(sp.page ?? "1");
  const cleanPage = Number.isFinite(page) && page > 1 ? Math.floor(page) : 1;

  try {
    const col = await getCollection(slug, { cache: "no-store" });
    const canonicalPath = hasFilters
      ? `/collections/${col.slug}`
      : cleanPage > 1
        ? `/collections/${col.slug}?page=${cleanPage}`
        : `/collections/${col.slug}`;

    const baseMeta = buildMetadata({
      title: col.seo_title ?? `${col.name} Photography Backdrops`,
      description: col.seo_description ?? col.intro_copy ?? siteConfig.brand.description,
      path: canonicalPath,
      imageKey: collectionPreviewKey(col.slug),
      imageAlt: `${col.name} photography backdrops`,
      absoluteTitle: Boolean(col.seo_title),
    });
    return {
      ...baseMeta,
      robots: hasFilters ? { index: false, follow: true } : { index: true, follow: true },
    };
  } catch (err) {
    if (!(err instanceof ApiError && err.status === 404)) {
      logServerFetchError(`/collections/${slug}`, `/api/v1/collections/${slug}`, err);
    }
    return { title: "Collection unavailable" };
  }
}

export default async function CollectionPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<RawSearchParams>;
}) {
  const { slug } = await params;
  const sp = await searchParams;
  const pageRaw = Number(sp.page ?? "1");
  const page = Number.isFinite(pageRaw) && pageRaw >= 1 ? Math.floor(pageRaw) : 1;

  let collection;
  try {
    collection = await getCollection(slug, { cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      notFound();
    }
    throw err;
  }

  let products;
  let productsError: string | null = null;
  try {
    products = await listProducts(
      { collection: collection.slug, page, page_size: 24 },
      { cache: "no-store" },
    );
  } catch (err) {
    logServerFetchError(
      `/collections/${collection.slug}`,
      `/api/v1/products?collection=${collection.slug}`,
      err,
    );
    productsError = "We could not load backdrops for this collection right now. Please try again.";
    products = {
      items: [],
      total: 0,
      page: 1,
      page_size: 24,
      total_pages: 1,
      facets: { occasions: [], styles: [], sizes: [] },
    };
  }

  const baseUrl = siteConfig.brand.url.replace(/\/+$/, "");
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Shop", path: "/shop" },
    { name: collection.name, path: `/collections/${collection.slug}` },
  ]);
  const collectionJsonLd = {
    "@context": SCHEMA_ORG_CONTEXT,
    "@type": "CollectionPage",
    name: `${collection.name} Photography Backdrops`,
    description: collection.intro_copy ?? siteConfig.brand.description,
    url: `${baseUrl}/collections/${collection.slug}`,
  };

  return (
    <section className="py-10 lg:py-14">
      <JsonLd data={[breadcrumb, collectionJsonLd]} />
      <Container>
        <nav aria-label="Breadcrumb" className="font-body text-[13px] text-muted">
          <ol className="flex items-center gap-2">
            <li>
              <Link href="/" className="hover:text-ink">
                Home
              </Link>
            </li>
            <li aria-hidden="true">/</li>
            <li>
              <Link href="/shop" className="hover:text-ink">
                Shop
              </Link>
            </li>
            <li aria-hidden="true">/</li>
            <li className="text-ink" aria-current="page">
              {collection.name}
            </li>
          </ol>
        </nav>

        <div className="mt-5 max-w-[680px]">
          <Eyebrow>Collection</Eyebrow>
          <h1 className="mt-3 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[64px]">
            {collection.name}
          </h1>
          {collection.intro_copy ? (
            <p className="mt-4 font-body text-[16px] leading-[1.65] text-muted">
              {collection.intro_copy}
            </p>
          ) : null}
        </div>

        {productsError ? (
          <div
            role="alert"
            className="mt-10 rounded-[2px] border border-rule bg-linen p-8 text-center"
          >
            <p className="font-body text-[15px] text-ink">{productsError}</p>
            <div className="mt-4 flex flex-wrap justify-center gap-3">
              <Link
                href={`/collections/${collection.slug}`}
                className={buttonClasses({ variant: "primary", size: "md" })}
              >
                Try again
              </Link>
              <Link href="/shop" className={buttonClasses({ variant: "outline", size: "md" })}>
                Browse all backdrops
              </Link>
            </div>
          </div>
        ) : (
          <>
            <div className="mt-10 grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-x-5 lg:grid-cols-4 lg:gap-y-10">
              <ListViewTracker
                listId={collection.slug}
                listName={collection.name}
                itemIds={products.items.map((p) => p.slug)}
              />
              {products.items.map((product, idx) => (
                <ProductCard key={product.id} product={product} priority={idx < 4} />
              ))}
            </div>

            <Pagination
              currentPage={products.page}
              totalPages={products.total_pages}
              totalItems={products.total}
              pageSize={products.page_size}
              basePath={`/collections/${collection.slug}`}
              baseQuery={sp}
            />
          </>
        )}

        <div className="mt-10 flex justify-center">
          <Link href="/shop" className={buttonClasses({ variant: "outline", size: "md" })}>
            Browse all backdrops
          </Link>
        </div>
      </Container>
    </section>
  );
}
