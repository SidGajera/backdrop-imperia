"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AdminEmptyState,
  AdminTableSkeleton,
  ConfirmDialog,
  useAdmin,
} from "@/components/admin/admin-shell";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { adminFetch, can, rupeesFromPaise } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";

// ---------------- Collections ----------------

type CollectionRow = {
  id: number;
  slug: string;
  name: string;
  intro_copy: string | null;
  seo_title: string | null;
  seo_description: string | null;
  sort_order: number;
  status: string;
};

export function CollectionsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "collections:write");
  const [rows, setRows] = useState<CollectionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [intro, setIntro] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await adminFetch<CollectionRow[]>(API_ROUTES.adminCollections));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const create = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch(API_ROUTES.adminCollections, {
        method: "POST",
        body: JSON.stringify({ name, slug, intro_copy: intro || null }),
      });
      setName("");
      setSlug("");
      setIntro("");
      toast("Collection created.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Catalog</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Collections</h1>
      </div>
      {writable ? (
        <form onSubmit={create} className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-4">
          <Input placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} required />
          <Input placeholder="slug" value={slug} onChange={(e) => setSlug(e.target.value.toLowerCase())} required />
          <Input placeholder="Intro copy" value={intro} onChange={(e) => setIntro(e.target.value)} />
          <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
            Add collection
          </button>
        </form>
      ) : null}
      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Slug</th>
                <th className="px-4 py-3">Order</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-medium text-ink">{c.name}</td>
                  <td className="px-4 py-3 text-muted">{c.slug}</td>
                  <td className="px-4 py-3 text-muted">{c.sort_order}</td>
                  <td className="px-4 py-3">
                    <Badge variant="ivory">{c.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------- Enquiries ----------------

type EnquiryItem = {
  id: number;
  name: string | null;
  phone: string;
  city?: string | null;
  set_tier?: string;
  theme_or_design?: string;
  size?: string;
  message?: string;
  status: string;
  admin_notes: string | null;
  whatsapp_url: string;
};

export function EnquiriesView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "enquiries:write");
  const [data, setData] = useState<{ studio: EnquiryItem[]; custom: EnquiryItem[]; contact: EnquiryItem[] }>({
    studio: [],
    custom: [],
    contact: [],
  });
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await adminFetch(API_ROUTES.adminEnquiries));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const updateStatus = async (kind: string, id: number, status: string) => {
    try {
      await adminFetch(API_ROUTES.adminEnquiry(kind, id), {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      toast(`Enquiry marked ${status}.`);
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  if (loading) return <AdminTableSkeleton />;

  const groups: Array<{ key: "studio" | "custom" | "contact"; label: string; rows: EnquiryItem[] }> = [
    { key: "studio", label: "Studio sets", rows: data.studio },
    { key: "custom", label: "Custom size", rows: data.custom },
    { key: "contact", label: "Contact messages", rows: data.contact },
  ];

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Leads</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Enquiries</h1>
      </div>
      {groups.map((g) => (
        <section key={g.key} className="space-y-3 rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">{g.label}</h2>
          {g.rows.length === 0 ? (
            <p className="text-sm text-muted">No enquiries yet.</p>
          ) : (
            <div className="divide-y divide-rule text-sm">
              {g.rows.map((e) => (
                <div key={e.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div>
                    <p className="font-medium text-ink">
                      {e.name || "Guest"} | {e.phone}
                    </p>
                    <p className="text-xs text-muted">
                      {e.set_tier || e.theme_or_design || e.message} {e.size ? `(${e.size})` : ""}{" "}
                      {e.city ? `| ${e.city}` : ""}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {e.whatsapp_url ? (
                      <a
                        href={e.whatsapp_url}
                        target="_blank"
                        rel="noreferrer"
                        className="min-h-[36px] rounded-[2px] border border-rule bg-ivory px-3 py-1.5 text-xs font-medium text-ink"
                      >
                        WhatsApp
                      </a>
                    ) : null}
                    {writable ? (
                      <select
                        aria-label={`Status for enquiry ${e.id}`}
                        value={e.status}
                        onChange={(ev) => updateStatus(g.key, e.id, ev.target.value)}
                        className="min-h-[36px] rounded-[2px] border border-rule bg-white px-2 text-xs"
                      >
                        <option value="new">new</option>
                        <option value="quoted">quoted</option>
                        <option value="won">won</option>
                        <option value="lost">lost</option>
                      </select>
                    ) : (
                      <Badge variant="ivory">{e.status}</Badge>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      ))}
    </div>
  );
}

// ---------------- Reviews ----------------

type ReviewRow = {
  id: number;
  product_id: number;
  reviewer_name: string;
  rating: number;
  body: string;
  status: string;
  is_verified_purchase: boolean;
};

export function ReviewsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "reviews:write");
  const [rows, setRows] = useState<ReviewRow[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await adminFetch<ReviewRow[]>(API_ROUTES.adminReviews));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const moderate = async (id: number, status: "approved" | "rejected") => {
    try {
      await adminFetch(API_ROUTES.adminReview(id), {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      toast(`Review ${status}.`);
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Moderation</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Reviews</h1>
      </div>
      {loading ? (
        <AdminTableSkeleton />
      ) : rows.length === 0 ? (
        <AdminEmptyState
          title="No reviews to moderate"
          description="Verified purchase reviews will appear here once customers submit them."
        />
      ) : (
        <div className="space-y-3">
          {rows.map((r) => (
            <div key={r.id} className="rounded-[2px] border border-rule bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-ink">
                  {r.reviewer_name} ({r.rating}/5) | Product #{r.product_id}
                </p>
                <Badge variant={r.status === "approved" ? "ink" : "ivory"}>{r.status}</Badge>
              </div>
              <p className="mt-2 text-sm text-muted">{r.body}</p>
              {writable ? (
                <div className="mt-3 flex gap-2">
                  <button
                    type="button"
                    onClick={() => moderate(r.id, "approved")}
                    className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[38px] text-xs" })}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => moderate(r.id, "rejected")}
                    className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[38px] text-xs" })}
                  >
                    Hide
                  </button>
                </div>
              ) : null}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------- Redirects ----------------

type RedirectRow = {
  id: number;
  from_path: string;
  to_path: string;
  status_code: number;
  is_active: boolean;
  hit_count: number;
};

export function RedirectsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "redirects:write");
  const [rows, setRows] = useState<RedirectRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [fromPath, setFromPath] = useState("");
  const [toPath, setToPath] = useState("");
  const [delId, setDelId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await adminFetch<RedirectRow[]>(API_ROUTES.adminRedirects));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const add = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch(API_ROUTES.adminRedirects, {
        method: "POST",
        body: JSON.stringify({ from_path: fromPath, to_path: toPath, status_code: 301 }),
      });
      setFromPath("");
      setToPath("");
      toast("Redirect added.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  const importCsv = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await adminFetch<{ created: number; updated: number }>(
        API_ROUTES.adminRedirectsImportCsv,
        { method: "POST", body: fd },
      );
      toast(`Imported ${res.created} new, ${res.updated} updated.`);
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "CSV import failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>SEO</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Redirects</h1>
        </div>
        {writable ? (
          <label className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px] cursor-pointer" })}>
            Import CSV
            <input
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void importCsv(f);
                e.target.value = "";
              }}
            />
          </label>
        ) : null}
      </div>
      {writable ? (
        <form onSubmit={add} className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-3">
          <Input placeholder="/old-path" value={fromPath} onChange={(e) => setFromPath(e.target.value)} required />
          <Input placeholder="/new-path" value={toPath} onChange={(e) => setToPath(e.target.value)} required />
          <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
            Add 301 redirect
          </button>
        </form>
      ) : null}
      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">From</th>
                <th className="px-4 py-3">To</th>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Hits</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-mono text-xs">{r.from_path}</td>
                  <td className="px-4 py-3 font-mono text-xs">{r.to_path}</td>
                  <td className="px-4 py-3">{r.status_code}</td>
                  <td className="px-4 py-3">{r.hit_count}</td>
                  <td className="px-4 py-3 text-right">
                    {writable ? (
                      <button
                        type="button"
                        onClick={() => setDelId(r.id)}
                        className="text-xs font-medium text-error hover:underline"
                      >
                        Delete
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ConfirmDialog
        open={delId !== null}
        title="Delete redirect?"
        message="Old links using this path will start returning 404."
        confirmLabel="Delete"
        onConfirm={async () => {
          if (!delId) return;
          await adminFetch(API_ROUTES.adminRedirect(delId), { method: "DELETE" });
          setDelId(null);
          toast("Redirect deleted.");
          await load();
        }}
        onCancel={() => setDelId(null)}
      />
    </div>
  );
}

// ---------------- Coupons ----------------

type CouponRow = {
  id: number;
  code: string;
  discount_type: string;
  discount_value: number;
  min_order_paise: number;
  usage_limit: number | null;
  used_count: number;
  status: string;
};

export function CouponsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "coupons:write");
  const [rows, setRows] = useState<CouponRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [code, setCode] = useState("");
  const [type, setType] = useState<"percent" | "flat">("percent");
  const [value, setValue] = useState("10");
  const [minRupees, setMinRupees] = useState("0");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await adminFetch<CouponRow[]>(API_ROUTES.adminCoupons));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const add = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch(API_ROUTES.adminCoupons, {
        method: "POST",
        body: JSON.stringify({
          code: code.trim().toUpperCase(),
          discount_type: type,
          discount_value: type === "flat" ? Math.round(Number(value) * 100) : Number(value),
          min_order_paise: Math.round(Number(minRupees) * 100),
        }),
      });
      setCode("");
      toast("Coupon created.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Promotions</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Coupons</h1>
      </div>
      {writable ? (
        <form onSubmit={add} className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-5">
          <Input placeholder="CODE10" value={code} onChange={(e) => setCode(e.target.value)} required />
          <select
            value={type}
            onChange={(e) => setType(e.target.value as "percent" | "flat")}
            className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm"
          >
            <option value="percent">Percent %</option>
            <option value="flat">Flat ₹</option>
          </select>
          <Input type="number" placeholder="Value" value={value} onChange={(e) => setValue(e.target.value)} required />
          <Input type="number" placeholder="Min order ₹" value={minRupees} onChange={(e) => setMinRupees(e.target.value)} />
          <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
            Create
          </button>
        </form>
      ) : null}
      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Discount</th>
                <th className="px-4 py-3">Min order</th>
                <th className="px-4 py-3">Uses</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-medium text-ink">{c.code}</td>
                  <td className="px-4 py-3">
                    {c.discount_type === "percent"
                      ? `${c.discount_value}%`
                      : rupeesFromPaise(c.discount_value)}
                  </td>
                  <td className="px-4 py-3">{rupeesFromPaise(c.min_order_paise)}</td>
                  <td className="px-4 py-3">
                    {c.used_count} / {c.usage_limit ?? "∞"}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant="ivory">{c.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------- Customers (read-only, masked) ----------------

type CustomerRow = {
  id: number;
  full_name: string;
  phone: string;
  email: string;
  marketing_consent: boolean;
  status: string;
};

export function CustomersView() {
  const [rows, setRows] = useState<CustomerRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void (async () => {
      try {
        const res = await adminFetch<{ items: CustomerRow[] }>(API_ROUTES.adminCustomers);
        setRows(res.items);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Privacy-masked read only</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Customers</h1>
      </div>
      {loading ? (
        <AdminTableSkeleton />
      ) : rows.length === 0 ? (
        <AdminEmptyState
          title="No customers yet"
          description="Guest checkout customers appear here with contact details masked for non-owners."
        />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Phone</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Consent</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-medium text-ink">{c.full_name}</td>
                  <td className="px-4 py-3 text-muted">{c.phone}</td>
                  <td className="px-4 py-3 text-muted">{c.email || "-"}</td>
                  <td className="px-4 py-3">{c.marketing_consent ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------- Site Settings ----------------

const SETTING_LABELS: Record<string, string> = {
  seller_legal_name: "Seller legal name",
  seller_address: "Registered address",
  gstin: "GSTIN",
  grievance_officer_name: "Grievance officer name",
  grievance_officer_email: "Grievance officer email",
  grievance_officer_phone: "Grievance officer phone",
  contact_email: "Contact email",
  contact_phone: "Contact phone",
  whatsapp_number: "WhatsApp number",
  announcement_bar: "Announcement bar text",
  cod_enabled: "Cash on Delivery enabled (true / false, OFF by default)",
  cod_max_order_paise: "Cash on Delivery max order (paise, e.g. 500000 = Rs 5,000)",
  bulk_discount_enabled: "Tiered bulk discount enabled (true / false, OFF by default)",
  bulk_discount_tiers_json: "Bulk discount tiers JSON (e.g. [{\"min_qty\":3,\"percent\":5}])",
  promo_bar_items_json: "Dated promo bar JSON (e.g. [{\"text\":\"Offer\",\"ends_at\":\"2026-12-31\"}])",
  first_order_offer_text: "First-order polite welcome popup text (blank = disabled)",
  shipping_flat_fee_paise: "Flat delivery fee (paise, e.g. 15000 = Rs 150, 0 = Free)",
  free_shipping_threshold_paise: "Free shipping threshold (paise, e.g. 250000 = Rs 2,500, 0 = off)",
  shipping_city_overrides_json: "City delivery overrides JSON (e.g. {\"surat\":0,\"mumbai\":12000})",
  payment_online_enabled: "Online payments enabled (true / false)",
  payment_whatsapp_enabled: "WhatsApp confirmation enquiry enabled (true / false)",
  payment_methods_label: "Payment methods summary text (blank = hidden)",
  payment_gateway_label: "Payment gateway label in checkout (e.g. Razorpay)",
  social_links_json: "Social links JSON (array of label and url pairs)",
  price_filter_buckets_json: "Shop price filter buckets JSON (optional override)",
};

const POLICY_FIELD_GROUPS = [
  {
    anchor: "shipping",
    titleKey: "policy_shipping_title",
    bodyKey: "policy_shipping_body",
    titleLabel: "Shipping and returns heading",
    bodyLabel: "Shipping and returns content (one bullet point per line)",
  },
  {
    anchor: "privacy",
    titleKey: "policy_privacy_title",
    bodyKey: "policy_privacy_body",
    titleLabel: "Privacy heading",
    bodyLabel: "Privacy content (one bullet point per line)",
  },
  {
    anchor: "terms",
    titleKey: "policy_terms_title",
    bodyKey: "policy_terms_body",
    titleLabel: "Terms of sale heading",
    bodyLabel: "Terms of sale content (one bullet point per line)",
  },
] as const;

export function SettingsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "settings:write");
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    void (async () => {
      try {
        setSettings(await adminFetch<Record<string, string>>(API_ROUTES.adminSettings));
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await adminFetch<Record<string, string>>(API_ROUTES.adminSettings, {
        method: "PUT",
        body: JSON.stringify({ settings }),
      });
      setSettings(updated);
      toast("Site settings and policies saved.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not save settings.", "error");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <AdminTableSkeleton />;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Storefront details</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Site settings &amp; policies</h1>
        </div>
        <a
          href="/policies"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-[44px] items-center font-body text-sm text-ink underline underline-offset-4 hover:text-gold-text"
        >
          View live /policies
        </a>
      </div>

      <form onSubmit={save} className="space-y-8 rounded-[2px] border border-rule bg-white p-6">
        <div className="space-y-4">
          <h2 className="font-display text-2xl text-ink">Store details &amp; switches</h2>
          {Object.entries(SETTING_LABELS).map(([k, label]) => (
            <div key={k}>
              <label htmlFor={`set-${k}`} className="mb-1 block text-sm font-medium text-ink">
                {label}
              </label>
              <Input
                id={`set-${k}`}
                disabled={!writable}
                value={settings[k] || ""}
                onChange={(e) => setSettings((prev) => ({ ...prev, [k]: e.target.value }))}
              />
            </div>
          ))}
        </div>

        <div className="space-y-6 border-t border-rule pt-6">
          <div>
            <h2 className="font-display text-2xl text-ink">Policies (Shipping, Privacy, Terms)</h2>
            <p className="mt-1 text-sm text-muted">
              Changes saved here update /policies#shipping, /policies#privacy, and /policies#terms immediately.
              Enter one bullet point per line.
            </p>
          </div>

          {POLICY_FIELD_GROUPS.map((group) => (
            <div key={group.anchor} className="space-y-3 rounded-[2px] border border-rule bg-linen/40 p-4">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor={`set-${group.titleKey}`} className="text-sm font-semibold text-ink">
                  {group.titleLabel}
                </label>
                <a
                  href={`/policies#${group.anchor}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-muted underline underline-offset-2 hover:text-ink"
                >
                  Open #{group.anchor}
                </a>
              </div>
              <Input
                id={`set-${group.titleKey}`}
                disabled={!writable}
                value={settings[group.titleKey] || ""}
                onChange={(e) =>
                  setSettings((prev) => ({ ...prev, [group.titleKey]: e.target.value }))
                }
              />
              <div>
                <label htmlFor={`set-${group.bodyKey}`} className="mb-1 block text-sm font-medium text-ink">
                  {group.bodyLabel}
                </label>
                <textarea
                  id={`set-${group.bodyKey}`}
                  rows={5}
                  disabled={!writable}
                  value={settings[group.bodyKey] || ""}
                  onChange={(e) =>
                    setSettings((prev) => ({ ...prev, [group.bodyKey]: e.target.value }))
                  }
                  className="w-full rounded-[2px] border border-rule bg-ivory px-3 py-2.5 font-body text-[15px] leading-relaxed text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text disabled:opacity-60"
                />
              </div>
            </div>
          ))}

          <div>
            <label htmlFor="set-policy_footer_note" className="mb-1 block text-sm font-medium text-ink">
              Policies footer note
            </label>
            <Input
              id="set-policy_footer_note"
              disabled={!writable}
              value={settings.policy_footer_note || ""}
              onChange={(e) =>
                setSettings((prev) => ({ ...prev, policy_footer_note: e.target.value }))
              }
            />
          </div>
        </div>

        {writable ? (
          <div className="pt-2">
            <button type="submit" disabled={saving} className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
              {saving ? "Saving..." : "Save settings & policies"}
            </button>
          </div>
        ) : null}
      </form>
    </div>
  );
}

// ---------------- Admin Users (owner only) ----------------

type AdminUserRow = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  status: string;
  totp_enabled: boolean;
};

export function AdminUsersView() {
  const { toast } = useAdmin();
  const [rows, setRows] = useState<AdminUserRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("support");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await adminFetch<AdminUserRow[]>(API_ROUTES.adminUsers));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const create = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch(API_ROUTES.adminUsers, {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, password, role }),
      });
      setEmail("");
      setFullName("");
      setPassword("");
      toast("Admin user created.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  const reset2fa = async (id: number) => {
    try {
      await adminFetch(API_ROUTES.adminUserReset2fa(id), { method: "POST" });
      toast("2FA reset. User must set up authenticator again.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Owner only</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Admin users</h1>
      </div>
      <form onSubmit={create} className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-5">
        <Input placeholder="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        <Input placeholder="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
        <Input placeholder="Temp password (12+)" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        <select
          value={role}
          onChange={(e) => setRole(e.target.value)}
          className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm"
        >
          <option value="owner">owner</option>
          <option value="manager">manager</option>
          <option value="support">support</option>
          <option value="content">content</option>
        </select>
        <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
          Add user
        </button>
      </form>
      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[640px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">2FA</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-ink">{u.full_name}</p>
                    <p className="text-xs text-muted">{u.email}</p>
                  </td>
                  <td className="px-4 py-3">{u.role}</td>
                  <td className="px-4 py-3">
                    <Badge variant="ivory">{u.status}</Badge>
                  </td>
                  <td className="px-4 py-3">{u.totp_enabled ? "Enabled" : "Pending"}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => reset2fa(u.id)}
                      className="text-xs font-medium text-ink hover:underline"
                    >
                      Force 2FA reset
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------- Audit Log ----------------

type AuditRow = {
  id: number;
  actor_user_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  ip_address: string | null;
  created_at: string;
};

export function AuditLogView() {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState("");
  const [entityFilter, setEntityFilter] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ limit: "50" });
      if (actionFilter.trim()) qs.set("action", actionFilter.trim());
      if (entityFilter.trim()) qs.set("entity_type", entityFilter.trim());
      setRows(await adminFetch<AuditRow[]>(`${API_ROUTES.adminAuditLog}?${qs.toString()}`));
    } finally {
      setLoading(false);
    }
  }, [actionFilter, entityFilter]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Read-only trail</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Audit log</h1>
      </div>
      <div className="flex flex-wrap gap-3 rounded-[2px] border border-rule bg-white p-4">
        <Input
          placeholder="Filter action (e.g. update)"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          className="max-w-xs"
        />
        <Input
          placeholder="Filter entity (e.g. product)"
          value={entityFilter}
          onChange={(e) => setEntityFilter(e.target.value)}
          className="max-w-xs"
        />
      </div>
      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[680px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase text-muted">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 text-xs text-muted">
                    {new Date(r.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">{r.actor_user_id ? `#${r.actor_user_id}` : "-"}</td>
                  <td className="px-4 py-3 font-medium text-ink">{r.action}</td>
                  <td className="px-4 py-3 text-muted">
                    {r.entity_type} #{r.entity_id}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted">{r.ip_address || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------- Security / Sessions / 2FA ----------------

type SessionRow = {
  public_id: string;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
  is_current: boolean;
};

export function SessionsView() {
  const { toast } = useAdmin();
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [secret, setSecret] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSessions(await adminFetch<SessionRow[]>(API_ROUTES.adminSessions));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const start2fa = async () => {
    const res = await adminFetch<{ secret: string; qr_data_url: string }>(API_ROUTES.admin2faSetup, {
      method: "POST",
    });
    setSecret(res.secret);
    setQrUrl(res.qr_data_url);
  };

  const confirm2fa = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const res = await adminFetch<{ recovery_codes: string[] }>(API_ROUTES.admin2faConfirm, {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      setRecoveryCodes(res.recovery_codes);
      setQrUrl(null);
      setSecret(null);
      setCode("");
      toast("2FA updated. Save your recovery codes.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Invalid code.", "error");
    }
  };

  const logoutAll = async () => {
    await adminFetch(API_ROUTES.adminLogoutAll, { method: "POST" });
    toast("Signed out everywhere.");
    window.location.assign(ROUTES.adminLogin);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Account security</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Sessions & 2FA</h1>
        </div>
        <button type="button" onClick={logoutAll} className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}>
          Sign out everywhere
        </button>
      </div>

      <section className="rounded-[2px] border border-rule bg-white p-6">
        <h2 className="font-display text-2xl text-ink">Authenticator (TOTP)</h2>
        {!qrUrl ? (
          <button
            type="button"
            onClick={start2fa}
            className={buttonClasses({ variant: "primary", size: "compact", className: "mt-3 min-h-[44px]" })}
          >
            Rotate / set up 2FA QR
          </button>
        ) : (
          <form onSubmit={confirm2fa} className="mt-4 space-y-3">
            <img src={qrUrl} alt="2FA QR code" className="h-44 w-44 rounded border border-rule" />
            <p className="font-mono text-xs text-muted">Manual key: {secret}</p>
            <div className="flex max-w-xs gap-2">
              <Input placeholder="6-digit code" value={code} onChange={(e) => setCode(e.target.value)} required />
              <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
                Confirm
              </button>
            </div>
          </form>
        )}
        {recoveryCodes.length > 0 ? (
          <div className="mt-4 rounded-[2px] border border-rule bg-ivory p-4">
            <p className="text-sm font-medium text-ink">Save these 10 recovery codes (shown once):</p>
            <ul className="mt-2 grid grid-cols-2 gap-1 font-mono text-xs">
              {recoveryCodes.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      <section className="rounded-[2px] border border-rule bg-white p-6">
        <h2 className="font-display text-2xl text-ink">Active sessions</h2>
        {loading ? (
          <AdminTableSkeleton rows={3} />
        ) : (
          <ul className="mt-3 divide-y divide-rule text-sm">
            {sessions.map((s) => (
              <li key={s.public_id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="font-medium text-ink">
                    {s.ip_address || "Unknown IP"} {s.is_current ? "(Current)" : ""}
                  </p>
                  <p className="text-xs text-muted">{s.user_agent || "Browser"}</p>
                </div>
                {!s.is_current ? (
                  <button
                    type="button"
                    onClick={async () => {
                      await adminFetch(API_ROUTES.adminSession(s.public_id), { method: "DELETE" });
                      await load();
                    }}
                    className="text-xs font-medium text-error hover:underline"
                  >
                    Revoke
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
