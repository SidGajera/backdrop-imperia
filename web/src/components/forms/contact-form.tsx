"use client";

import { useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { trackMarketingEvent } from "@/lib/analytics";
import { getApiBaseUrl } from "@/lib/api-client";

type EnquiryApiResult = {
  status: string;
  reference_id: number | null;
  whatsapp_url: string;
  email_status: string;
  message: string;
};

export function ContactForm() {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("+91");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [website, setWebsite] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EnquiryApiResult | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setResult(null);

    try {
      const res = await fetch(`${getApiBaseUrl()}/api/v1/enquiries/contact`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          phone,
          email: email.trim() || undefined,
          message,
          website,
        }),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "Submission failed.");
        setError(txt || "Could not send message. Please check the fields.");
        return;
      }
      const data = (await res.json()) as EnquiryApiResult;
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "contact",
        reference_id: data.reference_id,
      });
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="relative rounded-[2px] bg-linen p-7 lg:p-9">
      <HoneypotField value={website} onChange={setWebsite} />

      <h2 className="font-display text-[32px] font-medium leading-none text-ink">
        Send a message
      </h2>

      <div className="mt-6 space-y-4">
        <Input
          label="Your name"
          required
          placeholder="Your name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Input
          label="WhatsApp number"
          required
          type="tel"
          placeholder="+91"
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
        />
        <Input
          label="Email (optional)"
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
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
            required
            rows={4}
            placeholder="Theme, size, date, or a question"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            className="w-full rounded-[2px] border border-ink bg-ivory p-4 font-body text-[16px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          />
        </div>
      </div>

      {error ? (
        <p role="alert" className="mt-4 font-body text-[13.5px] text-error">
          {error}
        </p>
      ) : null}

      {result ? (
        <div role="status" className="mt-4 rounded-[2px] border border-ink/30 bg-ivory p-4 font-body text-[14px] text-ink">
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
