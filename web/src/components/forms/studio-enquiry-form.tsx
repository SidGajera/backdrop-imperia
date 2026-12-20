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

export function StudioEnquiryForm({ defaultTier = "6 themes" }: { defaultTier?: string }) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("+91");
  const [studioName, setStudioName] = useState("");
  const [city, setCity] = useState("");
  const [setTier, setSetTier] = useState(defaultTier);
  const [floorSizes, setFloorSizes] = useState("");
  const [themesNotes, setThemesNotes] = useState("");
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
      const res = await fetch(`${getApiBaseUrl()}/api/v1/enquiries/studio`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          phone,
          studio_name: studioName.trim() || undefined,
          city: city.trim() || undefined,
          set_tier: setTier,
          floor_sizes: floorSizes.trim() || undefined,
          themes_notes: themesNotes.trim() || undefined,
          website,
        }),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "Submission failed.");
        setError(txt || "Could not submit your enquiry. Please check the fields.");
        return;
      }
      const data = (await res.json()) as EnquiryApiResult;
      setResult(data);
      void trackMarketingEvent("generate_lead", {
        lead_type: "studio_set",
        set_tier: setTier,
        reference_id: data.reference_id,
      });
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="relative space-y-4 rounded-[2px] bg-linen p-7 lg:p-8">
      <HoneypotField value={website} onChange={setWebsite} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Studio name (optional)"
          placeholder="Your studio"
          value={studioName}
          onChange={(event) => setStudioName(event.target.value)}
        />
        <Input
          label="City"
          placeholder="Surat"
          value={city}
          onChange={(event) => setCity(event.target.value)}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="studio-set-tier" className="font-body text-[13.5px] font-medium text-ink">
            Set size
          </label>
          <select
            id="studio-set-tier"
            value={setTier}
            onChange={(event) => setSetTier(event.target.value)}
            className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory px-4 font-body text-[16px] text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            <option value="3 themes">Starter (3 themes)</option>
            <option value="6 themes">Working studio (6 themes)</option>
            <option value="12 themes">Full floor (12 themes)</option>
          </select>
        </div>
        <Input
          label="Floor / wall sizes"
          placeholder="e.g. 8x8 and 8x10 ft"
          value={floorSizes}
          onChange={(event) => setFloorSizes(event.target.value)}
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="studio-themes-notes" className="font-body text-[13.5px] font-medium text-ink">
          Themes you want
        </label>
        <textarea
          id="studio-themes-notes"
          rows={3}
          placeholder="Newborn boho, Jungle safari, Maternity taupe..."
          value={themesNotes}
          onChange={(event) => setThemesNotes(event.target.value)}
          className="w-full rounded-[2px] border border-ink bg-ivory p-4 font-body text-[16px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
        />
      </div>

      {error ? (
        <p role="alert" className="font-body text-[13.5px] text-error">
          {error}
        </p>
      ) : null}

      {result ? (
        <div role="status" className="rounded-[2px] border border-ink/30 bg-ivory p-4 font-body text-[14px] text-ink">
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
