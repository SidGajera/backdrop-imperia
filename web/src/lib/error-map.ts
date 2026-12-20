export type FieldValidationError = {
  field: string;
  message: string;
  type?: string;
};

export type ProblemDetails = {
  type?: string;
  title?: string;
  status: number;
  detail: string;
  code: string;
  request_id: string | null;
  errors?: FieldValidationError[];
};

const CODE_MESSAGES = {
  bad_request: "We could not process that request. Please check your details and try again.",
  unauthorized: "Please sign in to continue.",
  forbidden: "You do not have permission to perform this action.",
  csrf_invalid: "Your session token expired. Refresh the page and try again.",
  csrf_origin_blocked: "This request was blocked for security reasons. Refresh and try again.",
  not_found: "We could not find what you were looking for.",
  media_not_found: "This image is temporarily unavailable.",
  conflict: "This record already exists or conflicts with a recent change.",
  gone: "This item is no longer available.",
  payload_too_large: "The uploaded file is too large. Please use a smaller file.",
  unsupported_media_type: "That file format is not supported.",
  validation_error: "Please check the highlighted fields and try again.",
  rate_limited: "Too many requests. Please wait a moment and try again.",
  internal_error: "Something went wrong on our end. Please try again shortly.",
  service_unavailable: "Store service is temporarily unavailable. Please try again.",
  network_error: "You appear to be offline or the store could not be reached. Please try again.",
} as const;

type KnownCode = keyof typeof CODE_MESSAGES;

function lookupMessage(code: string | null | undefined): string | undefined {
  if (!code) return undefined;
  return Object.prototype.hasOwnProperty.call(CODE_MESSAGES, code)
    ? CODE_MESSAGES[code as KnownCode]
    : undefined;
}

export function mapErrorCodeToMessage(
  code: string | null | undefined,
  status: number,
  fallbackDetail?: string | null,
): string {
  if (status === 0) {
    return CODE_MESSAGES.network_error;
  }
  if (status >= 500) {
    return lookupMessage(code) ?? CODE_MESSAGES.service_unavailable;
  }
  if (code === "validation_error") {
    return CODE_MESSAGES.validation_error;
  }
  if (fallbackDetail && !/traceback|sqlalchemy|select\s+\*|syntaxerror/i.test(fallbackDetail)) {
    const clean = fallbackDetail.trim();
    if (clean.length > 0 && clean.length <= 240) {
      return clean;
    }
  }
  const mapped = lookupMessage(code);
  if (mapped) return mapped;
  if (status === 404) return CODE_MESSAGES.not_found;
  if (status === 401) return CODE_MESSAGES.unauthorized;
  if (status === 403) return CODE_MESSAGES.forbidden;
  if (status === 429) return CODE_MESSAGES.rate_limited;
  return CODE_MESSAGES.bad_request;
}

export function defaultCodeForStatus(status: number): string {
  if (status === 0) return "network_error";
  if (status === 400) return "bad_request";
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 404) return "not_found";
  if (status === 409) return "conflict";
  if (status === 410) return "gone";
  if (status === 422) return "validation_error";
  if (status === 429) return "rate_limited";
  if (status === 503) return "service_unavailable";
  if (status >= 500) return "internal_error";
  return `http_${status}`;
}

export function parseProblemDetails(
  rawBody: unknown,
  status: number,
  headerRequestId: string | null,
): ProblemDetails {
  if (rawBody && typeof rawBody === "object") {
    const obj = rawBody as Record<string, unknown>;
    const code =
      typeof obj.code === "string" && obj.code.trim()
        ? obj.code.trim()
        : defaultCodeForStatus(status);
    const reqId =
      typeof obj.request_id === "string" && obj.request_id.trim()
        ? obj.request_id.trim()
        : headerRequestId;
    const rawDetail = typeof obj.detail === "string" ? obj.detail : null;
    const errors = Array.isArray(obj.errors)
      ? obj.errors
          .filter(
            (e): e is Record<string, unknown> =>
              Boolean(e && typeof e === "object" && typeof (e as Record<string, unknown>).message === "string"),
          )
          .map((e) => ({
            field: typeof e.field === "string" ? e.field : "request",
            message: String(e.message),
            type: typeof e.type === "string" ? e.type : undefined,
          }))
      : undefined;

    return {
      type: typeof obj.type === "string" ? obj.type : undefined,
      title: typeof obj.title === "string" ? obj.title : undefined,
      status,
      detail: mapErrorCodeToMessage(code, status, rawDetail),
      code,
      request_id: reqId ?? null,
      errors: errors && errors.length > 0 ? errors : undefined,
    };
  }

  const fallbackText = typeof rawBody === "string" ? rawBody : null;
  const code = defaultCodeForStatus(status);
  return {
    status,
    code,
    detail: mapErrorCodeToMessage(code, status, fallbackText),
    request_id: headerRequestId,
  };
}
