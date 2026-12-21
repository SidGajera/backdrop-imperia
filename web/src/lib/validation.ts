import { z } from "zod";
import type { ApiError } from "@/lib/api-client";

const BARE_PREFIXES = new Set(["", "+", "+91", "91", "0"]);

export function normalizeIndianPhone(raw: string): string | null {
  const compact = raw.trim().replace(/[\s\-().]+/g, "");
  if (BARE_PREFIXES.has(compact)) return null;
  let digits = compact;
  if (compact.startsWith("+91")) {
    digits = compact.slice(3);
  } else if (compact.startsWith("91") && compact.length === 12) {
    digits = compact.slice(2);
  } else if (compact.startsWith("0") && compact.length === 11) {
    digits = compact.slice(1);
  }
  if (!/^\d{10}$/.test(digits)) return null;
  if (!/^[6-9]/.test(digits)) return null;
  return `+91${digits}`;
}

export const indianPhoneSchema = z
  .string()
  .transform((val) => val.trim())
  .superRefine((val, ctx) => {
    const compact = val.replace(/[\s\-().]+/g, "");
    if (BARE_PREFIXES.has(compact)) {
      ctx.addIssue({
        code: "custom",
        message: "Enter your 10 digit WhatsApp number.",
      });
      return;
    }
    const normalized = normalizeIndianPhone(val);
    if (!normalized) {
      let digits = compact;
      if (compact.startsWith("+91")) digits = compact.slice(3);
      else if (compact.startsWith("91") && compact.length === 12) digits = compact.slice(2);
      else if (compact.startsWith("0") && compact.length === 11) digits = compact.slice(1);
      ctx.addIssue({
        code: "custom",
        message: /^\d{10}$/.test(digits)
          ? "Enter a valid 10 digit Indian mobile number starting with 6, 7, 8 or 9."
          : "Enter your 10 digit WhatsApp number.",
      });
    }
  })
  .transform((val) => normalizeIndianPhone(val) ?? val);

export const optionalEmailSchema = z
  .string()
  .optional()
  .transform((v) => (v ?? "").trim())
  .refine(
    (v) => v === "" || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v),
    "Enter a valid email address.",
  );

export const pinCodeSchema = z
  .string()
  .transform((v) => v.replace(/[\s-]+/g, ""))
  .refine((v) => /^\d{6}$/.test(v), "Enter a valid 6 digit Indian PIN code.");

export function dimensionFtSchema(label: string) {
  return z
    .string()
    .transform((v) => v.trim().toLowerCase().replace(/ft$/, "").trim())
    .superRefine((v, ctx) => {
      const n = Number(v);
      if (!v || !Number.isFinite(n) || n <= 0) {
        ctx.addIssue({
          code: "custom",
          message: `Enter a valid positive number for ${label} (in feet).`,
        });
        return;
      }
      if (n > 50) {
        ctx.addIssue({
          code: "custom",
          message: `${label} must be between 1 and 50 feet.`,
        });
      }
    });
}

export const shootDateSchema = z
  .string()
  .optional()
  .transform((v) => (v ?? "").trim())
  .refine((v) => {
    if (!v || !/^\d{4}-\d{2}-\d{2}$/.test(v)) return true;
    const todayIso = new Date().toISOString().slice(0, 10);
    return v >= todayIso;
  }, "Shoot date cannot be in the past.");

export const contactFormSchema = z.object({
  name: z.string().trim().min(2, "Enter your name (at least 2 characters).").max(160),
  phone: indianPhoneSchema,
  email: optionalEmailSchema,
  message: z
    .string()
    .trim()
    .min(4, "Write a short message (at least 4 characters).")
    .max(2000),
});

export const studioEnquirySchema = z.object({
  name: z.string().trim().min(2, "Enter your name (at least 2 characters).").max(160),
  phone: indianPhoneSchema,
  studio_name: z.string().trim().max(160).optional(),
  city: z.string().trim().max(100).optional(),
  set_tier: z.string().trim().min(1, "Select a studio set size.").max(32),
  floor_sizes: z.string().trim().max(500).optional(),
  themes_notes: z.string().trim().max(1000).optional(),
});

export const customBriefSchema = z.object({
  name: z.string().trim().max(160).optional(),
  phone: indianPhoneSchema,
  theme_or_design: z.string().trim().min(2, "Choose a theme or design.").max(200),
  width_ft: dimensionFtSchema("Width"),
  height_ft: dimensionFtSchema("Height"),
  shoot_date: shootDateSchema,
  city: z.string().trim().min(2, "Enter your city.").max(100),
});

export const checkoutFormSchema = z.object({
  customer_name: z.string().trim().min(2, "Enter your full name.").max(160),
  customer_phone: indianPhoneSchema,
  customer_email: optionalEmailSchema,
  address_line1: z.string().trim().min(4, "Enter your street address.").max(255),
  city: z.string().trim().min(2, "Enter your city.").max(100),
  state: z.string().trim().min(2, "Enter your state.").max(100),
  pin_code: pinCodeSchema,
  gstin: z
    .string()
    .optional()
    .transform((v) => (v ?? "").trim().toUpperCase())
    .refine(
      (v) => v === "" || /^[0-9A-Z]{15}$/.test(v),
      "GSTIN must be 15 letters and digits (or leave blank).",
    ),
});

export type FieldErrorsMap = Record<string, string>;

export function extractZodFieldErrors(result: {
  error: { issues: Array<{ path: PropertyKey[]; message: string }> };
}): FieldErrorsMap {
  const map: FieldErrorsMap = {};
  for (const issue of result.error.issues) {
    const key = String(issue.path[0] ?? "form");
    if (!map[key]) {
      map[key] = issue.message;
    }
  }
  return map;
}

export function extractApiFieldErrors(err: ApiError): FieldErrorsMap {
  const map: FieldErrorsMap = {};
  for (const fe of err.fieldErrors) {
    const cleanField = fe.field.replace(/^(body|query|path)\./, "");
    if (!map[cleanField]) {
      map[cleanField] = fe.message;
    }
  }
  return map;
}

export function focusFirstInvalidField(
  form: HTMLFormElement | null,
  fieldErrors: FieldErrorsMap,
): void {
  if (!form) return;
  const firstKey = Object.keys(fieldErrors)[0];
  if (!firstKey) return;
  const target = form.querySelector<HTMLElement>(
    `[name="${firstKey}"], [data-field="${firstKey}"]`,
  );
  if (target) {
    target.focus();
  }
}
