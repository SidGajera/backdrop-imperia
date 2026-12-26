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

export type EnquiryApiResult = {
  status: string;
  reference_id: number | null;
  whatsapp_url: string;
  email_status: string;
  message: string;
};

export type CartItem = {
  id: number;
  product_id: number;
  product_slug: string;
  product_name: string;
  variant_id: number;
  sku: string;
  size_label: string;
  quantity: number;
  unit_price_paise: number;
  line_total_paise: number;
  media_key: string | null;
  media_alt: string | null;
};

export type CartState = {
  items: CartItem[];
  item_count: number;
  subtotal_paise: number;
  shipping_paise: number;
  shipping_status?: "free" | "calculated" | "pending_pin";
  free_shipping_threshold_paise?: number;
  amount_to_free_shipping_paise?: number;
  total_paise: number;
};

export type CheckoutPayload = {
  customer_name: string;
  customer_phone: string;
  customer_email?: string;
  address_line1: string;
  address_line2?: string;
  city: string;
  state: string;
  pin_code: string;
  gstin?: string;
  payment_method: "razorpay" | "whatsapp_enquiry";
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  fbclid?: string;
  gclid?: string;
};

export type CheckoutApiResponse = {
  order: {
    order_number: string;
    status: string;
    payment_method: string;
    total_paise: number;
  };
  razorpay_order_id: string | null;
  razorpay_key_id: string | null;
  razorpay_amount_paise: number | null;
  razorpay_mode: string | null;
};

export type OrderData = {
  order_number: string;
  invoice_number: string | null;
  status: string;
  payment_method: string;
  subtotal_paise: number;
  shipping_paise: number;
  total_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  igst_paise: number;
  place_of_supply: string | null;
  whatsapp_url: string | null;
  invoice_url: string;
};

export type SuggestResponse = {
  products: Array<{
    slug: string;
    name: string;
    occasion: string;
    starting_price_paise: number;
    thumb_key?: string | null;
    image_url: string | null;
  }>;
  collections: Array<{ slug: string; name: string }>;
};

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
    public readonly retryAfterSeconds: number | null = null,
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

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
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
    const retryAfter = response.headers.get("retry-after");
    const contentType = response.headers.get("content-type") ?? "";
    let parsedBody: unknown = null;
    if (contentType.includes("json")) {
      parsedBody = await response.json().catch(() => null);
    } else {
      parsedBody = await response.text().catch(() => null);
    }
    const problem = parseProblemDetails(parsedBody, response.status, headerReqId, retryAfter);
    throw new ApiError(
      response.status,
      problem.detail,
      problem.request_id,
      problem.code,
      problem.errors ?? [],
      problem.retry_after_seconds ?? null,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function apiJsonPost<T>(path: string, payload: unknown, init?: RequestInit): Promise<T> {
  return apiRequest<T>(path, {
    ...init,
    method: "POST",
    headers: { "Content-Type": "application/json", ...init?.headers },
    body: JSON.stringify(payload),
  });
}

export function formatInrFromPaise(paise: number): string {
  const rupees = Math.round(paise / 100);
  return `\u20B9${rupees.toLocaleString("en-IN")}`;
}

export async function listCollections(init?: RequestInit): Promise<CollectionSummary[]> {
  return apiRequest<CollectionSummary[]>(API_ROUTES.collections, init);
}

export async function getCollection(
  slug: string,
  init?: RequestInit,
): Promise<CollectionDetail> {
  return apiRequest<CollectionDetail>(API_ROUTES.collection(slug), init);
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
  return apiRequest<ProductListResponse>(`${API_ROUTES.products}${qs ? `?${qs}` : ""}`, init);
}

export async function getProduct(slug: string, init?: RequestInit): Promise<ProductDetail> {
  return apiRequest<ProductDetail>(API_ROUTES.product(slug), init);
}

export async function suggestProducts(term: string): Promise<SuggestResponse> {
  return apiRequest<SuggestResponse>(API_ROUTES.productsSuggest(term));
}

export async function listMediaAssets(init?: RequestInit): Promise<MediaAssetResponse[]> {
  return apiRequest<MediaAssetResponse[]>(API_ROUTES.mediaAssets, init);
}

export async function getCart(
  init?: RequestInit & { city?: string; pinCode?: string },
): Promise<CartState> {
  const params = new URLSearchParams();
  if (init?.city?.trim()) params.set("city", init.city.trim());
  if (init?.pinCode?.trim()) params.set("pin_code", init.pinCode.trim());
  const qs = params.toString();
  const rest: RequestInit = { ...init };
  delete (rest as { city?: string }).city;
  delete (rest as { pinCode?: string }).pinCode;
  return apiRequest<CartState>(`${API_ROUTES.cart}${qs ? `?${qs}` : ""}`, {
    credentials: "include",
    cache: "no-store",
    ...rest,
  });
}

export async function addCartItem(variantId: number, quantity = 1): Promise<CartState> {
  return apiJsonPost<CartState>(
    API_ROUTES.cartItems,
    { variant_id: variantId, quantity },
    { credentials: "include" },
  );
}

export async function updateCartItem(itemId: number, quantity: number): Promise<CartState> {
  return apiRequest<CartState>(API_ROUTES.cartItem(itemId), {
    method: quantity <= 0 ? "DELETE" : "PATCH",
    credentials: "include",
    headers: quantity <= 0 ? undefined : { "Content-Type": "application/json" },
    body: quantity <= 0 ? undefined : JSON.stringify({ quantity }),
  });
}

export async function submitCheckout(payload: CheckoutPayload): Promise<CheckoutApiResponse> {
  return apiJsonPost<CheckoutApiResponse>(API_ROUTES.checkout, payload, {
    credentials: "include",
  });
}

export async function completeRazorpayTestPayment(orderNumber: string): Promise<void> {
  await apiRequest<unknown>(API_ROUTES.razorpayTestComplete(orderNumber), {
    method: "POST",
  });
}

export async function getOrderByNumber(orderNumber: string): Promise<OrderData | null> {
  if (!orderNumber) return null;
  try {
    return await apiRequest<OrderData>(API_ROUTES.order(orderNumber), {
      cache: "no-store",
    });
  } catch (err) {
    if (err instanceof ApiError && err.isNotFound) return null;
    throw err;
  }
}

export async function submitContactMessage(payload: {
  name: string;
  phone: string;
  email?: string;
  message: string;
  website?: string;
}): Promise<EnquiryApiResult> {
  return apiJsonPost<EnquiryApiResult>(API_ROUTES.enquiriesContact, payload);
}

export async function submitStudioEnquiry(payload: {
  name: string;
  phone: string;
  studio_name?: string;
  city?: string;
  set_tier: string;
  floor_sizes?: string;
  themes_notes?: string;
  website?: string;
}): Promise<EnquiryApiResult> {
  return apiJsonPost<EnquiryApiResult>(API_ROUTES.enquiriesStudio, payload);
}

export async function submitCustomBrief(payload: {
  name?: string;
  phone: string;
  theme_or_design: string;
  width_ft: string;
  height_ft: string;
  shoot_date?: string;
  city: string;
  notes?: string;
  website?: string;
}): Promise<EnquiryApiResult> {
  return apiJsonPost<EnquiryApiResult>(API_ROUTES.enquiriesCustom, payload);
}

export type PublicShortlist = {
  public_id: string;
  name: string;
  items: Array<{
    product_id: number;
    slug: string;
    name: string;
    starting_price_paise: number;
    thumb_key: string | null;
  }>;
};

export async function getPublicShortlist(token: string): Promise<PublicShortlist | null> {
  try {
    return await apiRequest<PublicShortlist>(
      `/api/v1/account/shortlists/public/${encodeURIComponent(token)}`,
      { cache: "no-store" },
    );
  } catch (err) {
    if (err instanceof ApiError && err.isNotFound) return null;
    return null;
  }
}

export async function sendMarketingEvent(payload: {
  event_name: string;
  event_id: string;
  consent_granted: boolean;
  source_url: string;
  params: Record<string, unknown>;
}): Promise<void> {
  await apiJsonPost<unknown>(API_ROUTES.marketingEvents, payload);
}

export type PublicReviewItem = {
  id: number;
  product_id: number;
  product_name: string;
  product_slug: string;
  reviewer_name: string;
  reviewer_location: string | null;
  rating: number;
  body: string;
  created_at: string;
};

export type PublicReviewsResponse = {
  review_count: number;
  average_rating: number | null;
  items: PublicReviewItem[];
};

export type PublicSiteSettings = Record<string, string>;

export function logServerFetchError(
  route: string,
  targetPath: string,
  err: unknown,
): void {
  if (typeof window !== "undefined") return;
  const status = err instanceof ApiError ? err.status : null;
  const code = err instanceof ApiError ? err.code : err instanceof Error ? err.name : "unknown";
  let host = "unknown";
  try {
    host = new URL(getServerApiInternalUrl()).host;
  } catch {
    host = "invalid_api_internal_url";
  }
  // Log structured metadata only (no secrets, tokens, cookies, or query strings).
  console.error(
    JSON.stringify({
      level: "error",
      event: "server_fetch_failed",
      route,
      endpoint: targetPath.split("?")[0],
      host,
      status,
      code,
      request_id: err instanceof ApiError ? err.requestId : null,
    }),
  );
}

export async function getPublicSiteSettings(
  init?: RequestInit,
): Promise<PublicSiteSettings> {
  try {
    return await apiRequest<PublicSiteSettings>(API_ROUTES.siteSettingsPublic, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("shared", API_ROUTES.siteSettingsPublic, err);
    return {};
  }
}

export async function getVerifiedReviews(
  limit = 30,
  init?: RequestInit,
): Promise<PublicReviewsResponse> {
  try {
    return await apiRequest<PublicReviewsResponse>(
      `${API_ROUTES.publicReviews}?limit=${limit}`,
      { cache: "no-store", ...init },
    );
  } catch (err) {
    logServerFetchError("reviews", API_ROUTES.publicReviews, err);
    return { review_count: 0, average_rating: null, items: [] };
  }
}

export async function subscribeNewsletter(payload: {
  email: string;
  consent: boolean;
  website?: string;
}): Promise<{ status: string; message: string }> {
  return apiJsonPost<{ status: string; message: string }>(
    API_ROUTES.newsletterSubscribe,
    payload,
  );
}

export async function confirmNewsletter(
  token: string,
): Promise<{ status: string; message: string }> {
  return apiRequest<{ status: string; message: string }>(
    API_ROUTES.newsletterConfirm(token),
    { method: "POST" },
  );
}

export type CmsMenuItem = {
  id: number;
  label: string;
  href: string;
  open_new_tab: boolean;
};

export type CmsTrustStat = {
  id: number;
  stat_key: string;
  value_text: string;
  label: string;
  icon_name: string;
  last_verified_at: string | null;
  sort_order: number;
  is_visible: boolean;
};

export type CmsFaqItem = {
  id: number;
  group_name: string;
  question: string;
  answer: string;
  show_on_home: boolean;
  sort_order: number;
};

export type CmsGuideItem = {
  id: number;
  slug: string;
  title: string;
  description: string;
  reading_minutes: number;
  sections_json: Array<{ heading: string; paragraphs: string[] }>;
  published_at: string | null;
  status: string;
};

export type CmsPageItem = {
  id: number;
  slug: string;
  title: string;
  eyebrow: string | null;
  body_text: string;
  payload_json: Record<string, unknown> | null;
  seo_title: string | null;
  seo_description: string | null;
  status: string;
};

export type CmsHomepageSection = {
  id: number;
  section_key: string;
  section_type: string;
  title: string;
  sort_order: number;
  is_visible: boolean;
  payload_json: Record<string, unknown>;
};

export type CmsBanner = {
  id: number;
  placement: string;
  title: string;
  body_text: string;
  link_url: string | null;
  starts_at: string | null;
  ends_at: string | null;
};

export type CmsBundle = {
  cache_version: number;
  menus: Record<string, CmsMenuItem[]>;
  trust_stats: CmsTrustStat[];
  banners: CmsBanner[];
  feature_flags: Record<string, boolean>;
  home_faqs: CmsFaqItem[];
  templates: Record<string, string>;
  settings: PublicSiteSettings;
};

export async function getCmsBundle(init?: RequestInit): Promise<CmsBundle | null> {
  try {
    return await apiRequest<CmsBundle>(API_ROUTES.cmsBundle, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("cms", API_ROUTES.cmsBundle, err);
    return null;
  }
}

export async function getCmsFaqs(init?: RequestInit): Promise<CmsFaqItem[]> {
  try {
    return await apiRequest<CmsFaqItem[]>(API_ROUTES.cmsFaqs, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("faq", API_ROUTES.cmsFaqs, err);
    return [];
  }
}

export async function getCmsGuides(init?: RequestInit): Promise<CmsGuideItem[]> {
  try {
    return await apiRequest<CmsGuideItem[]>(API_ROUTES.cmsGuides, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("guides", API_ROUTES.cmsGuides, err);
    return [];
  }
}

export async function getCmsGuideBySlug(
  slug: string,
  init?: RequestInit,
): Promise<CmsGuideItem | null> {
  try {
    return await apiRequest<CmsGuideItem>(API_ROUTES.cmsGuide(slug), {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("guide_detail", API_ROUTES.cmsGuide(slug), err);
    return null;
  }
}

export async function getCmsPage(
  slug: string,
  init?: RequestInit,
): Promise<CmsPageItem | null> {
  try {
    return await apiRequest<CmsPageItem>(API_ROUTES.cmsPage(slug), {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("cms_page", API_ROUTES.cmsPage(slug), err);
    return null;
  }
}

export async function getCmsHomepageSections(
  init?: RequestInit,
): Promise<CmsHomepageSection[]> {
  try {
    return await apiRequest<CmsHomepageSection[]>(API_ROUTES.cmsHomepage, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("home", API_ROUTES.cmsHomepage, err);
    return [];
  }
}

export type HeroSlideVariant = {
  id: number;
  sku: string;
  size_label: string;
  price_paise: number;
  stock_qty: number | null;
};

export type HeroSlidePublic = {
  id: string;
  product_id: number;
  product_slug: string;
  product_name: string;
  title: string;
  short_line: string;
  occasion_label: string;
  eyebrow?: string | null;
  headline?: string | null;
  accent_word?: string | null;
  description?: string | null;
  primary_label?: string | null;
  primary_link?: string | null;
  secondary_label?: string | null;
  secondary_link?: string | null;
  show_quick_add?: boolean;
  show_whatsapp?: boolean;
  image_caption?: string | null;
  price_source: string;
  price_paise: number;
  cta_set: string;
  canonical_url: string;
  whatsapp_url: string;
  media: {
    id: number;
    object_key: string;
    thumb_key: string;
    alt_text: string;
    blur_data_url: string | null;
    width: number;
    height: number;
  };
  variants: HeroSlideVariant[];
};

export type HeroSlidesResponse = {
  enabled: boolean;
  auto_advance: boolean;
  interval_ms: number;
  source: "admin" | "featured_fallback";
  slides: HeroSlidePublic[];
};

export async function getHeroSlides(
  init?: RequestInit,
): Promise<HeroSlidesResponse | null> {
  try {
    return await apiRequest<HeroSlidesResponse>(API_ROUTES.heroSlides, {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("home", API_ROUTES.heroSlides, err);
    return null;
  }
}

export type ActiveCouponPublic = {
  code: string;
  discount_type: string;
  discount_value: number;
  min_order_paise: number;
  max_discount_paise: number | null;
  first_order_only: boolean;
  ends_at: string | null;
};

export type ShippingEstimateResponse = {
  pin_code: string;
  zone: string;
  estimated_from: string;
  estimated_to: string;
  shipping_paise: number;
  is_free: boolean;
  free_shipping_threshold_paise: number;
  note: string;
};

export type VerifiedReviewPublic = {
  id: number;
  product_id: number;
  product_name: string;
  product_slug: string;
  reviewer_name: string;
  reviewer_location: string | null;
  rating: number;
  body: string;
  created_at: string;
};

export async function getActiveCoupons(
  init?: RequestInit,
): Promise<ActiveCouponPublic[]> {
  try {
    const res = await apiRequest<{ items: ActiveCouponPublic[] }>(
      API_ROUTES.activeCoupons,
      { cache: "no-store", ...init },
    );
    return res.items ?? [];
  } catch (err) {
    logServerFetchError("product", API_ROUTES.activeCoupons, err);
    return [];
  }
}

export async function getShippingEstimate(
  pinCode: string,
  subtotalPaise: number,
): Promise<ShippingEstimateResponse> {
  return apiRequest<ShippingEstimateResponse>(
    API_ROUTES.shippingEstimate(pinCode, subtotalPaise),
    { cache: "no-store" },
  );
}

export async function getProductReviews(
  slug: string,
  init?: RequestInit,
): Promise<{ review_count: number; average_rating: number | null; items: VerifiedReviewPublic[] }> {
  try {
    return await apiRequest(API_ROUTES.publicProductReviews(slug), {
      cache: "no-store",
      ...init,
    });
  } catch (err) {
    logServerFetchError("product", API_ROUTES.publicProductReviews(slug), err);
    return { review_count: 0, average_rating: null, items: [] };
  }
}
