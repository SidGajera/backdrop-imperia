"use client";

import { useRef, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { trackMarketingEvent } from "@/lib/analytics";
import { ApiError, submitContactMessage, type EnquiryApiResult } from "@/lib/api-client";
import {
  contactFormSchema,
  extractApiFieldErrors,
  extractZodFieldErrors,
  focusFirstInvalidField,
  type FieldErrorsMap,
} from "@/lib/validation";

export function ContactForm() {
  const formRef = useRef<HTMLFormElement>(null);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("+91");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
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

    const parsed = contactFormSchema.safeParse({ name, phone, email, message });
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
      const data = await submitContactMessage({
        name: parsed.data.name,
        phone: parsed.data.phone,
        email: parsed.data.email || undefined,
        message: parsed.data.message,
        website,
      });
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "contact",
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
        Send a message
      </h2>

      <div className="mt-6 space-y-4">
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
        <Input
          name="email"
          label="Email (optional)"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          error={fieldErrors.email}
          onChange={(event) => {
            setEmail(event.target.value);
            clearField("email");
          }}
        />
        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="contact-message-input"
            className="font-body text-[13.5px] font-medium text-ink"
          >
            How can we help?
          </label>
          <textarea
            id="contact-message-input"
            name="message"
            required
            rows={4}
            aria-invalid={fieldErrors.message ? true : undefined}
            aria-describedby={fieldErrors.message ? "contact-message-error" : undefined}
            placeholder="Theme, size, date, or a question"
            value={message}
            onChange={(event) => {
              setMessage(event.target.value);
              clearField("message");
            }}
            className={`w-full rounded-[2px] border bg-ivory p-4 font-body text-[16px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text ${
              fieldErrors.message ? "border-error" : "border-ink"
            }`}
          />
          {fieldErrors.message ? (
            <p id="contact-message-error" role="alert" className="font-body text-[13px] text-error">
              {fieldErrors.message}
            </p>
          ) : null}
        </div>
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
            <p className="mt-1 text-[13px] text-muted">Message #{result.reference_id}</p>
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
        {submitting ? "Sending..." : "Send on WhatsApp"}
      </button>
    </form>
  );
}
