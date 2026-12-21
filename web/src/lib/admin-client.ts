import { API_ROUTES } from "@/lib/api-routes";
import { parseProblemDetails, type FieldValidationError } from "@/lib/error-map";
import { apiUrl } from "@/lib/urls";

const CSRF_COOKIE_NAME = "bi_admin_csrf";

export class AdminApiError extends Error {
  status: number;
  fieldErrors: FieldValidationError[];
  requestId: string | null;
  constructor(
    status: number,
    message: string,
    fieldErrors: FieldValidationError[] = [],
    requestId: string | null = null,
  ) {
    super(message);
    this.name = "AdminApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.requestId = requestId;
  }
}

export function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split(";")
    .map((p) => p.trim())
    .find((p) => p.startsWith(`${CSRF_COOKIE_NAME}=`));
  return match ? decodeURIComponent(match.slice(CSRF_COOKIE_NAME.length + 1)) : null;
}

export type AdminUser = {
  id: number;
  public_id: string;
  email: string;
  full_name: string;
  role: string;
  status: string;
  totp_enabled: boolean;
  permissions: string[];
  csrf_token?: string | null;
  last_login_at?: string | null;
};

async function doRefresh(): Promise<boolean> {
  const res = await fetch(apiUrl(API_ROUTES.adminRefresh), {
    method: "POST",
    credentials: "include",
  });
  return res.ok;
}

export async function adminFetch<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true,
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = readCsrfCookie();
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  const res = await fetch(apiUrl(path), {
    ...options,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (
    res.status === 401 &&
    retryOn401 &&
    path !== API_ROUTES.adminLogin &&
    path !== API_ROUTES.adminRefresh
  ) {
    const refreshed = await doRefresh();
    if (refreshed) {
      return adminFetch<T>(path, options, false);
    }
  }

  if (!res.ok) {
    const rawBody = await res.json().catch(() => null);
    const problem = parseProblemDetails(
      rawBody,
      res.status,
      res.headers.get("x-request-id"),
      res.headers.get("retry-after"),
    );
    throw new AdminApiError(res.status, problem.detail, problem.errors ?? [], problem.request_id);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export function adminUploadWithProgress<T>(
  path: string,
  formData: FormData,
  onProgress?: (percent: number) => void,
): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl(path), true);
    xhr.withCredentials = true;
    const csrf = readCsrfCookie();
    if (csrf) xhr.setRequestHeader("X-CSRF-Token", csrf);
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable && onProgress) {
        onProgress(Math.round((ev.loaded / ev.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText) as T);
      } else {
        let msg = `Upload failed (${xhr.status})`;
        try {
          const parsed = JSON.parse(xhr.responseText) as { detail?: string };
          if (parsed.detail) msg = parsed.detail;
        } catch {
          // ignore
        }
        reject(new AdminApiError(xhr.status, msg));
      }
    };
    xhr.onerror = () => reject(new AdminApiError(0, "Network error during upload."));
    xhr.send(formData);
  });
}

export function can(user: AdminUser | null, permission: string): boolean {
  return Boolean(user && user.permissions.includes(permission));
}

export function rupeesFromPaise(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
}
