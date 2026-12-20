"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { getApiBaseUrl } from "@/lib/api-client";

export function AdminLoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/auth/login`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim(),
          password,
          totp_code: totpCode.trim(),
        }),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "Login failed.");
        setError(txt || "Invalid credentials or authenticator code.");
        return;
      }
      router.push("/admin");
    } catch {
      setError("Could not reach the API server.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="mx-auto max-w-[460px] rounded-[2px] border border-rule bg-linen p-8 lg:p-10"
    >
      <Eyebrow>Admin access</Eyebrow>
      <h1 className="mt-3 font-display text-[42px] font-medium leading-[1.02] text-ink">
        Sign in with 2FA
      </h1>
      <p className="mt-2 font-body text-[14px] text-muted">
        Requires your Argon2id password and 6-digit authenticator code.
      </p>

      <div className="mt-6 space-y-4">
        <Input
          label="Email"
          type="email"
          required
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Input
          label="Password"
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Input
          label="Authenticator code (6 digits)"
          type="text"
          inputMode="numeric"
          maxLength={6}
          required
          placeholder="123456"
          value={totpCode}
          onChange={(e) => setTotpCode(e.target.value)}
        />
      </div>

      {error ? (
        <p role="alert" className="mt-4 font-body text-[13.5px] text-error">
          {error}
        </p>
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
        {submitting ? "Signing in..." : "Sign in"}
      </button>
    </form>
  );
}
