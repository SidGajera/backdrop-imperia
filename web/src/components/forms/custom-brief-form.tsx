"use client";

import { useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { trackMarketingEvent } from "@/lib/analytics";
import { getApiBaseUrl } from "@/lib/api-client";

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

type EnquiryApiResult = {
  status: string;
  reference_id: number | null;
  whatsapp_url: string;
  email_status: string;
  message: string;
};

export function CustomBriefForm() {
  const [themeOrDesign, setThemeOrDesign] = useState<string>(THEME_OPTIONS[0]);
  const [widthFt, setWidthFt] = useState("8");
  const [heightFt, setHeightFt] = useState("8");
  const [shootDate, setShootDate] = useState("");
  const [city, setCity] = useState("Surat");
  const [phone, setPhone] = useState("+91");
  const [name, setName] = useState("");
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
      const res = await fetch(`${getApiBaseUrl()}/api/v1/enquiries/custom`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim() || undefined,
          phone,
          theme_or_design: themeOrDesign,
          width_ft: widthFt,
          height_ft: heightFt,
          shoot_date: shootDate.trim() || undefined,
          city,
          website,
        }),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "Submission failed.");
        setError(txt || "Could not send your brief. Please check the fields.");
        return;
      }
      const data = (await res.json()) as EnquiryApiResult;
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "custom_size",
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
            value={themeOrDesign}
            onChange={(event) => setThemeOrDesign(event.target.value)}
            className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory px-4 font-body text-[15px] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            {THEME_OPTIONS.map((theme) => (
              <option key={theme} value={theme}>
                {theme}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input
            label="Width (ft)"
            required
            inputMode="decimal"
            value={widthFt}
            onChange={(event) => setWidthFt(event.target.value)}
          />
          <Input
            label="Height (ft)"
            required
            inputMode="decimal"
            value={heightFt}
            onChange={(event) => setHeightFt(event.target.value)}
          />
        </div>

        <Input
          label="Shoot date"
          placeholder="For example 20 December"
          value={shootDate}
          onChange={(event) => setShootDate(event.target.value)}
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            label="City"
            required
            value={city}
            onChange={(event) => setCity(event.target.value)}
          />
          <Input
            label="WhatsApp number"
            required
            type="tel"
            placeholder="+91"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
          />
        </div>

        <Input
          label="Your name (optional)"
          placeholder="Your name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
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

      <p className="mt-3 text-center font-body text-[12.5px] text-muted">
        No payment now. You approve the price first.
      </p>
    </form>
  );
}
