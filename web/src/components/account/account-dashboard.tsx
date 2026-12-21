"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import {
  AccountApiError,
  accountApi,
  type CustomerAddress,
  type CustomerOrderSummary,
  type CustomerProfile,
  type CustomerSessionItem,
  type ShortlistOut,
} from "@/lib/account-client";
import { formatInrFromPaise } from "@/lib/api-client";
import { apiUrl, siteUrl } from "@/lib/urls";

type Tab = "profile" | "orders" | "addresses" | "shortlist" | "security";

export function AccountDashboard() {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("profile");
  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [orders, setOrders] = useState<CustomerOrderSummary[]>([]);
  const [addresses, setAddresses] = useState<CustomerAddress[]>([]);
  const [sessions, setSessions] = useState<CustomerSessionItem[]>([]);
  const [shortlists, setShortlists] = useState<ShortlistOut[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<FormErrorState | null>(null);
  const [busy, setBusy] = useState(false);

  // Profile form state
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [mktConsent, setMktConsent] = useState(false);
  const [newPassword, setNewPassword] = useState("");

  // New address state
  const [addrName, setAddrName] = useState("");
  const [addrPhone, setAddrPhone] = useState("+91");
  const [addrLine1, setAddrLine1] = useState("");
  const [addrCity, setAddrCity] = useState("Surat");
  const [addrState, setAddrState] = useState("Gujarat");
  const [addrPin, setAddrPin] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const me = await accountApi.me();
        if (!active) return;
        setProfile(me);
        setFullName(me.full_name);
        setPhone(me.phone ?? "");
        setMktConsent(me.marketing_consent);
        const [ord, add, ses, sls] = await Promise.all([
          accountApi.orders(),
          accountApi.addresses(),
          accountApi.sessions(),
          accountApi.shortlists(),
        ]);
        if (!active) return;
        setOrders(ord);
        setAddresses(add);
        setSessions(ses);
        setShortlists(sls);
      } catch (err) {
        if (!active) return;
        if (err instanceof AccountApiError && err.status === 401) {
          router.replace("/account/login");
          return;
        }
        setError({
          summary: err instanceof AccountApiError ? err.message : "Could not load your account.",
        });
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [router]);

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await accountApi.updateProfile({
        full_name: fullName.trim(),
        phone: phone.trim(),
        marketing_consent: mktConsent,
      });
      setProfile(updated);
      setNotice("Profile and preferences saved.");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not save profile." });
    } finally {
      setBusy(false);
    }
  }

  async function savePassword(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError(null);
    setNotice(null);
    if (newPassword.length < 8) {
      setError({ summary: "Password must be at least 8 characters." });
      return;
    }
    setBusy(true);
    try {
      await accountApi.setPassword(newPassword);
      setNewPassword("");
      setProfile((p) => (p ? { ...p, has_password: true } : p));
      setNotice("Optional password saved.");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not save password." });
    } finally {
      setBusy(false);
    }
  }

  async function addAddress(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await accountApi.createAddress({
        recipient_name: addrName,
        phone: addrPhone,
        line1: addrLine1,
        line2: null,
        city: addrCity,
        state: addrState,
        pin_code: addrPin,
        is_default: addresses.length === 0,
      });
      setAddresses((prev) => [created, ...prev]);
      setAddrName("");
      setAddrPhone("+91");
      setAddrLine1("");
      setAddrPin("");
      setNotice("Address saved.");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not save address." });
    } finally {
      setBusy(false);
    }
  }

  async function removeAddress(id: number) {
    setBusy(true);
    setError(null);
    try {
      await accountApi.deleteAddress(id);
      setAddresses((prev) => prev.filter((a) => a.id !== id));
      setNotice("Address removed.");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not remove address." });
    } finally {
      setBusy(false);
    }
  }

  async function handleExport() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await accountApi.exportData();
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `backdrop-imperia-data-${res.public_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setNotice("Your data export download has started.");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not export data." });
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteAccount() {
    setBusy(true);
    setError(null);
    try {
      await accountApi.deleteAccount();
      router.replace("/");
    } catch (err) {
      setError({ summary: err instanceof AccountApiError ? err.message : "Could not delete account." });
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout(all = false) {
    setBusy(true);
    try {
      if (all) await accountApi.logoutAll();
      else await accountApi.logout();
      router.replace("/");
    } catch {
      router.replace("/");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-[320px] rounded-[2px] border border-rule bg-linen p-8 font-body text-[15px] text-muted">
        Loading your account...
      </div>
    );
  }

  if (!profile) {
    return <FormErrorSummary error={error ?? { summary: "Please sign in to view your account." }} />;
  }

  const primaryList = shortlists[0];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-rule pb-6">
        <div>
          <p className="font-body text-[12px] font-semibold uppercase tracking-[1.4px] text-gold-text">
            Signed in as {profile.email}
          </p>
          <h1 className="mt-2 font-display text-[42px] font-medium leading-none text-ink sm:text-[52px]">
            Hello, {profile.full_name}
          </h1>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleLogout(false)}
          className={buttonClasses({ variant: "outline", size: "compact" })}
        >
          Sign out
        </button>
      </div>

      <nav aria-label="Account sections" className="flex flex-wrap gap-2">
        {(
          [
            ["profile", "Profile & preferences"],
            ["orders", `Orders (${orders.length})`],
            ["addresses", `Addresses (${addresses.length})`],
            ["shortlist", `Shortlist (${primaryList?.items.length ?? 0})`],
            ["security", "Privacy & devices"],
          ] as Array<[Tab, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              setTab(id);
              setError(null);
              setNotice(null);
            }}
            className={`min-h-[44px] rounded-[2px] border px-4 font-body text-[14px] font-medium transition-colors ${
              tab === id
                ? "border-ink bg-ink text-ivory"
                : "border-rule bg-ivory text-ink hover:border-ink"
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      {notice ? (
        <p role="status" className="rounded-[2px] border border-ink/30 bg-ivory px-4 py-3 font-body text-[14px] text-ink">
          {notice}
        </p>
      ) : null}
      {error ? <FormErrorSummary error={error} /> : null}

      {tab === "profile" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
          <form onSubmit={saveProfile} noValidate className="space-y-4 rounded-[2px] bg-linen p-6">
            <h2 className="font-display text-[28px] font-medium text-ink">Your details</h2>
            <Input
              name="full_name"
              label="Full name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
            <Input
              name="phone"
              label="WhatsApp number (optional, contact only)"
              type="tel"
              placeholder="+91 98765 43210"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
            <label className="flex min-h-[44px] cursor-pointer items-start gap-3 font-body text-[14px] text-ink">
              <input
                type="checkbox"
                checked={mktConsent}
                onChange={(e) => setMktConsent(e.target.checked)}
                className="mt-1 h-4 w-4 accent-ink"
              />
              <span>Send me occasional new backdrop releases and studio tips.</span>
            </label>
            <button
              type="submit"
              disabled={busy}
              className={buttonClasses({ variant: "primary", size: "md" })}
            >
              {busy ? "Saving..." : "Save details"}
            </button>
          </form>

          <form onSubmit={savePassword} noValidate className="space-y-4 rounded-[2px] bg-linen p-6">
            <h2 className="font-display text-[28px] font-medium text-ink">
              Optional password
            </h2>
            <p className="font-body text-[14px] text-muted">
              {profile.has_password
                ? "You have a password set. You can change it below or keep signing in with email codes."
                : "Email codes always work. Set a password only if you prefer typing one."}
            </p>
            <Input
              name="new_password"
              label="New password"
              type="password"
              autoComplete="new-password"
              placeholder="At least 8 characters"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
            <button
              type="submit"
              disabled={busy}
              className={buttonClasses({ variant: "outline", size: "md" })}
            >
              {busy ? "Saving..." : "Save password"}
            </button>
          </form>
        </div>
      ) : null}

      {tab === "orders" ? (
        <div className="space-y-4">
          {orders.length === 0 ? (
            <div className="rounded-[2px] border border-rule bg-linen p-8 text-center">
              <p className="font-body text-[15px] text-muted">
                No orders linked to {profile.email} yet.
              </p>
              <Link href="/shop" className={buttonClasses({ variant: "primary", size: "md", className: "mt-4" })}>
                Browse backdrops
              </Link>
            </div>
          ) : (
            orders.map((o) => (
              <div key={o.order_number} className="rounded-[2px] border border-rule bg-linen p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-display text-[26px] font-medium text-ink">{o.order_number}</p>
                    <p className="font-body text-[13.5px] text-muted">
                      Status: <strong className="text-ink">{o.status}</strong> &middot;{" "}
                      {formatInrFromPaise(o.total_paise)}
                    </p>
                  </div>
                  <a
                    href={apiUrl(`/api/v1/account/orders/${encodeURIComponent(o.order_number)}/invoice.pdf`)}
                    className={buttonClasses({ variant: "outline", size: "compact" })}
                  >
                    Download GST invoice
                  </a>
                </div>
              </div>
            ))
          )}
        </div>
      ) : null}

      {tab === "addresses" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
          <div className="space-y-3">
            {addresses.length === 0 ? (
              <p className="rounded-[2px] border border-rule bg-linen p-6 font-body text-[14.5px] text-muted">
                No saved addresses yet.
              </p>
            ) : (
              addresses.map((a) => (
                <div key={a.id} className="rounded-[2px] border border-rule bg-linen p-5">
                  <p className="font-body text-[15px] font-semibold text-ink">
                    {a.recipient_name} {a.is_default ? "(Default)" : ""}
                  </p>
                  <p className="mt-1 font-body text-[14px] text-muted">
                    {a.line1}, {a.city}, {a.state} {a.pin_code}
                  </p>
                  <p className="font-body text-[13.5px] text-muted">{a.phone}</p>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void removeAddress(a.id)}
                    className="mt-3 min-h-[44px] font-body text-[13.5px] text-error underline underline-offset-4"
                  >
                    Remove
                  </button>
                </div>
              ))
            )}
          </div>

          <form onSubmit={addAddress} noValidate className="space-y-4 rounded-[2px] bg-linen p-6">
            <h2 className="font-display text-[28px] font-medium text-ink">Add address</h2>
            <Input name="recipient_name" label="Recipient name" required value={addrName} onChange={(e) => setAddrName(e.target.value)} />
            <Input name="phone" label="WhatsApp number" type="tel" required value={addrPhone} onChange={(e) => setAddrPhone(e.target.value)} />
            <Input name="line1" label="Address line" required value={addrLine1} onChange={(e) => setAddrLine1(e.target.value)} />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Input name="city" label="City" required value={addrCity} onChange={(e) => setAddrCity(e.target.value)} />
              <Input name="state" label="State" required value={addrState} onChange={(e) => setAddrState(e.target.value)} />
              <Input name="pin_code" label="PIN code" inputMode="numeric" required value={addrPin} onChange={(e) => setAddrPin(e.target.value)} />
            </div>
            <button type="submit" disabled={busy} className={buttonClasses({ variant: "primary", size: "md" })}>
              Save address
            </button>
          </form>
        </div>
      ) : null}

      {tab === "shortlist" && primaryList ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border border-rule bg-linen p-5">
            <div>
              <h2 className="font-display text-[28px] font-medium text-ink">{primaryList.name}</h2>
              <p className="font-body text-[13.5px] text-muted">
                {primaryList.is_public && primaryList.share_token
                  ? `Public share link: ${siteUrl(`/shortlist/${primaryList.share_token}`)}`
                  : "Private shortlist. Turn on sharing to send a read-only link."}
              </p>
            </div>
            {primaryList.id ? (
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const updated = await accountApi.toggleShortlistShare(
                    primaryList.id!,
                    !primaryList.is_public,
                  );
                  setShortlists((prev) => [updated, ...prev.slice(1)]);
                }}
                className={buttonClasses({ variant: "outline", size: "compact" })}
              >
                {primaryList.is_public ? "Make private" : "Create share link"}
              </button>
            ) : null}
          </div>

          {primaryList.items.length === 0 ? (
            <p className="rounded-[2px] border border-rule bg-linen p-6 font-body text-[15px] text-muted">
              No saved backdrops yet.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {primaryList.items.map((item) => (
                <div key={item.product_id} className="rounded-[2px] border border-rule bg-linen p-4">
                  <div className="relative aspect-[4/3] overflow-hidden rounded-[2px] bg-placeholder">
                    {item.thumb_key ? (
                      <MediaImage objectKey={item.thumb_key} variant="thumb" alt={item.name} fill className="object-cover" />
                    ) : null}
                  </div>
                  <Link href={`/product/${item.slug}`} className="mt-3 block font-display text-[22px] text-ink hover:text-gold-text">
                    {item.name}
                  </Link>
                  <p className="font-body text-[14px] text-muted">
                    {formatInrFromPaise(item.starting_price_paise)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}

      {tab === "security" ? (
        <div className="space-y-6">
          <div className="rounded-[2px] border border-rule bg-linen p-6">
            <h2 className="font-display text-[28px] font-medium text-ink">Active devices</h2>
            <ul className="mt-4 divide-y divide-rule">
              {sessions.map((s) => (
                <li key={s.public_id} className="flex flex-wrap items-center justify-between gap-3 py-3 font-body text-[14px]">
                  <span>
                    {s.device_label || "Browser"} {s.is_current ? "(This device)" : ""} &middot;{" "}
                    <span className="text-muted">{s.ip_address || "IP unavailable"}</span>
                  </span>
                  {!s.is_current ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await accountApi.revokeSession(s.public_id);
                        setSessions((prev) => prev.filter((x) => x.public_id !== s.public_id));
                      }}
                      className="min-h-[44px] text-error underline underline-offset-4"
                    >
                      Sign out
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleLogout(true)}
              className={buttonClasses({ variant: "outline", size: "compact", className: "mt-4" })}
            >
              Sign out everywhere
            </button>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-[2px] border border-rule bg-linen p-6">
              <h2 className="font-display text-[28px] font-medium text-ink">Export your data</h2>
              <p className="mt-2 font-body text-[14px] text-muted">
                Download a JSON copy of your profile, saved addresses, orders, and shortlists.
              </p>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleExport()}
                className={buttonClasses({ variant: "outline", size: "md", className: "mt-4" })}
              >
                Download my data
              </button>
            </div>

            <div className="rounded-[2px] border border-error/40 bg-linen p-6">
              <h2 className="font-display text-[28px] font-medium text-error">Delete account</h2>
              <p className="mt-2 font-body text-[14px] text-muted">
                Removes your name, email, phone, addresses, and shortlists. GST tax invoices stay archived as required by Indian law.
              </p>
              {!confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className={buttonClasses({ variant: "outline", size: "md", className: "mt-4 border-error text-error" })}
                >
                  Delete my account
                </button>
              ) : (
                <div className="mt-4 flex flex-wrap gap-3">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDeleteAccount()}
                    className={buttonClasses({ variant: "primary", size: "md", className: "bg-error hover:bg-error/90" })}
                  >
                    Yes, permanently delete
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className={buttonClasses({ variant: "outline", size: "md" })}
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
