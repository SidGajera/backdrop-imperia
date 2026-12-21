"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { ApiError, confirmNewsletter, subscribeNewsletter } from "@/lib/api-client";

export function NewsletterForm({ tone = "light" }: { tone?: "light" | "dark" }) {
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("newsletter_token");
    if (!token) return;
    let cancelled = false;
    confirmNewsletter(token)
      .then((res) => {
        if (!cancelled) setMessage(res.message);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Could not confirm subscription.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!email.trim()) {
      setError("Enter your email address.");
      return;
    }
    if (!consent) {
      setError("Please tick the permission checkbox before subscribing.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await subscribeNewsletter({ email: email.trim(), consent, website });
      setMessage(res.message);
      setEmail("");
      setConsent(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not subscribe right now.");
    } finally {
      setSubmitting(false);
    }
  }

  const textMuted = tone === "dark" ? "text-ivory/80" : "text-muted";
  const textMain = tone === "dark" ? "text-ivory" : "text-ink";

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-3">
      <HoneypotField value={website} onChange={setWebsite} />
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          type="email"
          name="newsletter_email"
          aria-label="Email address for new design updates"
          placeholder="you@studio.com"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="bg-ivory text-ink"
        />
        <button
          type="submit"
          disabled={submitting}
          className={buttonClasses({
            variant: tone === "dark" ? "outline" : "primary",
            size: "compact",
            className:
              tone === "dark"
                ? "min-h-[44px] shrink-0 border-gold-light text-ivory hover:bg-gold-light hover:text-ink"
                : "min-h-[44px] shrink-0",
          })}
        >
          {submitting ? "Sending..." : "Subscribe"}
        </button>
      </div>

      <label className={`flex cursor-pointer items-start gap-2 font-body text-[12.5px] leading-snug ${textMuted}`}>
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          className="mt-0.5 h-4 w-4 shrink-0 accent-gold"
        />
        <span>
          Yes, email me new backdrop drops and studio guides (double opt-in). See{" "}
          <Link href="/policies#privacy" className={`underline underline-offset-2 ${textMain}`}>
            Privacy policy
          </Link>
          .
        </span>
      </label>

      {message ? (
        <p role="status" className={`font-body text-[13px] ${tone === "dark" ? "text-gold-light" : "text-ink"}`}>
          {message}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className={`font-body text-[13px] ${tone === "dark" ? "text-[#FCA5A5]" : "text-error"}`}>
          {error}
        </p>
      ) : null}
    </form>
  );
}
