import { parseProblemDetails, type FieldValidationError } from "@/lib/error-map";
import { apiUrl } from "@/lib/urls";

const CUST_CSRF_COOKIE = "bi_cust_csrf";
const CUST_CSRF_HEADER = "X-Customer-CSRF-Token";

export class AccountApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fieldErrors: FieldValidationError[] = [],
    public requestId: string | null = null,
  ) {
    super(message);
    this.name = "AccountApiError";
  }
}

export type CustomerProfile = {
  public_id: string;
  email: string | null;
  email_verified: boolean;
  full_name: string;
  phone: string | null;
  has_password: boolean;
  marketing_consent: boolean;
  marketing_consent_at: string | null;
  consent_version: string | null;
  linked_orders_count: number;
  created_at: string;
};

export type CustomerSessionItem = {
  public_id: string;
  device_label: string | null;
  ip_address: string | null;
  is_current: boolean;
  created_at: string;
  expires_at: string;
};

export type CustomerAddress = {
  id: number;
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string | null;
  city: string;
  state: string;
  pin_code: string;
  country: string;
  is_default: boolean;
};

export type CustomerOrderSummary = {
  order_number: string;
  invoice_number: string | null;
  status: string;
  payment_method: string;
  total_paise: number;
  invoice_url: string;
  created_at: string;
  items: Array<{
    title_snapshot: string;
    size_label_snapshot: string;
    quantity: number;
    line_total_paise: number;
  }>;
};

export type ShortlistOut = {
  id?: number;
  public_id: string;
  name: string;
  is_public: boolean;
  share_token: string | null;
  items: Array<{
    product_id: number;
    slug: string;
    name: string;
    starting_price_paise: number;
    thumb_key: string | null;
  }>;
};

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const hit = document.cookie
    .split(";")
    .map((p) => p.trim())
    .find((p) => p.startsWith(`${CUST_CSRF_COOKIE}=`));
  return hit ? decodeURIComponent(hit.slice(CUST_CSRF_COOKIE.length + 1)) : null;
}

async function tryRefresh(): Promise<boolean> {
  try {
    const res = await fetch(apiUrl("/api/v1/account/refresh"), {
      method: "POST",
      credentials: "include",
    });
    return res.ok;
  } catch {
    return false;
  }
}

export async function accountFetch<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true,
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = readCsrfCookie();
    if (csrf) headers.set(CUST_CSRF_HEADER, csrf);
  }

  let res: Response;
  try {
    res = await fetch(apiUrl(path), {
      ...options,
      headers,
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new AccountApiError(0, "Could not reach the store server. Please try again.");
  }

  if (
    res.status === 401 &&
    retryOn401 &&
    !path.endsWith("/login-password") &&
    !path.endsWith("/verify-code") &&
    !path.endsWith("/refresh")
  ) {
    if (await tryRefresh()) {
      return accountFetch<T>(path, options, false);
    }
  }

  if (!res.ok) {
    const raw = await res.json().catch(() => null);
    const problem = parseProblemDetails(
      raw,
      res.status,
      res.headers.get("x-request-id"),
      res.headers.get("retry-after"),
    );
    throw new AccountApiError(
      res.status,
      problem.detail,
      problem.errors ?? [],
      problem.request_id,
    );
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const accountApi = {
  requestCode: (email: string, marketingConsent: boolean, website = "") =>
    accountFetch<{ status: string; message: string }>("/api/v1/account/request-code", {
      method: "POST",
      body: JSON.stringify({
        email,
        marketing_consent: marketingConsent,
        consent_version: "2026-12-v1",
        website,
      }),
    }),
  verifyCode: (email: string, code: string, marketingConsent: boolean) =>
    accountFetch<CustomerProfile>("/api/v1/account/verify-code", {
      method: "POST",
      body: JSON.stringify({
        email,
        code,
        marketing_consent: marketingConsent,
        consent_version: "2026-12-v1",
      }),
    }),
  verifyMagicLink: (token: string) =>
    accountFetch<CustomerProfile>("/api/v1/account/verify-magic-link", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  loginPassword: (email: string, password: string) =>
    accountFetch<CustomerProfile>("/api/v1/account/login-password", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => accountFetch<CustomerProfile>("/api/v1/account/me"),
  updateProfile: (payload: {
    full_name?: string;
    phone?: string;
    marketing_consent?: boolean;
  }) =>
    accountFetch<CustomerProfile>("/api/v1/account/me", {
      method: "PATCH",
      body: JSON.stringify({ ...payload, consent_version: "2026-12-v1" }),
    }),
  setPassword: (newPassword: string) =>
    accountFetch<{ message: string }>("/api/v1/account/password", {
      method: "POST",
      body: JSON.stringify({ new_password: newPassword }),
    }),
  logout: () => accountFetch<{ message: string }>("/api/v1/account/logout", { method: "POST" }),
  logoutAll: () =>
    accountFetch<{ message: string }>("/api/v1/account/logout-all", { method: "POST" }),
  sessions: () => accountFetch<CustomerSessionItem[]>("/api/v1/account/sessions"),
  revokeSession: (publicId: string) =>
    accountFetch<{ message: string }>(`/api/v1/account/sessions/${encodeURIComponent(publicId)}`, {
      method: "DELETE",
    }),
  orders: () => accountFetch<CustomerOrderSummary[]>("/api/v1/account/orders"),
  addresses: () => accountFetch<CustomerAddress[]>("/api/v1/account/addresses"),
  createAddress: (payload: Omit<CustomerAddress, "id" | "country">) =>
    accountFetch<CustomerAddress>("/api/v1/account/addresses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteAddress: (id: number) =>
    accountFetch<{ message: string }>(`/api/v1/account/addresses/${id}`, { method: "DELETE" }),
  shortlists: () => accountFetch<ShortlistOut[]>("/api/v1/account/shortlists"),
  addShortlistItem: (shortlistId: number, productId: number) =>
    accountFetch<ShortlistOut>(`/api/v1/account/shortlists/${shortlistId}/items`, {
      method: "POST",
      body: JSON.stringify({ product_id: productId }),
    }),
  removeShortlistItem: (shortlistId: number, productId: number) =>
    accountFetch<ShortlistOut>(`/api/v1/account/shortlists/${shortlistId}/items/${productId}`, {
      method: "DELETE",
    }),
  toggleShortlistShare: (shortlistId: number, isPublic: boolean) =>
    accountFetch<ShortlistOut>(`/api/v1/account/shortlists/${shortlistId}/share`, {
      method: "POST",
      body: JSON.stringify({ is_public: isPublic }),
    }),
  publicShortlist: (token: string) =>
    accountFetch<ShortlistOut>(`/api/v1/account/shortlists/public/${encodeURIComponent(token)}`),
  exportData: () =>
    accountFetch<{ public_id: string; status: string; data: Record<string, unknown> }>(
      "/api/v1/account/export-data",
      { method: "POST" },
    ),
  backInStock: (productId: number, variantId: number | null, email: string) =>
    accountFetch<{ public_id: string; status: string }>("/api/v1/account/back-in-stock", {
      method: "POST",
      body: JSON.stringify({ product_id: productId, variant_id: variantId, email }),
    }),
  deleteAccount: () =>
    accountFetch<{ message: string }>("/api/v1/account/me", { method: "DELETE" }),
};
