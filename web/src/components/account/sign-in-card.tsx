"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { HoneypotField } from "@/components/ui/honeypot-field";
import { Input } from "@/components/ui/input";
import { AccountApiError, accountApi } from "@/lib/account-client";

export function SignInCard({
  redirectTo = "/account",
  onSuccess,
  compact = false,
}: {
  redirectTo?: string;
  onSuccess?: () => void;
  compact?: boolean;
}) {
  const router = useRouter();
  const params = useSearchParams();
  const magicToken = params.get("token");

  const [mode, setMode] = useState<"code" | "password">("code");
  const [step, setStep] = useState<"email" | "otp">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [marketingConsent, setMarketingConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [resendLeft, setResendLeft] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<FormErrorState | null>(null);

  useEffect(() => {
    if (!magicToken) return;
    let active = true;
    accountApi
      .verifyMagicLink(magicToken)
      .then(() => {
        if (!active) return;
        if (onSuccess) onSuccess();
        else router.replace(redirectTo);
      })
      .catch((err) => {
        if (active) {
          setError({
            summary:
              err instanceof AccountApiError
                ? err.message
                : "This sign-in link expired. Please request a new code.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, [magicToken, onSuccess, redirectTo, router]);

  useEffect(() => {
    if (resendLeft <= 0) return;
    const t = window.setTimeout(() => setResendLeft((v) => Math.max(0, v - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [resendLeft]);

  async function handleRequestCode(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError(null);
    setNotice(null);
    const trimmed = email.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmed)) {
      setError({ summary: "Enter a valid email address." });
      return;
    }
    setBusy(true);
    try {
      const res = await accountApi.requestCode(trimmed, marketingConsent, website);
      setNotice(res.message);
      setStep("otp");
      setResendLeft(60);
    } catch (err) {
      setError({
        summary: err instanceof AccountApiError ? err.message : "Could not send OTP.",
        requestId: err instanceof AccountApiError ? err.requestId : null,
        status: err instanceof AccountApiError ? err.status : undefined,
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyCode(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError(null);
    const digits = code.replace(/\D/g, "");
    if (digits.length !== 6) {
      setError({ summary: "Enter the 6 digit code from your email." });
      return;
    }
    setBusy(true);
    try {
      await accountApi.verifyCode(email.trim(), digits, marketingConsent);
      if (onSuccess) onSuccess();
      else router.replace(redirectTo);
    } catch (err) {
      setError({
        summary: err instanceof AccountApiError ? err.message : "Could not verify your code.",
        requestId: err instanceof AccountApiError ? err.requestId : null,
        status: err instanceof AccountApiError ? err.status : undefined,
      });
    } finally {
      setBusy(false);
    }
  }

  async function handlePasswordLogin(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError(null);
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()) || password.length < 8) {
      setError({ summary: "Enter your email and password (at least 8 characters)." });
      return;
    }
    setBusy(true);
    try {
      await accountApi.loginPassword(email.trim(), password);
      if (onSuccess) onSuccess();
      else router.replace(redirectTo);
    } catch (err) {
      setError({
        summary: err instanceof AccountApiError ? err.message : "Incorrect email or password.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={
        compact
          ? "w-full"
          : "mx-auto max-w-[460px] rounded-[2px] border border-rule bg-linen p-7 sm:p-9"
      }
    >
      <div className="mb-6 flex gap-2 border-b border-rule pb-3">
        <button
          type="button"
          onClick={() => {
            setMode("code");
            setError(null);
          }}
          className={`min-h-[44px] flex-1 rounded-[2px] px-3 font-body text-[14px] font-medium transition-colors ${
            mode === "code" ? "bg-ink text-ivory" : "text-ink hover:bg-ivory"
          }`}
        >
          Email OTP
        </button>
        <button
          type="button"
          onClick={() => {
            setMode("password");
            setError(null);
          }}
          className={`min-h-[44px] flex-1 rounded-[2px] px-3 font-body text-[14px] font-medium transition-colors ${
            mode === "password" ? "bg-ink text-ivory" : "text-ink hover:bg-ivory"
          }`}
        >
          Password
        </button>
      </div>

      {mode === "code" && step === "email" ? (
        <form onSubmit={handleRequestCode} noValidate className="relative space-y-4">
          <HoneypotField value={website} onChange={setWebsite} />
          <Input
            name="email"
            label="Email address"
            type="email"
            autoComplete="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <label className="flex min-h-[44px] cursor-pointer items-start gap-3 font-body text-[13.5px] leading-[1.5] text-ink">
            <input
              type="checkbox"
              checked={marketingConsent}
              onChange={(e) => setMarketingConsent(e.target.checked)}
              className="mt-1 h-4 w-4 shrink-0 accent-ink"
            />
            <span>
              Send me occasional new backdrop releases and studio tips. (Optional)
            </span>
          </label>
          <p className="font-body text-[12.5px] leading-[1.5] text-muted">
            No password needed. We email a one-time 6 digit OTP and link. See our{" "}
            <Link href="/policies" className="underline underline-offset-4 hover:text-ink">
              Privacy Policy
            </Link>
            .
          </p>
          {error ? <FormErrorSummary error={error} /> : null}
          <button
            type="submit"
            disabled={busy}
            className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
          >
            {busy ? "Sending OTP..." : "Send OTP"}
          </button>
        </form>
      ) : null}

      {mode === "code" && step === "otp" ? (
        <form onSubmit={handleVerifyCode} noValidate className="space-y-4">
          {notice ? (
            <p role="status" className="rounded-[2px] border border-rule bg-ivory p-3 font-body text-[13.5px] text-ink">
              {notice}
            </p>
          ) : null}
          <Input
            name="code"
            label="6 digit OTP"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="123456"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
          />
          {error ? <FormErrorSummary error={error} /> : null}
          <button
            type="submit"
            disabled={busy}
            className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
          >
            {busy ? "Checking OTP..." : "Sign in"}
          </button>
          <div className="flex items-center justify-between gap-2 pt-1 font-body text-[13px]">
            <button
              type="button"
              onClick={() => {
                setStep("email");
                setCode("");
                setError(null);
              }}
              className="min-h-[44px] text-ink underline underline-offset-4"
            >
              Change email
            </button>
            <button
              type="button"
              disabled={resendLeft > 0 || busy}
              onClick={(e) => void handleRequestCode(e)}
              className="min-h-[44px] text-ink underline underline-offset-4 disabled:opacity-50"
            >
              {resendLeft > 0 ? `Resend OTP in ${resendLeft}s` : "Resend OTP"}
            </button>
          </div>
        </form>
      ) : null}

      {mode === "password" ? (
        <form onSubmit={handlePasswordLogin} noValidate className="space-y-4">
          <Input
            name="email"
            label="Email address"
            type="email"
            autoComplete="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Input
            name="password"
            label="Password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error ? <FormErrorSummary error={error} /> : null}
          <button
            type="submit"
            disabled={busy}
            className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
          >
            {busy ? "Signing in..." : "Sign in with password"}
          </button>
        </form>
      ) : null}
    </div>
  );
}
