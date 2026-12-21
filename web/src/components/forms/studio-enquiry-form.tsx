"use client";

import { useRef, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { trackMarketingEvent } from "@/lib/analytics";
import { ApiError, submitStudioEnquiry, type EnquiryApiResult } from "@/lib/api-client";
import {
  extractApiFieldErrors,
  extractZodFieldErrors,
  focusFirstInvalidField,
  studioEnquirySchema,
  type FieldErrorsMap,
} from "@/lib/validation";

export function StudioEnquiryForm({ defaultTier = "6 themes" }: { defaultTier?: string }) {
  const formRef = useRef<HTMLFormElement>(null);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("+91");
  const [studioName, setStudioName] = useState("");
  const [city, setCity] = useState("");
  const [setTier, setSetTier] = useState(defaultTier);
  const [floorSizes, setFloorSizes] = useState("");
  const [themesNotes, setThemesNotes] = useState("");
  const [website, setWebsite] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<FormErrorState | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorsMap>({});
  const [result, setResult] = useState<EnquiryApiResult | null>(null);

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

    const parsed = studioEnquirySchema.safeParse({
      name,
      phone,
      studio_name: studioName,
      city,
      set_tier: setTier,
      floor_sizes: floorSizes,
      themes_notes: themesNotes,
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
      const data = await submitStudioEnquiry({
        name: parsed.data.name,
        phone: parsed.data.phone,
        studio_name: parsed.data.studio_name || undefined,
        city: parsed.data.city || undefined,
        set_tier: parsed.data.set_tier,
        floor_sizes: parsed.data.floor_sizes || undefined,
        themes_notes: parsed.data.themes_notes || undefined,
        website,
      });
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "studio_set",
        set_tier: setTier,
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
      className="relative space-y-4 rounded-[2px] bg-linen p-7 lg:p-8"
    >
      <HoneypotField value={website} onChange={setWebsite} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          name="name"
          label="Your name"
          required
          autoComplete="name"
          placeholder="Your name"
          value={name}
          error={fieldErrors.name}
          onChange={(event) => {
            setName(event.target.value);
            clearField("name");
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

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          name="studio_name"
          label="Studio name (optional)"
          placeholder="Your studio"
          value={studioName}
          error={fieldErrors.studio_name}
          onChange={(event) => {
            setStudioName(event.target.value);
            clearField("studio_name");
          }}
        />
        <Input
          name="city"
          label="City"
          autoComplete="address-level2"
          placeholder="Surat"
          value={city}
          error={fieldErrors.city}
          onChange={(event) => {
            setCity(event.target.value);
            clearField("city");
          }}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="studio-set-tier" className="font-body text-[13.5px] font-medium text-ink">
            Set size
          </label>
          <select
            id="studio-set-tier"
            name="set_tier"
            value={setTier}
            onChange={(event) => {
              setSetTier(event.target.value);
              clearField("set_tier");
            }}
            className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory px-4 font-body text-[16px] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            <option value="3 themes">Starter (3 themes)</option>
            <option value="6 themes">Working studio (6 themes)</option>
            <option value="12 themes">Full floor (12 themes)</option>
          </select>
        </div>
        <Input
          name="floor_sizes"
          label="Floor / wall sizes"
          placeholder="e.g. 8x8 and 8x10 ft"
          value={floorSizes}
          error={fieldErrors.floor_sizes}
          onChange={(event) => {
            setFloorSizes(event.target.value);
            clearField("floor_sizes");
          }}
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="studio-themes-notes" className="font-body text-[13.5px] font-medium text-ink">
          Themes you want
        </label>
        <textarea
          id="studio-themes-notes"
          name="themes_notes"
          rows={3}
          placeholder="Newborn boho, Jungle safari, Maternity taupe..."
          value={themesNotes}
          onChange={(event) => {
            setThemesNotes(event.target.value);
            clearField("themes_notes");
          }}
          className="w-full rounded-[2px] border border-ink bg-ivory p-4 font-body text-[16px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        />
      </div>

      {formError ? <FormErrorSummary error={formError} /> : null}

      {result ? (
        <div
          role="status"
          className="rounded-[2px] border border-ink/30 bg-ivory p-4 font-body text-[14px] text-ink"
        >
          <p className="font-medium">{result.message}</p>
          {result.reference_id ? (
            <p className="mt-1 text-[13px] text-muted">Reference #{result.reference_id}</p>
          ) : null}
          <a
            href={result.whatsapp_url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 inline-flex font-medium text-ink underline underline-offset-4 hover:text-gold-text"
          >
            Open this enquiry on WhatsApp
          </a>
        </div>
      ) : null}

      <button
        type="submit"
        disabled={submitting}
        className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
      >
        {submitting ? "Sending..." : "Send studio enquiry"}
      </button>
    </form>
  );
}
