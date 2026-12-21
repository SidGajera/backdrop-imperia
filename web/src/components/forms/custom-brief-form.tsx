"use client";

import { useRef, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { trackMarketingEvent } from "@/lib/analytics";
import { ApiError, submitCustomBrief, type EnquiryApiResult } from "@/lib/api-client";
import {
  customBriefSchema,
  extractApiFieldErrors,
  extractZodFieldErrors,
  focusFirstInvalidField,
  type FieldErrorsMap,
} from "@/lib/validation";

const THEME_OPTIONS = [
  "Jungle Safari",
  "Newborn Boho",
  "Barbie House",
  "Fairytale Castle",
  "Balloon Arch",
  "Beach Day",
  "Traditional Jharokha",
  "Studio Curtain",
  "Watercolour Rainbow",
  "Rainbow Birthday",
  "Maternity Taupe",
  "Festive Marigold Arch",
  "Custom design (I will share reference)",
] as const;

export function CustomBriefForm() {
  const formRef = useRef<HTMLFormElement>(null);
  const [themeOrDesign, setThemeOrDesign] = useState<string>(THEME_OPTIONS[0]);
  const [widthFt, setWidthFt] = useState("8");
  const [heightFt, setHeightFt] = useState("8");
  const [shootDate, setShootDate] = useState("");
  const [city, setCity] = useState("Surat");
  const [phone, setPhone] = useState("+91");
  const [name, setName] = useState("");
  const [website, setWebsite] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<FormErrorState | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorsMap>({});
  const [result, setResult] = useState<EnquiryApiResult | null>(null);
  const todayIso = new Date().toISOString().slice(0, 10);

  function clearField(field: string) {
    if (fieldErrors[field]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[field];
        return next;
      });
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setFormError(null);
    setResult(null);

    const parsed = customBriefSchema.safeParse({
      name,
      phone,
      theme_or_design: themeOrDesign,
      width_ft: widthFt,
      height_ft: heightFt,
      shoot_date: shootDate,
      city,
    });
    if (!parsed.success) {
      const errs = extractZodFieldErrors(parsed);
      setFieldErrors(errs);
      setFormError({ summary: "Please check the highlighted fields and try again." });
      focusFirstInvalidField(formRef.current, errs);
      return;
    }

    setFieldErrors({});
    setSubmitting(true);
    try {
      const data = await submitCustomBrief({
        name: parsed.data.name || undefined,
        phone: parsed.data.phone,
        theme_or_design: parsed.data.theme_or_design,
        width_ft: parsed.data.width_ft,
        height_ft: parsed.data.height_ft,
        shoot_date: parsed.data.shoot_date || undefined,
        city: parsed.data.city,
        website,
      });
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "custom_size",
        reference_id: data.reference_id,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        const apiFields = extractApiFieldErrors(err);
        if (Object.keys(apiFields).length > 0) {
          setFieldErrors(apiFields);
          focusFirstInvalidField(formRef.current, apiFields);
        }
        setFormError({ summary: err.message, requestId: err.requestId, status: err.status });
      } else {
        setFormError({ summary: "Something went wrong. Please try again." });
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      ref={formRef}
      noValidate
      onSubmit={handleSubmit}
      className="relative rounded-[2px] bg-linen p-7 lg:p-9"
    >
      <HoneypotField value={website} onChange={setWebsite} />

      <h2 className="font-display text-[32px] font-medium leading-none text-ink">
        Your brief
      </h2>

      <div className="mt-6 space-y-4">
        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="custom-theme-select"
            className="font-body text-[13.5px] font-medium text-ink"
          >
            Theme or design
          </label>
          <select
            id="custom-theme-select"
            name="theme_or_design"
            value={themeOrDesign}
            aria-invalid={fieldErrors.theme_or_design ? true : undefined}
            onChange={(event) => {
              setThemeOrDesign(event.target.value);
              clearField("theme_or_design");
            }}
            className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory px-4 font-body text-[16px] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            {THEME_OPTIONS.map((theme) => (
              <option key={theme} value={theme}>
                {theme}
              </option>
            ))}
          </select>
          {fieldErrors.theme_or_design ? (
            <p role="alert" className="font-body text-[13px] text-error">
              {fieldErrors.theme_or_design}
            </p>
          ) : null}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input
            name="width_ft"
            label="Width (ft)"
            required
            inputMode="decimal"
            value={widthFt}
            error={fieldErrors.width_ft}
            onChange={(event) => {
              setWidthFt(event.target.value);
              clearField("width_ft");
            }}
          />
          <Input
            name="height_ft"
            label="Height (ft)"
            required
            inputMode="decimal"
            value={heightFt}
            error={fieldErrors.height_ft}
            onChange={(event) => {
              setHeightFt(event.target.value);
              clearField("height_ft");
            }}
          />
        </div>

        <Input
          name="shoot_date"
          label="Shoot date (optional)"
          type="date"
          min={todayIso}
          value={shootDate}
          error={fieldErrors.shoot_date}
          onChange={(event) => {
            setShootDate(event.target.value);
            clearField("shoot_date");
          }}
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            name="city"
            label="City"
            required
            autoComplete="address-level2"
            value={city}
            error={fieldErrors.city}
            onChange={(event) => {
              setCity(event.target.value);
              clearField("city");
            }}
          />
          <Input
            name="phone"
            label="WhatsApp number"
            required
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            placeholder="+91 98765 43210"
            value={phone}
            error={fieldErrors.phone}
            onChange={(event) => {
              setPhone(event.target.value);
              clearField("phone");
            }}
          />
        </div>

        <Input
          name="name"
          label="Your name (optional)"
          autoComplete="name"
          placeholder="Your name"
          value={name}
          error={fieldErrors.name}
          onChange={(event) => {
            setName(event.target.value);
            clearField("name");
          }}
        />
      </div>

      {formError ? (
        <div className="mt-4">
          <FormErrorSummary error={formError} />
        </div>
      ) : null}

      {result ? (
        <div
          role="status"
          className="mt-4 rounded-[2px] border border-ink/30 bg-ivory p-4 font-body text-[14px] text-ink"
        >
          <p className="font-medium">{result.message}</p>
          {result.reference_id ? (
            <p className="mt-1 text-[13px] text-muted">Brief #{result.reference_id}</p>
          ) : null}
          <a
            href={result.whatsapp_url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 inline-flex font-medium text-ink underline underline-offset-4 hover:text-gold-text"
          >
            Continue on WhatsApp
          </a>
        </div>
      ) : null}

      <button
        type="submit"
        disabled={submitting}
        className={buttonClasses({
          variant: "primary",
          size: "md",
          fullWidth: true,
          className: "mt-6",
        })}
      >
        {submitting ? "Sending..." : "Send this brief on WhatsApp"}
      </button>
    </form>
  );
}
