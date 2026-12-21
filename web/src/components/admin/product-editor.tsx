"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AdminTableSkeleton,
  ConfirmDialog,
  useAdmin,
  useUnsavedChangesWarning,
} from "@/components/admin/admin-shell";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import { adminFetch, adminUploadWithProgress, can } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";

type LookupItem = { id: number; slug: string; name: string };
type Lookups = { occasions: LookupItem[]; styles: LookupItem[]; collections: LookupItem[] };

type VariantItem = {
  id?: number;
  sku: string;
  size_label: string;
  price_rupees: string;
  stock_qty: string;
};

type MediaItem = {
  id: number;
  public_url: string;
  storage_key: string;
  alt_text: string;
  sort_order: number;
};

type ProductDetail = {
  id: number;
  slug: string;
  name: string;
  occasion: string;
  style: string | null;
  short_description: string;
  description: string | null;
  seo_title: string | null;
  seo_description: string | null;
  starting_price_paise: number;
  is_featured: boolean;
  status: "draft" | "published" | "archived";
  collection_slugs: string[];
  variants: Array<{
    id: number;
    sku: string;
    size_label: string;
    price_paise: number;
    stock_qty: number | null;
  }>;
  media: MediaItem[];
};

export function ProductEditor({ productId }: { productId?: number }) {
  const router = useRouter();
  const { user, toast } = useAdmin();
  const writable = can(user, "products:write");
  const isNew = !productId;

  const [loading, setLoading] = useState(true);
  const [lookups, setLookups] = useState<Lookups>({ occasions: [], styles: [], collections: [] });
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [occasion, setOccasion] = useState("Birthday");
  const [style, setStyle] = useState("");
  const [shortDesc, setShortDesc] = useState("");
  const [description, setDescription] = useState("");
  const [seoTitle, setSeoTitle] = useState("");
  const [seoDesc, setSeoDesc] = useState("");
  const [priceRupees, setPriceRupees] = useState("1299");
  const [status, setStatus] = useState<"draft" | "published" | "archived">("draft");
  const [isFeatured, setIsFeatured] = useState(false);
  const [collectionSlugs, setCollectionSlugs] = useState<string[]>([]);
  const [variants, setVariants] = useState<VariantItem[]>([
    { sku: "", size_label: "5 x 7 ft", price_rupees: "1299", stock_qty: "" },
  ]);
  const [media, setMedia] = useState<MediaItem[]>([]);

  // Inline uploader
  const [uploadAlt, setUploadAlt] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [deleteMediaId, setDeleteMediaId] = useState<number | null>(null);

  useUnsavedChangesWarning(dirty);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const lks = await adminFetch<Lookups>(API_ROUTES.adminLookups);
      setLookups(lks);
      if (productId) {
        const p = await adminFetch<ProductDetail>(API_ROUTES.adminProduct(productId));
        setName(p.name);
        setSlug(p.slug);
        setOccasion(p.occasion);
        setStyle(p.style || "");
        setShortDesc(p.short_description);
        setDescription(p.description || "");
        setSeoTitle(p.seo_title || "");
        setSeoDesc(p.seo_description || "");
        setPriceRupees(String(Math.round(p.starting_price_paise / 100)));
        setStatus(p.status);
        setIsFeatured(p.is_featured);
        setCollectionSlugs(p.collection_slugs || []);
        setVariants(
          p.variants.map((v) => ({
            id: v.id,
            sku: v.sku,
            size_label: v.size_label,
            price_rupees: String(Math.round(v.price_paise / 100)),
            stock_qty: v.stock_qty !== null ? String(v.stock_qty) : "",
          })),
        );
        setMedia(p.media);
      }
      setDirty(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load product.");
    } finally {
      setLoading(false);
    }
  }, [productId]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(id);
  }, [loadData]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const parsedPrice = Math.round(Number(priceRupees) * 100);
    if (!name.trim() || !slug.trim() || !shortDesc.trim() || parsedPrice <= 0) {
      setError("Name, slug, short description, and a valid starting price are required.");
      return;
    }

    setSaving(true);
    try {
      if (isNew) {
        const created = await adminFetch<{ id: number }>(API_ROUTES.adminProducts, {
          method: "POST",
          body: JSON.stringify({
            name: name.trim(),
            slug: slug.trim().toLowerCase(),
            occasion,
            style: style || null,
            short_description: shortDesc.trim(),
            description: description.trim() || null,
            seo_title: seoTitle.trim() || null,
            seo_description: seoDesc.trim() || null,
            starting_price_paise: parsedPrice,
            is_featured: isFeatured,
            status,
            collection_slugs: collectionSlugs,
            variants: variants
              .filter((v) => v.sku.trim() && v.size_label.trim())
              .map((v, idx) => ({
                sku: v.sku.trim().toUpperCase(),
                size_label: v.size_label.trim(),
                price_paise: Math.max(100, Math.round(Number(v.price_rupees) * 100)),
                stock_qty: v.stock_qty.trim() ? Number(v.stock_qty) : null,
                sort_order: idx,
              })),
          }),
        });
        setDirty(false);
        toast("Product created.");
        router.push(ROUTES.adminProductEdit(created.id));
      } else if (productId) {
        await adminFetch(API_ROUTES.adminProduct(productId), {
          method: "PATCH",
          body: JSON.stringify({
            name: name.trim(),
            slug: slug.trim().toLowerCase(),
            occasion,
            style: style || null,
            short_description: shortDesc.trim(),
            description: description.trim() || null,
            seo_title: seoTitle.trim() || null,
            seo_description: seoDesc.trim() || null,
            starting_price_paise: parsedPrice,
            is_featured: isFeatured,
            status,
            collection_slugs: collectionSlugs,
          }),
        });
        // Persist variant edits
        for (const v of variants) {
          if (v.id) {
            await adminFetch(API_ROUTES.adminVariant(v.id), {
              method: "PATCH",
              body: JSON.stringify({
                sku: v.sku.trim().toUpperCase(),
                size_label: v.size_label.trim(),
                price_paise: Math.max(100, Math.round(Number(v.price_rupees) * 100)),
                stock_qty: v.stock_qty.trim() ? Number(v.stock_qty) : null,
              }),
            });
          } else if (v.sku.trim() && v.size_label.trim()) {
            await adminFetch(API_ROUTES.adminProductVariants(productId), {
              method: "POST",
              body: JSON.stringify({
                sku: v.sku.trim().toUpperCase(),
                size_label: v.size_label.trim(),
                price_paise: Math.max(100, Math.round(Number(v.price_rupees) * 100)),
                stock_qty: v.stock_qty.trim() ? Number(v.stock_qty) : null,
              }),
            });
          }
        }
        setDirty(false);
        toast("Product saved.");
        await loadData();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save product.");
    } finally {
      setSaving(false);
    }
  };

  const handlePhotoUpload = async (file: File) => {
    if (!productId) return;
    if (uploadAlt.trim().length < 3) {
      toast("Enter alt text (at least 3 chars) before uploading.", "error");
      return;
    }
    setUploading(true);
    setUploadPct(0);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("alt_text", uploadAlt.trim());
      fd.append("product_id", String(productId));
      await adminUploadWithProgress(API_ROUTES.adminMediaUpload, fd, setUploadPct);
      setUploadAlt("");
      toast("Photo uploaded and processed.");
      await loadData();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      setUploading(false);
      setUploadPct(0);
    }
  };

  const confirmDeleteMedia = async () => {
    if (!deleteMediaId) return;
    try {
      await adminFetch(API_ROUTES.adminMediaItem(deleteMediaId), { method: "DELETE" });
      toast("Photo deleted from disk and database.");
      setDeleteMediaId(null);
      await loadData();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  };

  if (loading) return <AdminTableSkeleton rows={8} />;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Eyebrow>{isNew ? "New item" : "Edit product"}</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">
            {isNew ? "Create product" : name || "Product"}
          </h1>
        </div>
        <div className="flex gap-2">
          {!isNew && slug ? (
            <Link
              href={ROUTES.product(slug)}
              className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}
            >
              View on shop
            </Link>
          ) : null}
          <Link href={ROUTES.adminProducts} className={buttonClasses({ variant: "ghost", size: "compact", className: "min-h-[44px]" })}>
            Back to list
          </Link>
        </div>
      </div>

      <form onSubmit={handleSave} className="space-y-6 rounded-[2px] border border-rule bg-white p-6">
        {error ? (
          <p role="alert" className="rounded-[2px] border border-error/30 bg-[#FEF2F2] p-3 text-sm text-error">
            {error}
          </p>
        ) : null}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="p-name" className="mb-1 block text-sm font-medium text-ink">
              Product name
            </label>
            <Input
              id="p-name"
              value={name}
              disabled={!writable}
              onChange={(e) => {
                setName(e.target.value);
                setDirty(true);
                if (isNew && !slug) {
                  setSlug(
                    e.target.value
                      .toLowerCase()
                      .replace(/[^a-z0-9]+/g, "-")
                      .replace(/^-|-$/g, ""),
                  );
                }
              }}
              required
            />
          </div>
          <div>
            <label htmlFor="p-slug" className="mb-1 block text-sm font-medium text-ink">
              Slug (auto-redirects on change)
            </label>
            <Input
              id="p-slug"
              value={slug}
              disabled={!writable}
              onChange={(e) => {
                setSlug(e.target.value.toLowerCase());
                setDirty(true);
              }}
              required
            />
          </div>

          <div>
            <label htmlFor="p-occasion" className="mb-1 block text-sm font-medium text-ink">
              Occasion
            </label>
            <select
              id="p-occasion"
              value={occasion}
              disabled={!writable}
              onChange={(e) => {
                setOccasion(e.target.value);
                setDirty(true);
              }}
              className="min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm"
            >
              {lookups.occasions.map((o) => (
                <option key={o.id} value={o.name}>
                  {o.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="p-style" className="mb-1 block text-sm font-medium text-ink">
              Style
            </label>
            <select
              id="p-style"
              value={style}
              disabled={!writable}
              onChange={(e) => {
                setStyle(e.target.value);
                setDirty(true);
              }}
              className="min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm"
            >
              <option value="">None</option>
              {lookups.styles.map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="p-price" className="mb-1 block text-sm font-medium text-ink">
              Starting price (₹)
            </label>
            <Input
              id="p-price"
              type="number"
              min="1"
              value={priceRupees}
              disabled={!writable}
              onChange={(e) => {
                setPriceRupees(e.target.value);
                setDirty(true);
              }}
              required
            />
          </div>
          <div>
            <label htmlFor="p-status" className="mb-1 block text-sm font-medium text-ink">
              Status
            </label>
            <select
              id="p-status"
              value={status}
              disabled={!writable}
              onChange={(e) => {
                setStatus(e.target.value as "draft" | "published" | "archived");
                setDirty(true);
              }}
              className="min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm"
            >
              <option value="draft">Draft</option>
              <option value="published">Live</option>
              <option value="archived">Archived</option>
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="p-short" className="mb-1 block text-sm font-medium text-ink">
            Short description
          </label>
          <Input
            id="p-short"
            value={shortDesc}
            disabled={!writable}
            onChange={(e) => {
              setShortDesc(e.target.value);
              setDirty(true);
            }}
            required
          />
        </div>

        <div>
          <label htmlFor="p-desc" className="mb-1 block text-sm font-medium text-ink">
            Full description
          </label>
          <textarea
            id="p-desc"
            rows={4}
            value={description}
            disabled={!writable}
            onChange={(e) => {
              setDescription(e.target.value);
              setDirty(true);
            }}
            className="w-full rounded-[2px] border border-rule bg-white px-3 py-2 text-sm text-ink"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="p-seo-t" className="mb-1 block text-sm font-medium text-ink">
              SEO title
            </label>
            <Input
              id="p-seo-t"
              value={seoTitle}
              disabled={!writable}
              onChange={(e) => {
                setSeoTitle(e.target.value);
                setDirty(true);
              }}
            />
          </div>
          <div>
            <label htmlFor="p-seo-d" className="mb-1 block text-sm font-medium text-ink">
              SEO description
            </label>
            <Input
              id="p-seo-d"
              value={seoDesc}
              disabled={!writable}
              onChange={(e) => {
                setSeoDesc(e.target.value);
                setDirty(true);
              }}
            />
          </div>
        </div>

        <div>
          <p className="mb-2 text-sm font-medium text-ink">Collections</p>
          <div className="flex flex-wrap gap-2">
            {lookups.collections.map((c) => {
              const checked = collectionSlugs.includes(c.slug);
              return (
                <label
                  key={c.slug}
                  className="inline-flex min-h-[38px] cursor-pointer items-center gap-2 rounded-[2px] border border-rule bg-ivory px-3 text-xs font-medium text-ink"
                >
                  <input
                    type="checkbox"
                    disabled={!writable}
                    checked={checked}
                    onChange={() => {
                      setDirty(true);
                      setCollectionSlugs((prev) =>
                        checked ? prev.filter((x) => x !== c.slug) : [...prev, c.slug],
                      );
                    }}
                  />
                  {c.name}
                </label>
              );
            })}
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            disabled={!writable}
            checked={isFeatured}
            onChange={(e) => {
              setIsFeatured(e.target.checked);
              setDirty(true);
            }}
          />
          Featured on homepage
        </label>

        {/* Variants */}
        <div className="space-y-3 border-t border-rule pt-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-2xl text-ink">Sizes & variants</h2>
            {writable ? (
              <button
                type="button"
                onClick={() => {
                  setDirty(true);
                  setVariants((prev) => [
                    ...prev,
                    { sku: "", size_label: "", price_rupees: priceRupees, stock_qty: "" },
                  ]);
                }}
                className="min-h-[38px] rounded-[2px] border border-rule bg-ivory px-3 text-xs font-medium text-ink"
              >
                + Add size
              </button>
            ) : null}
          </div>
          {variants.map((v, idx) => (
            <div key={v.id ?? `new-${idx}`} className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Input
                placeholder="SKU"
                value={v.sku}
                disabled={!writable}
                onChange={(e) => {
                  setDirty(true);
                  setVariants((prev) =>
                    prev.map((row, i) => (i === idx ? { ...row, sku: e.target.value } : row)),
                  );
                }}
              />
              <Input
                placeholder="Size (e.g. 5 x 7 ft)"
                value={v.size_label}
                disabled={!writable}
                onChange={(e) => {
                  setDirty(true);
                  setVariants((prev) =>
                    prev.map((row, i) =>
                      i === idx ? { ...row, size_label: e.target.value } : row,
                    ),
                  );
                }}
              />
              <Input
                placeholder="Price ₹"
                type="number"
                value={v.price_rupees}
                disabled={!writable}
                onChange={(e) => {
                  setDirty(true);
                  setVariants((prev) =>
                    prev.map((row, i) =>
                      i === idx ? { ...row, price_rupees: e.target.value } : row,
                    ),
                  );
                }}
              />
              <Input
                placeholder="Stock (blank = MTO)"
                type="number"
                value={v.stock_qty}
                disabled={!writable}
                onChange={(e) => {
                  setDirty(true);
                  setVariants((prev) =>
                    prev.map((row, i) =>
                      i === idx ? { ...row, stock_qty: e.target.value } : row,
                    ),
                  );
                }}
              />
            </div>
          ))}
        </div>

        {writable ? (
          <div className="flex justify-end gap-3 border-t border-rule pt-5">
            <button
              type="submit"
              disabled={saving}
              className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}
            >
              {saving ? "Saving..." : isNew ? "Create product" : "Save changes"}
            </button>
          </div>
        ) : null}
      </form>

      {!isNew ? (
        <section className="space-y-4 rounded-[2px] border border-rule bg-white p-6">
          <h2 className="font-display text-2xl text-ink">Photos</h2>
          {writable ? (
            <div className="flex flex-wrap items-end gap-3 rounded-[2px] border border-dashed border-rule bg-ivory/60 p-4">
              <div className="min-w-[220px] flex-1">
                <label htmlFor="prod-alt" className="mb-1 block text-xs font-medium text-ink">
                  Required alt text
                </label>
                <Input
                  id="prod-alt"
                  placeholder="Describe the backdrop photo"
                  value={uploadAlt}
                  onChange={(e) => setUploadAlt(e.target.value)}
                />
              </div>
              <label className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px] cursor-pointer" })}>
                {uploading ? `Uploading ${uploadPct}%` : "Upload photo"}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp,image/avif"
                  className="sr-only"
                  disabled={uploading}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void handlePhotoUpload(f);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4">
            {media.map((m) => (
              <div key={m.id} className="rounded-[2px] border border-rule bg-ivory/40 p-2">
                <MediaImage
                  objectKey={m.public_url}
                  variant="thumb"
                  alt={m.alt_text}
                  width={240}
                  height={180}
                  className="aspect-[4/3] w-full rounded-[2px] object-cover"
                />
                <p className="mt-2 truncate text-xs text-ink">{m.alt_text}</p>
                {writable ? (
                  <button
                    type="button"
                    onClick={() => setDeleteMediaId(m.id)}
                    className="mt-2 text-xs font-medium text-error hover:underline"
                  >
                    Delete
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <ConfirmDialog
        open={deleteMediaId !== null}
        title="Delete photo?"
        message="This removes the file and all generated sizes from disk and MySQL."
        confirmLabel="Delete photo"
        onConfirm={confirmDeleteMedia}
        onCancel={() => setDeleteMediaId(null)}
      />
    </div>
  );
}
