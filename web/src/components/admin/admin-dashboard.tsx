"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { formatInrFromPaise, getApiBaseUrl } from "@/lib/api-client";
import { cn } from "@/lib/cn";

type TabKey =
  | "products"
  | "collections"
  | "media"
  | "orders"
  | "enquiries"
  | "reviews"
  | "redirects"
  | "audit";

type AdminUser = { id: number; email: string; full_name: string; role: string };
type AdminProduct = {
  id: number;
  slug: string;
  name: string;
  occasion: string;
  style: string | null;
  starting_price_paise: number;
  status: string;
  variants: Array<{ id: number; sku: string; size_label: string; price_paise: number }>;
  media: Array<{ id: number; object_key: string; alt_text: string }>;
};
type AdminCollection = {
  id: number;
  slug: string;
  name: string;
  intro_copy: string | null;
  status: string;
};
type AdminMedia = {
  id: number;
  object_key: string;
  public_url: string;
  alt_text: string;
  product_id: number | null;
  status: string;
};
type AdminOrder = {
  id: number;
  order_number: string;
  customer_name: string;
  customer_phone: string;
  status: string;
  payment_method: string;
  total_paise: number;
  invoice_number: string | null;
};
type EnquiriesData = {
  studio: Array<{ id: number; name: string; phone: string; city: string | null; set_tier: string; status: string }>;
  custom: Array<{ id: number; name: string | null; phone: string; theme_or_design: string; size: string; city: string; status: string }>;
  contact: Array<{ id: number; name: string; phone: string; message: string; status: string }>;
};
type AdminReview = {
  id: number;
  product_id: number;
  reviewer_name: string;
  rating: number;
  body: string;
  status: string;
};
type AdminRedirect = {
  id: number;
  from_path: string;
  to_path: string;
  status_code: number;
  is_active: boolean;
  hit_count: number;
};
type AuditRow = {
  id: number;
  actor_user_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  changes_json: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
};

const ORDER_STATUSES = [
  "pending_payment",
  "whatsapp_enquiry",
  "paid",
  "printing",
  "shipped",
  "delivered",
  "cancelled",
] as const;

const ENQUIRY_STATUSES = ["new", "quoted", "won", "lost"] as const;

export function AdminDashboard() {
  const router = useRouter();
  const [user, setUser] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<TabKey>("products");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [products, setProducts] = useState<AdminProduct[]>([]);
  const [collections, setCollections] = useState<AdminCollection[]>([]);
  const [media, setMedia] = useState<AdminMedia[]>([]);
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [enquiries, setEnquiries] = useState<EnquiriesData>({
    studio: [],
    custom: [],
    contact: [],
  });
  const [reviews, setReviews] = useState<AdminReview[]>([]);
  const [redirects, setRedirects] = useState<AdminRedirect[]>([]);
  const [auditRows, setAuditRows] = useState<AuditRow[]>([]);

  // Form states
  const [pName, setPName] = useState("");
  const [pSlug, setPSlug] = useState("");
  const [pOccasion, setPOccasion] = useState("Birthday");
  const [pStyle, setPStyle] = useState("Pastel");
  const [pShort, setPShort] = useState("");
  const [pPrice, setPPrice] = useState("1299");
  const [pSku, setPSku] = useState("");
  const [pStatus, setPStatus] = useState<"draft" | "published">("published");

  const [cName, setCName] = useState("");
  const [cSlug, setCSlug] = useState("");
  const [cIntro, setCIntro] = useState("");

  const [mFile, setMFile] = useState<File | null>(null);
  const [mAlt, setMAlt] = useState("");
  const [mProductId, setMProductId] = useState("");

  const [rFrom, setRFrom] = useState("");
  const [rTo, setRTo] = useState("");

  async function refreshAll() {
    const base = getApiBaseUrl();
    const opts: RequestInit = { credentials: "include", cache: "no-store" };
    const [p, c, m, o, e, rev] = await Promise.all([
      fetch(`${base}/api/v1/admin/products`, opts).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/api/v1/admin/collections`, opts).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/api/v1/admin/media`, opts).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/api/v1/admin/orders`, opts).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/api/v1/admin/enquiries`, opts).then((r) =>
        r.ok ? r.json() : { studio: [], custom: [], contact: [] },
      ),
      fetch(`${base}/api/v1/admin/reviews`, opts).then((r) => (r.ok ? r.json() : [])),
    ]);
    setProducts(p as AdminProduct[]);
    setCollections(c as AdminCollection[]);
    setMedia(m as AdminMedia[]);
    setOrders(o as AdminOrder[]);
    setEnquiries(e as EnquiriesData);
    setReviews(rev as AdminReview[]);

    const [redRes, audRes] = await Promise.all([
      fetch(`${base}/api/v1/admin/redirects`, opts),
      fetch(`${base}/api/v1/admin/audit-log`, opts),
    ]);
    if (redRes.ok) setRedirects((await redRes.json()) as AdminRedirect[]);
    if (audRes.ok) setAuditRows((await audRes.json()) as AuditRow[]);
  }

  useEffect(() => {
    let cancelled = false;
    const base = getApiBaseUrl();

    fetch(`${base}/api/v1/admin/auth/me`, { credentials: "include", cache: "no-store" })
      .then(async (res) => {
        if (res.ok) return (await res.json()) as AdminUser;
        const ref = await fetch(`${base}/api/v1/admin/auth/refresh`, {
          method: "POST",
          credentials: "include",
        });
        if (ref.ok) return (await ref.json()) as AdminUser;
        return null;
      })
      .then(async (me) => {
        if (cancelled) return;
        if (!me) {
          router.replace("/admin/login");
          return;
        }
        setUser(me);
        await refreshAll();
      })
      .catch(() => {
        if (!cancelled) router.replace("/admin/login");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [router]);

  async function handleLogout() {
    await fetch(`${getApiBaseUrl()}/api/v1/admin/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
    router.replace("/admin/login");
  }

  async function handleCreateProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    const pricePaise = Math.round(Number(pPrice) * 100);
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/products`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: pName,
        slug: pSlug,
        occasion: pOccasion,
        style: pStyle,
        short_description: pShort,
        starting_price_paise: pricePaise,
        status: pStatus,
        variants: pSku
          ? [
              {
                sku: pSku,
                size_label: "5 x 7 ft",
                width_ft: 5,
                height_ft: 7,
                price_paise: pricePaise,
              },
            ]
          : [],
      }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setPName("");
    setPSlug("");
    setPShort("");
    setPSku("");
    setNotice("Product saved and audit logged.");
    await refreshAll();
  }

  async function handleToggleProductStatus(product: AdminProduct) {
    const next = product.status === "published" ? "draft" : "published";
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/products/${product.id}`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: next }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setNotice(`Product '${product.name}' marked ${next}.`);
    await refreshAll();
  }

  async function handleCreateCollection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/collections`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: cName, slug: cSlug, intro_copy: cIntro }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setCName("");
    setCSlug("");
    setCIntro("");
    setNotice("Collection created and audit logged.");
    await refreshAll();
  }

  async function handleUploadMedia(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!mFile) {
      setError("Choose an image or video file.");
      return;
    }
    if (mAlt.trim().length < 3) {
      setError("Alt text is required (at least 3 characters).");
      return;
    }
    setNotice(null);
    setError(null);
    const ext = mFile.name.split(".").pop()?.toLowerCase() || "jpg";
    const contentType = mFile.type || "image/jpeg";
    const isVideo = contentType.startsWith("video/");

    const signedRes = await fetch(`${getApiBaseUrl()}/api/v1/admin/media/upload-url`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        asset_type: isVideo ? "video" : "images",
        variant: "original",
        ext,
        content_type: contentType,
        max_bytes: Math.max(mFile.size, 1024),
      }),
    });
    if (!signedRes.ok) {
      setError(await signedRes.text());
      return;
    }
    const spec = (await signedRes.json()) as {
      object_key: string;
      upload_url: string;
      headers: Record<string, string>;
    };

    const putRes = await fetch(spec.upload_url, {
      method: "PUT",
      headers: spec.headers,
      body: mFile,
    });
    if (!putRes.ok) {
      setError("Direct media upload failed.");
      return;
    }

    const regRes = await fetch(`${getApiBaseUrl()}/api/v1/admin/media/register`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        object_key: spec.object_key,
        asset_type: isVideo ? "video" : "image",
        mime_type: contentType,
        alt_text: mAlt.trim(),
        product_id: mProductId ? Number(mProductId) : null,
        status: "ready",
      }),
    });
    if (!regRes.ok) {
      setError(await regRes.text());
      return;
    }
    setMFile(null);
    setMAlt("");
    setMProductId("");
    setNotice("Media uploaded, registered with required alt text, and audit logged.");
    await refreshAll();
  }

  async function handleOrderStatus(orderId: number, status: string) {
    setNotice(null);
    setError(null);
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/orders/${orderId}/status`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setNotice(`Order #${orderId} updated to ${status}.`);
    await refreshAll();
  }

  async function handleEnquiryStatus(kind: "studio" | "custom" | "contact", id: number, status: string) {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/enquiries/${kind}/${id}`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setNotice(`Enquiry updated to ${status}.`);
    await refreshAll();
  }

  async function handleModerateReview(id: number, status: "approved" | "rejected") {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/reviews/${id}`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setNotice(`Review marked ${status}.`);
    await refreshAll();
  }

  async function handleCreateRedirect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const res = await fetch(`${getApiBaseUrl()}/api/v1/admin/redirects`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ from_path: rFrom, to_path: rTo, status_code: 301 }),
    });
    if (!res.ok) {
      setError(await res.text());
      return;
    }
    setRFrom("");
    setRTo("");
    setNotice("Redirect created.");
    await refreshAll();
  }

  if (loading || !user) {
    return (
      <div className="rounded-[2px] border border-rule bg-linen p-8 font-body text-[15px] text-muted">
        Checking admin session...
      </div>
    );
  }

  const tabs: Array<{ key: TabKey; label: string }> = [
    { key: "products", label: `Products (${products.length})` },
    { key: "collections", label: `Collections (${collections.length})` },
    { key: "media", label: `Media (${media.length})` },
    { key: "orders", label: `Orders (${orders.length})` },
    { key: "enquiries", label: "Enquiries" },
    { key: "reviews", label: `Reviews (${reviews.length})` },
    { key: "redirects", label: `Redirects (${redirects.length})` },
    { key: "audit", label: "Audit log" },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-rule pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Eyebrow>Backdrop Imperia Admin</Eyebrow>
          <h1 className="mt-2 font-display text-[44px] font-medium leading-none text-ink">
            Studio console
          </h1>
          <p className="mt-2 font-body text-[14px] text-muted">
            Signed in as {user.full_name} ({user.email}) &middot; Role: {user.role}
          </p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className={buttonClasses({ variant: "outline", size: "compact" })}
        >
          Sign out
        </button>
      </div>

      <nav aria-label="Admin sections" className="flex flex-wrap gap-2">
        {tabs.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => {
              setTab(item.key);
              setNotice(null);
              setError(null);
            }}
            className={cn(
              "min-h-[42px] rounded-[2px] border px-4 font-body text-[13.5px] transition-colors",
              tab === item.key
                ? "border-ink bg-ink text-ivory"
                : "border-rule bg-ivory text-ink hover:border-ink",
            )}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {notice ? (
        <p role="status" className="rounded-[2px] border border-ink/30 bg-linen px-4 py-3 font-body text-[14px] text-ink">
          {notice}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="rounded-[2px] border border-error/40 bg-ivory px-4 py-3 font-body text-[14px] text-error">
          {error}
        </p>
      ) : null}

      {tab === "products" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <form onSubmit={handleCreateProduct} className="space-y-3 rounded-[2px] bg-linen p-6 lg:col-span-4">
            <h2 className="font-display text-[28px] font-medium text-ink">Add product</h2>
            <Input label="Name" required value={pName} onChange={(e) => setPName(e.target.value)} />
            <Input label="Slug" required placeholder="pastel-arch" value={pSlug} onChange={(e) => setPSlug(e.target.value)} />
            <div className="grid grid-cols-2 gap-3">
              <Input label="Occasion" required value={pOccasion} onChange={(e) => setPOccasion(e.target.value)} />
              <Input label="Style" value={pStyle} onChange={(e) => setPStyle(e.target.value)} />
            </div>
            <Input label="Short description" required value={pShort} onChange={(e) => setPShort(e.target.value)} />
            <div className="grid grid-cols-2 gap-3">
              <Input label="Starting price (INR)" required value={pPrice} onChange={(e) => setPPrice(e.target.value)} />
              <Input label="5x7 SKU" placeholder="BI-NEW-5X7" value={pSku} onChange={(e) => setPSku(e.target.value)} />
            </div>
            <select
              value={pStatus}
              onChange={(e) => setPStatus(e.target.value as "draft" | "published")}
              className="min-h-[48px] w-full rounded-[2px] border border-ink bg-ivory px-3 font-body text-[14px]"
            >
              <option value="published">Published</option>
              <option value="draft">Draft</option>
            </select>
            <button type="submit" className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}>
              Save product
            </button>
          </form>

          <div className="space-y-3 lg:col-span-8">
            {products.map((p) => (
              <div key={p.id} className="flex flex-col gap-3 rounded-[2px] border border-rule bg-ivory p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-display text-[24px] font-medium text-ink">{p.name}</h3>
                    <Badge variant={p.status === "published" ? "ink" : "outline"}>{p.status}</Badge>
                  </div>
                  <p className="font-body text-[13px] text-muted">
                    /{p.slug} &middot; {p.occasion} &middot; {formatInrFromPaise(p.starting_price_paise)} &middot; {p.variants.length} variant(s) &middot; {p.media.length} media
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleProductStatus(p)}
                  className={buttonClasses({ variant: "outline", size: "compact" })}
                >
                  {p.status === "published" ? "Move to draft" : "Publish"}
                </button>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {tab === "collections" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <form onSubmit={handleCreateCollection} className="space-y-3 rounded-[2px] bg-linen p-6 lg:col-span-4">
            <h2 className="font-display text-[28px] font-medium text-ink">Add collection</h2>
            <Input label="Name" required value={cName} onChange={(e) => setCName(e.target.value)} />
            <Input label="Slug" required value={cSlug} onChange={(e) => setCSlug(e.target.value)} />
            <Input label="Intro copy" value={cIntro} onChange={(e) => setCIntro(e.target.value)} />
            <button type="submit" className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}>
              Save collection
            </button>
          </form>
          <div className="space-y-3 lg:col-span-8">
            {collections.map((c) => (
              <div key={c.id} className="rounded-[2px] border border-rule bg-ivory p-4">
                <p className="font-display text-[24px] font-medium text-ink">{c.name}</p>
                <p className="font-body text-[13px] text-muted">/{c.slug} &middot; {c.status}</p>
                {c.intro_copy ? <p className="mt-1 font-body text-[14px] text-muted">{c.intro_copy}</p> : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {tab === "media" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <form onSubmit={handleUploadMedia} className="space-y-4 rounded-[2px] bg-linen p-6 lg:col-span-5">
            <h2 className="font-display text-[28px] font-medium text-ink">Signed media upload</h2>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="admin-media-file" className="font-body text-[13.5px] font-medium text-ink">
                Photo or video file
              </label>
              <input
                id="admin-media-file"
                type="file"
                accept="image/*,video/*"
                required
                onChange={(e) => setMFile(e.target.files?.[0] ?? null)}
                className="font-body text-[14px]"
              />
            </div>
            <Input
              label="Alt text (required)"
              required
              placeholder="Describe the backdrop photo clearly"
              value={mAlt}
              onChange={(e) => setMAlt(e.target.value)}
            />
            <div className="flex flex-col gap-1.5">
              <label htmlFor="admin-media-product" className="font-body text-[13.5px] font-medium text-ink">
                Link to product (optional)
              </label>
              <select
                id="admin-media-product"
                value={mProductId}
                onChange={(e) => setMProductId(e.target.value)}
                className="min-h-[48px] w-full rounded-[2px] border border-ink bg-ivory px-3 font-body text-[14px]"
              >
                <option value="">Unlinked</option>
                {products.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}>
              Upload and register
            </button>
          </form>

          <div className="space-y-3 lg:col-span-7">
            {media.map((m) => (
              <div key={m.id} className="rounded-[2px] border border-rule bg-ivory p-4 font-body text-[13.5px]">
                <p className="font-medium text-ink">{m.alt_text}</p>
                <p className="mt-1 text-muted">
                  Key: <code>{m.object_key}</code> &middot; Product ID: {m.product_id ?? "None"}
                </p>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {tab === "orders" ? (
        <div className="space-y-3">
          {orders.length === 0 ? (
            <p className="rounded-[2px] bg-linen p-6 font-body text-[14.5px] text-muted">No orders yet.</p>
          ) : (
            orders.map((o) => (
              <div key={o.id} className="flex flex-col gap-3 rounded-[2px] border border-rule bg-ivory p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="font-display text-[24px] font-medium text-ink">
                    {o.order_number} &middot; {formatInrFromPaise(o.total_paise)}
                  </p>
                  <p className="font-body text-[13px] text-muted">
                    {o.customer_name} ({o.customer_phone}) &middot; {o.payment_method} &middot; Invoice: {o.invoice_number ?? "N/A"}
                  </p>
                </div>
                <select
                  aria-label={`Status for order ${o.order_number}`}
                  value={o.status}
                  onChange={(e) => handleOrderStatus(o.id, e.target.value)}
                  className="min-h-[44px] rounded-[2px] border border-ink bg-ivory px-3 font-body text-[14px]"
                >
                  {ORDER_STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            ))
          )}
        </div>
      ) : null}

      {tab === "enquiries" ? (
        <div className="space-y-8">
          {(["studio", "custom", "contact"] as const).map((kind) => (
            <div key={kind}>
              <h2 className="mb-3 font-display text-[30px] font-medium capitalize text-ink">
                {kind} enquiries ({enquiries[kind].length})
              </h2>
              {enquiries[kind].length === 0 ? (
                <p className="rounded-[2px] bg-linen p-4 font-body text-[14px] text-muted">None yet.</p>
              ) : (
                <div className="space-y-2">
                  {enquiries[kind].map((row) => (
                    <div key={row.id} className="flex flex-col gap-3 rounded-[2px] border border-rule bg-ivory p-4 sm:flex-row sm:items-center sm:justify-between">
                      <p className="font-body text-[14px] text-ink">
                        #{row.id} {row.name ?? "Guest"} ({row.phone})
                      </p>
                      <select
                        value={row.status}
                        onChange={(e) => handleEnquiryStatus(kind, row.id, e.target.value)}
                        className="min-h-[40px] rounded-[2px] border border-ink bg-ivory px-3 font-body text-[13.5px]"
                      >
                        {ENQUIRY_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : null}

      {tab === "reviews" ? (
        <div className="space-y-3">
          {reviews.length === 0 ? (
            <p className="rounded-[2px] bg-linen p-6 font-body text-[14.5px] text-muted">No customer reviews submitted yet.</p>
          ) : (
            reviews.map((r) => (
              <div key={r.id} className="flex flex-col gap-3 rounded-[2px] border border-rule bg-ivory p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="font-body text-[14.5px] font-medium text-ink">
                    {r.reviewer_name} &middot; {r.rating}/5 &middot; <Badge variant="outline">{r.status}</Badge>
                  </p>
                  <p className="mt-1 font-body text-[14px] text-muted">{r.body}</p>
                </div>
                <div className="flex gap-2">
                  <button type="button" onClick={() => handleModerateReview(r.id, "approved")} className={buttonClasses({ variant: "primary", size: "compact" })}>
                    Approve
                  </button>
                  <button type="button" onClick={() => handleModerateReview(r.id, "rejected")} className={buttonClasses({ variant: "outline", size: "compact" })}>
                    Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      ) : null}

      {tab === "redirects" ? (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <form onSubmit={handleCreateRedirect} className="space-y-3 rounded-[2px] bg-linen p-6 lg:col-span-4">
            <h2 className="font-display text-[28px] font-medium text-ink">Add 301 redirect</h2>
            <Input label="From path" required placeholder="/old-slug" value={rFrom} onChange={(e) => setRFrom(e.target.value)} />
            <Input label="To path" required placeholder="/shop" value={rTo} onChange={(e) => setRTo(e.target.value)} />
            <button type="submit" className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}>
              Save redirect
            </button>
          </form>
          <div className="space-y-2 lg:col-span-8">
            {redirects.map((r) => (
              <div key={r.id} className="rounded-[2px] border border-rule bg-ivory p-4 font-body text-[14px] text-ink">
                <code>{r.from_path}</code> &rarr; <code>{r.to_path}</code> ({r.status_code})
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {tab === "audit" ? (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-ivory">
          <table className="w-full text-left font-body text-[13.5px]">
            <thead className="border-b border-rule bg-linen text-ink">
              <tr>
                <th className="p-3">Time</th>
                <th className="p-3">Actor ID</th>
                <th className="p-3">Action</th>
                <th className="p-3">Entity</th>
                <th className="p-3">Changes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {auditRows.map((row) => (
                <tr key={row.id}>
                  <td className="p-3 whitespace-nowrap text-muted">{row.created_at}</td>
                  <td className="p-3">{row.actor_user_id ?? "system"}</td>
                  <td className="p-3 font-medium text-ink">{row.action}</td>
                  <td className="p-3">{row.entity_type} #{row.entity_id}</td>
                  <td className="p-3 text-muted">
                    <code>{JSON.stringify(row.changes_json)}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
