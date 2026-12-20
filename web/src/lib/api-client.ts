import { API_ROUTES } from "@/lib/api-routes";
import { getBrowserApiBaseUrl, getServerApiInternalUrl } from "@/lib/env";
import {
  mapErrorCodeToMessage,
  parseProblemDetails,
  type FieldValidationError,
} from "@/lib/error-map";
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
  public readonly isNotFound: boolean;
  public readonly isClientError: boolean;
  public readonly isUnavailable: boolean;

  constructor(
    public readonly status: number,
    message: string,
    public readonly requestId: string | null = null,
    public readonly code: string = "http_error",
    public readonly fieldErrors: FieldValidationError[] = [],
  ) {
    super(message);
    this.name = "ApiError";
    this.isNotFound = status === 404;
    this.isClientError = status >= 400 && status < 500 && status !== 404;
    this.isUnavailable = status === 0 || status >= 500;
  }
}

export function getApiBaseUrl(): string {
  if (typeof window === "undefined") {
    return getServerApiInternalUrl();
  }
  return getBrowserApiBaseUrl();
}

async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(
      0,
      mapErrorCodeToMessage("network_error", 0),
      null,
      "network_error",
    );
  }

  if (!response.ok) {
    const headerReqId = response.headers.get("x-request-id");
    const contentType = response.headers.get("content-type") ?? "";
    let parsedBody: unknown = null;
    if (contentType.includes("json")) {
      parsedBody = await response.json().catch(() => null);
    } else {
      parsedBody = await response.text().catch(() => response.statusText);
    }
    const problem = parseProblemDetails(parsedBody, response.status, headerReqId);
    throw new ApiError(
      response.status,
      problem.detail,
      problem.request_id,
      problem.code,
      problem.errors ?? [],
    );
  }
  return (await response.json()) as T;
}

export function formatInrFromPaise(paise: number): string {
  const rupees = Math.round(paise / 100);
  return `\u20B9${rupees.toLocaleString("en-IN")}`;
}

export async function listCollections(init?: RequestInit): Promise<CollectionSummary[]> {
  return apiGet<CollectionSummary[]>(API_ROUTES.collections, init);
}

export async function getCollection(
  slug: string,
  init?: RequestInit,
): Promise<CollectionDetail> {
  return apiGet<CollectionDetail>(API_ROUTES.collection(slug), init);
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
