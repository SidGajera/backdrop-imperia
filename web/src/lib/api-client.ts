import type { components, paths } from "@/types/api";

export type CollectionSummary = components["schemas"]["CollectionSummary"];
export type CollectionDetail = components["schemas"]["CollectionDetail"];
export type ProductListItem = components["schemas"]["ProductListItem"];
export type ProductListResponse = components["schemas"]["ProductListResponse"];
export type ProductDetail = components["schemas"]["ProductDetail"];
export type ProductVariant = components["schemas"]["ProductVariantOut"];
export type ProductMedia = components["schemas"]["ProductMediaOut"];
export type ProductSort = NonNullable<
  NonNullable<paths["/api/v1/products"]["get"]["parameters"]["query"]>["sort"]
>;
export type CatalogFacets = components["schemas"]["CatalogFacets"];
export type MediaAssetResponse = components["schemas"]["MediaAssetResponse"];

export type ProductQueryParams = {
  q?: string;
  occasion?: string[];
  style?: string[];
  collection?: string;
  size?: string[];
  min_price_paise?: number;
  max_price_paise?: number;
  sort?: ProductSort;
  page?: number;
  page_size?: number;
};

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function getApiBaseUrl(): string {
  if (typeof window === "undefined") {
    const serverRaw =
      process.env.API_INTERNAL_URL ??
      process.env.API_URL ??
      process.env.NEXT_PUBLIC_API_URL ??
      "http://127.0.0.1:8000";
    return serverRaw.replace(/\/+$/, "");
  }

  const publicRaw = process.env.NEXT_PUBLIC_API_URL;
  if (publicRaw !== undefined) {
    return publicRaw.replace(/\/+$/, "");
  }

  const isLocalHost =
    window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1";
  return isLocalHost ? "http://localhost:8000" : "";
}

async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const detail = await response.text().catch(() => response.statusText);
    throw new ApiError(response.status, detail || `API request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export function formatInrFromPaise(paise: number): string {
  const rupees = Math.round(paise / 100);
  return `\u20B9${rupees.toLocaleString("en-IN")}`;
}

export async function listCollections(init?: RequestInit): Promise<CollectionSummary[]> {
  return apiGet<CollectionSummary[]>("/api/v1/collections", init);
}

export async function getCollection(
  slug: string,
  init?: RequestInit,
): Promise<CollectionDetail> {
  return apiGet<CollectionDetail>(`/api/v1/collections/${encodeURIComponent(slug)}`, init);
}

export async function listProducts(
  params: ProductQueryParams = {},
  init?: RequestInit,
): Promise<ProductListResponse> {
  const search = new URLSearchParams();
  if (params.q?.trim()) search.set("q", params.q.trim());
  for (const occ of params.occasion ?? []) {
    if (occ.trim()) search.append("occasion", occ.trim());
  }
  for (const st of params.style ?? []) {
    if (st.trim()) search.append("style", st.trim());
  }
  if (params.collection?.trim()) search.set("collection", params.collection.trim());
  for (const sz of params.size ?? []) {
    if (sz.trim()) search.append("size", sz.trim());
  }
  if (params.min_price_paise !== undefined) {
    search.set("min_price_paise", String(params.min_price_paise));
  }
  if (params.max_price_paise !== undefined) {
    search.set("max_price_paise", String(params.max_price_paise));
  }
  if (params.sort) search.set("sort", params.sort);
  if (params.page !== undefined) search.set("page", String(params.page));
  if (params.page_size !== undefined) search.set("page_size", String(params.page_size));

  const qs = search.toString();
  return apiGet<ProductListResponse>(`/api/v1/products${qs ? `?${qs}` : ""}`, init);
}

export async function getProduct(slug: string, init?: RequestInit): Promise<ProductDetail> {
  return apiGet<ProductDetail>(`/api/v1/products/${encodeURIComponent(slug)}`, init);
}
