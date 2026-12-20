"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { adminFetch, AdminApiError, type AdminUser } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";

export function AdminLoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password || !totpCode.trim()) {
      setError("Enter your email, password, and 6-digit code or recovery code.");
      return;
    }
    setSubmitting(true);
    try {
      await adminFetch<AdminUser>(API_ROUTES.adminLogin, {
        method: "POST",
        body: JSON.stringify({
          email: email.trim(),
          password,
          totp_code: totpCode.trim(),
        }),
      });
      router.push(ROUTES.admin);
      router.refresh();
    } catch (err) {
      if (err instanceof AdminApiError) {
        setError(err.message);
      } else {
        setError("Unable to reach the server. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-[2px] border border-rule bg-white p-7 shadow-sm sm:p-8">
      <Eyebrow>Admin access</Eyebrow>
      <h1 className="mt-2 font-display text-4xl leading-tight text-ink">Sign in</h1>
      <p className="mt-2 text-sm text-muted">
        Enter your admin credentials plus your 6-digit authenticator code (or a one-time recovery
        code).
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
        <div>
          <label htmlFor="admin-email" className="mb-1.5 block text-sm font-medium text-ink">
            Email
          </label>
          <Input
            id="admin-email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
        </div>

        <div>
          <label htmlFor="admin-password" className="mb-1.5 block text-sm font-medium text-ink">
            Password
          </label>
          <Input
            id="admin-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="admin-totp" className="mb-1.5 block text-sm font-medium text-ink">
            Authenticator or recovery code
          </label>
          <Input
            id="admin-totp"
            type="text"
            inputMode="text"
            autoComplete="one-time-code"
            required
            value={totpCode}
            onChange={(e) => setTotpCode(e.target.value)}
            placeholder="123456 or ABCD-EFGH"
          />
        </div>

        {error ? (
          <p
            role="alert"
            className="rounded-[2px] border border-error/30 bg-[#FEF2F2] px-3 py-2 text-sm text-error"
          >
            {error}
          </p>
        ) : null}

        <button
          type="submit"
          disabled={submitting}
          className={buttonClasses({ variant: "primary", size: "compact", className: "w-full min-h-[44px]" })}
        >
          {submitting ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}
