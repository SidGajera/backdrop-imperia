"use client";

import {
  ArrowDown,
  ArrowUp,
  Copy,
  ExternalLink,
  Eye,
  EyeOff,
  GripVertical,
  MessageCircle,
  Monitor,
  Pencil,
  Plus,
  RotateCcw,
  Smartphone,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ConfirmDialog,
  useAdmin,
  useUnsavedChangesWarning,
} from "@/components/admin/admin-shell";
import { renderHeadlineWithAccent } from "@/lib/headline";
import { MediaImage } from "@/components/ui/media-image";
import { AdminApiError, adminFetch, can } from "@/lib/admin-client";
import { formatInrFromPaise } from "@/lib/api-client";
import { API_ROUTES } from "@/lib/api-routes";
import { cn } from "@/lib/cn";
import { ROUTES } from "@/lib/routes";

type AdminHeroSlide = {
  id: number;
  public_id: string;
  product_id: number | null;
  product_slug: string | null;
  product_name: string | null;
  product_status: string | null;
  collection_id: number | null;
  media_asset_id: number | null;
  thumb_key: string | null;
  alt_text: string | null;
  title: string | null;
  short_line: string | null;
  occasion_label: string | null;
  eyebrow: string | null;
  headline: string | null;
  accent_word: string | null;
  description: string | null;
  primary_label: string | null;
  primary_link: string | null;
  secondary_label: string | null;
  secondary_link: string | null;
  show_quick_add: boolean;
  show_whatsapp: boolean;
  image_caption: string | null;
  price_source: string;
  live_price_paise: number | null;
  in_stock_count: number;
  cta_set: string;
  starts_at: string | null;
  ends_at: string | null;
  sort_order: number;
  is_visible: boolean;
  status: string;
  is_eligible_live: boolean;
  issues: string[];
  deleted_at: string | null;
  updated_at: string | null;
};

type SliderSettings = {
  enabled: boolean;
  auto_advance: boolean;
  interval_ms: number;
};

type AdminProductOption = {
  id: number;
  name: string;
  slug: string;
  status: string;
};

type FormState = {
  id: number | null;
  product_id: string;
  occasion_label: string;
  eyebrow: string;
  headline: string;
  accent_word: string;
  description: string;
  primary_label: string;
  primary_link: string;
  secondary_label: string;
  secondary_link: string;
  image_caption: string;
  show_quick_add: boolean;
  show_whatsapp: boolean;
  cta_set: "full" | "view_whatsapp" | "view_only";
  starts_at: string;
  ends_at: string;
  sort_order: string;
  is_visible: boolean;
  status: "published" | "draft" | "archived";
};

const EMPTY_FORM: FormState = {
  id: null,
  product_id: "",
  occasion_label: "",
  eyebrow: "",
  headline: "",
  accent_word: "",
  description: "",
  primary_label: "",
  primary_link: "",
  secondary_label: "",
  secondary_link: "",
  image_caption: "",
  show_quick_add: true,
  show_whatsapp: true,
  cta_set: "full",
  starts_at: "",
  ends_at: "",
  sort_order: "0",
  is_visible: true,
  status: "published",
};

function toDateTimeLocal(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function isSafeLink(url: string): boolean {
  const clean = url.trim();
  if (!clean) return true;
  if (clean.startsWith("/") || clean.startsWith("#") || clean.startsWith("?")) {
    return !clean.startsWith("//");
  }
  try {
    return new URL(clean).protocol === "https:";
  } catch {
    return false;
  }
}

function accentInHeadline(accent: string, headline: string): boolean {
  const clean = accent.trim();
  if (!clean) return true;
  const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(^|[^\\w])(${escaped})(?=$|[^\\w])`, "i").test(headline);
}

export function HeroSlidesView() {
  const { user, toast } = useAdmin();
  const canWrite = can(user, "cms:write");

  const [slides, setSlides] = useState<AdminHeroSlide[]>([]);
  const [settings, setSettings] = useState<SliderSettings>({
    enabled: true,
    auto_advance: false,
    interval_ms: 6000,
  });
  const [products, setProducts] = useState<AdminProductOption[]>([]);
  const [includeDeleted, setIncludeDeleted] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingSettings, setSavingSettings] = useState(false);
  const [savingSlide, setSavingSlide] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [previewMode, setPreviewMode] = useState<"desktop" | "mobile">("desktop");
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<AdminHeroSlide | null>(null);
  const [dragId, setDragId] = useState<number | null>(null);

  useUnsavedChangesWarning(dirty);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const qs = includeDeleted ? "?include_deleted=true" : "";
      const [res, prodRes] = await Promise.all([
        adminFetch<{ settings: SliderSettings; items: AdminHeroSlide[] }>(
          `${API_ROUTES.adminHeroSlides}${qs}`,
        ),
        adminFetch<{ items: AdminProductOption[] }>(
          `${API_ROUTES.adminProducts}?limit=100`,
        ).catch(() => ({ items: [] })),
      ]);
      setSlides(res.items ?? []);
      if (res.settings) setSettings(res.settings);
      setProducts(prodRes.items ?? []);
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not load hero slides.",
        "error",
      );
    } finally {
      setLoading(false);
    }
  }, [includeDeleted, toast]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadAll();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadAll]);

  const handleSaveSettings = async () => {
    setSavingSettings(true);
    try {
      const updated = await adminFetch<SliderSettings>(
        API_ROUTES.adminHeroSliderSettings,
        {
          method: "PATCH",
          body: JSON.stringify({
            enabled: settings.enabled,
            auto_advance: settings.auto_advance,
            interval_ms: Math.max(3000, Math.min(20000, Number(settings.interval_ms) || 6000)),
          }),
        },
      );
      setSettings(updated);
      toast("Hero slider settings saved.");
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not save settings.",
        "error",
      );
    } finally {
      setSavingSettings(false);
    }
  };

  const openCreate = () => {
    setForm({
      ...EMPTY_FORM,
      sort_order: String(slides.length),
    });
    setFormError(null);
    setDirty(false);
    setFormOpen(true);
  };

  const openEdit = (slide: AdminHeroSlide) => {
    setForm({
      id: slide.id,
      product_id: slide.product_id ? String(slide.product_id) : "",
      occasion_label: slide.occasion_label ?? "",
      eyebrow: slide.eyebrow ?? "",
      headline: slide.headline ?? slide.title ?? "",
      accent_word: slide.accent_word ?? "",
      description: slide.description ?? slide.short_line ?? "",
      primary_label: slide.primary_label ?? "",
      primary_link: slide.primary_link ?? "",
      secondary_label: slide.secondary_label ?? "",
      secondary_link: slide.secondary_link ?? "",
      image_caption: slide.image_caption ?? slide.title ?? "",
      show_quick_add: slide.show_quick_add ?? true,
      show_whatsapp: slide.show_whatsapp ?? true,
      cta_set: (slide.cta_set as FormState["cta_set"]) || "full",
      starts_at: toDateTimeLocal(slide.starts_at),
      ends_at: toDateTimeLocal(slide.ends_at),
      sort_order: String(slide.sort_order),
      is_visible: slide.is_visible,
      status: (slide.status as FormState["status"]) || "published",
    });
    setFormError(null);
    setDirty(false);
    setFormOpen(true);
  };

  const handleSaveSlide = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!form.product_id) {
      setFormError("Please select a product for live price and stock.");
      return;
    }
    if (form.accent_word.trim() && !form.headline.trim()) {
      setFormError("Enter a headline before setting an accent word.");
      return;
    }
    if (
      form.accent_word.trim() &&
      !accentInHeadline(form.accent_word, form.headline)
    ) {
      setFormError("Accent word must appear as a word inside the headline.");
      return;
    }
    if (!isSafeLink(form.primary_link)) {
      setFormError("Primary link must start with / or https.");
      return;
    }
    if (!isSafeLink(form.secondary_link)) {
      setFormError("Secondary link must start with / or https.");
      return;
    }

    setSavingSlide(true);
    const payload = {
      product_id: Number(form.product_id),
      occasion_label: form.occasion_label.trim() || null,
      title: form.headline.trim() || null,
      short_line: form.description.trim().slice(0, 280) || null,
      eyebrow: form.eyebrow.trim() || null,
      headline: form.headline.trim() || null,
      accent_word: form.accent_word.trim() || null,
      description: form.description.trim() || null,
      primary_label: form.primary_label.trim() || null,
      primary_link: form.primary_link.trim() || null,
      secondary_label: form.secondary_label.trim() || null,
      secondary_link: form.secondary_link.trim() || null,
      image_caption: form.image_caption.trim() || null,
      show_quick_add: form.show_quick_add,
      show_whatsapp: form.show_whatsapp,
      price_source: "product",
      cta_set: form.cta_set,
      starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
      ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      sort_order: Number(form.sort_order) || 0,
      is_visible: form.is_visible,
      status: form.status,
    };
    try {
      if (form.id !== null) {
        await adminFetch(API_ROUTES.adminHeroSlide(form.id), {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        toast("Slide updated.");
      } else {
        await adminFetch(API_ROUTES.adminHeroSlides, {
          method: "POST",
          body: JSON.stringify(payload),
        });
        toast("Slide added.");
      }
      setDirty(false);
      setFormOpen(false);
      await loadAll();
    } catch (err) {
      setFormError(
        err instanceof AdminApiError ? err.message : "Could not save this slide.",
      );
    } finally {
      setSavingSlide(false);
    }
  };

  const handleDuplicate = async (slide: AdminHeroSlide) => {
    try {
      await adminFetch(API_ROUTES.adminHeroSlideDuplicate(slide.id), {
        method: "POST",
      });
      toast("Slide duplicated as draft.");
      await loadAll();
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not duplicate slide.",
        "error",
      );
    }
  };

  const commitOrder = async (nextList: AdminHeroSlide[]) => {
    setSlides(nextList);
    try {
      await adminFetch(API_ROUTES.adminHeroSlidesReorder, {
        method: "POST",
        body: JSON.stringify({ ids: nextList.map((s) => s.id) }),
      });
      toast("Slide order saved.");
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not reorder slides.",
        "error",
      );
      await loadAll();
    }
  };

  const moveSlide = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= slides.length) return;
    const copy = [...slides];
    const [moved] = copy.splice(index, 1);
    if (!moved) return;
    copy.splice(target, 0, moved);
    void commitOrder(copy);
  };

  const handleDrop = (targetId: number) => {
    if (dragId === null || dragId === targetId) return;
    const fromIdx = slides.findIndex((s) => s.id === dragId);
    const toIdx = slides.findIndex((s) => s.id === targetId);
    if (fromIdx < 0 || toIdx < 0) return;
    const copy = [...slides];
    const [moved] = copy.splice(fromIdx, 1);
    if (!moved) return;
    copy.splice(toIdx, 0, moved);
    setDragId(null);
    void commitOrder(copy);
  };

  const toggleVisibility = async (slide: AdminHeroSlide) => {
    try {
      await adminFetch(API_ROUTES.adminHeroSlide(slide.id), {
        method: "PATCH",
        body: JSON.stringify({
          product_id: slide.product_id,
          collection_id: slide.collection_id,
          media_asset_id: slide.media_asset_id,
          title: slide.title,
          short_line: slide.short_line,
          occasion_label: slide.occasion_label,
          eyebrow: slide.eyebrow,
          headline: slide.headline,
          accent_word: slide.accent_word,
          description: slide.description,
          primary_label: slide.primary_label,
          primary_link: slide.primary_link,
          secondary_label: slide.secondary_label,
          secondary_link: slide.secondary_link,
          image_caption: slide.image_caption,
          show_quick_add: slide.show_quick_add,
          show_whatsapp: slide.show_whatsapp,
          price_source: slide.price_source,
          cta_set: slide.cta_set,
          starts_at: slide.starts_at,
          ends_at: slide.ends_at,
          sort_order: slide.sort_order,
          is_visible: !slide.is_visible,
          status: slide.status,
        }),
      });
      toast(slide.is_visible ? "Slide hidden." : "Slide visible.");
      await loadAll();
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not update visibility.",
        "error",
      );
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await adminFetch(API_ROUTES.adminHeroSlide(deleteTarget.id), {
        method: "DELETE",
      });
      toast("Slide moved to trash (restorable for 30 days).");
      setDeleteTarget(null);
      await loadAll();
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not delete slide.",
        "error",
      );
    }
  };

  const handleRestore = async (slide: AdminHeroSlide) => {
    try {
      await adminFetch(API_ROUTES.adminHeroSlideRestore(slide.id), {
        method: "POST",
      });
      toast("Slide restored.");
      await loadAll();
    } catch (err) {
      toast(
        err instanceof AdminApiError ? err.message : "Could not restore slide.",
        "error",
      );
    }
  };

  const selectedProduct = products.find((p) => String(p.id) === form.product_id);
  const editingSlide = form.id !== null ? slides.find((s) => s.id === form.id) : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-ink">Hero slider (v2)</h1>
          <p className="mt-1 text-sm text-muted">
            Manage whole-hero slides (eyebrow, headline with italic accent word, description,
            buttons, caption, schedule, and auto-advance). Empty lists automatically use
            featured in-stock products with the default hero copy on slide 1.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href={ROUTES.home}
            target="_blank"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-[2px] border border-rule bg-white px-4 text-sm font-medium text-ink hover:bg-linen"
          >
            <span>View on site</span>
            <ExternalLink className="h-4 w-4" aria-hidden="true" />
          </Link>
          {canWrite ? (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-[2px] bg-ink px-4 text-sm font-medium text-ivory hover:bg-ink-hover"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Add slide</span>
            </button>
          ) : null}
        </div>
      </div>

      {/* Settings Card */}
      <section className="rounded-[2px] border border-rule bg-white p-5">
        <h2 className="font-display text-xl text-ink">Slider settings</h2>
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3 sm:items-end">
          <label className="flex min-h-[44px] items-center gap-3 text-sm text-ink">
            <input
              type="checkbox"
              disabled={!canWrite}
              checked={settings.enabled}
              onChange={(e) =>
                setSettings((s) => ({ ...s, enabled: e.target.checked }))
              }
              className="h-5 w-5 accent-ink"
            />
            <span>Enable hero slider (off shows single hero)</span>
          </label>
          <label className="flex min-h-[44px] items-center gap-3 text-sm text-ink">
            <input
              type="checkbox"
              disabled={!canWrite}
              checked={settings.auto_advance}
              onChange={(e) =>
                setSettings((s) => ({ ...s, auto_advance: e.target.checked }))
              }
              className="h-5 w-5 accent-ink"
            />
            <span>Auto-advance (off by default)</span>
          </label>
          <div className="flex items-end gap-2">
            <label className="flex-1 text-xs font-medium text-muted">
              Interval (ms)
              <input
                type="number"
                min={3000}
                max={20000}
                step={500}
                disabled={!canWrite}
                value={settings.interval_ms}
                onChange={(e) =>
                  setSettings((s) => ({
                    ...s,
                    interval_ms: Number(e.target.value),
                  }))
                }
                className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-ivory px-3 text-sm text-ink"
              />
            </label>
            {canWrite ? (
              <button
                type="button"
                disabled={savingSettings}
                onClick={() => void handleSaveSettings()}
                className="min-h-[44px] rounded-[2px] bg-ink px-4 text-sm font-medium text-ivory hover:bg-ink-hover disabled:opacity-50"
              >
                {savingSettings ? "Saving..." : "Save"}
              </button>
            ) : null}
          </div>
        </div>
      </section>

      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          {slides.length} configured slide{slides.length === 1 ? "" : "s"}
          {slides.length === 0 ? " (using featured in-stock fallback on storefront)" : ""}
        </p>
        <label className="flex min-h-[44px] items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            checked={includeDeleted}
            onChange={(e) => setIncludeDeleted(e.target.checked)}
            className="h-4 w-4 accent-ink"
          />
          <span>Show deleted</span>
        </label>
      </div>

      {/* Slides list */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((k) => (
            <div key={k} className="h-24 animate-pulse rounded-[2px] border border-rule bg-linen/50" />
          ))}
        </div>
      ) : slides.length === 0 ? (
        <div className="rounded-[2px] border border-dashed border-rule bg-ivory p-8 text-center">
          <p className="font-display text-2xl text-ink">No custom slides yet</p>
          <p className="mt-2 text-sm text-muted">
            The storefront is currently displaying 4 featured in-stock products with the
            default hero copy on slide 1. Add slides here to customize every headline,
            accent word, button, image caption, and schedule.
          </p>
        </div>
      ) : (
        <ul className="space-y-3" aria-label="Configured hero slides">
          {slides.map((slide, idx) => (
            <li
              key={slide.id}
              draggable={canWrite && !slide.deleted_at}
              onDragStart={() => setDragId(slide.id)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => handleDrop(slide.id)}
              className={cn(
                "flex flex-col gap-3 rounded-[2px] border bg-white p-4 sm:flex-row sm:items-center",
                slide.deleted_at ? "border-error/40 bg-error/5" : "border-rule",
              )}
            >
              <div className="flex items-center gap-3">
                {canWrite && !slide.deleted_at ? (
                  <span aria-hidden="true" className="hidden cursor-grab text-muted sm:inline-flex">
                    <GripVertical className="h-5 w-5" />
                  </span>
                ) : null}
                <div className="relative h-20 w-16 shrink-0 overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                  {slide.thumb_key ? (
                    <MediaImage
                      objectKey={slide.thumb_key}
                      alt={slide.alt_text || slide.product_name || "Slide photo"}
                      variant="thumb"
                      fill
                      className="object-cover"
                    />
                  ) : null}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-display text-xl text-ink">
                      {slide.headline || slide.title || slide.product_name || "Unlinked slide"}
                    </p>
                    <span className="rounded-full border border-rule bg-ivory px-2.5 py-0.5 text-xs text-ink">
                      {slide.occasion_label || "No chip label"}
                    </span>
                    <span
                      className={cn(
                        "rounded-full px-2.5 py-0.5 text-xs font-medium",
                        slide.is_eligible_live ? "bg-ink text-ivory" : "bg-linen text-gold-text",
                      )}
                    >
                      {slide.is_eligible_live ? "Live" : "Skipped"}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-muted">
                    {slide.live_price_paise !== null
                      ? `Live price: ${formatInrFromPaise(slide.live_price_paise)}`
                      : "No price"}{" "}
                    | Sizes: {slide.in_stock_count} | Quick add:{" "}
                    {slide.show_quick_add ? "On" : "Off"} | WhatsApp:{" "}
                    {slide.show_whatsapp ? "On" : "Off"}
                  </p>
                  {slide.issues.length > 0 ? (
                    <p className="mt-1 text-xs text-error">
                      Not shown on site: {slide.issues.join(", ")}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 sm:ml-auto">
                {canWrite && !slide.deleted_at ? (
                  <>
                    <button
                      type="button"
                      disabled={idx === 0}
                      aria-label={`Move slide ${idx + 1} up`}
                      onClick={() => moveSlide(idx, -1)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen disabled:opacity-40"
                    >
                      <ArrowUp className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      disabled={idx === slides.length - 1}
                      aria-label={`Move slide ${idx + 1} down`}
                      onClick={() => moveSlide(idx, 1)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen disabled:opacity-40"
                    >
                      <ArrowDown className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label="Duplicate slide"
                      onClick={() => void handleDuplicate(slide)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen"
                    >
                      <Copy className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label={slide.is_visible ? "Hide slide" : "Show slide"}
                      onClick={() => void toggleVisibility(slide)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen"
                    >
                      {slide.is_visible ? (
                        <Eye className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <EyeOff className="h-4 w-4" aria-hidden="true" />
                      )}
                    </button>
                    <button
                      type="button"
                      aria-label="Edit slide"
                      onClick={() => openEdit(slide)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen"
                    >
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label="Delete slide"
                      onClick={() => setDeleteTarget(slide)}
                      className="flex h-11 w-11 items-center justify-center rounded-[2px] border border-error/40 text-error hover:bg-error/10"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </>
                ) : null}
                {canWrite && slide.deleted_at ? (
                  <button
                    type="button"
                    onClick={() => void handleRestore(slide)}
                    className="inline-flex min-h-[44px] items-center gap-1.5 rounded-[2px] border border-rule bg-white px-3 text-sm font-medium text-ink hover:bg-linen"
                  >
                    <RotateCcw className="h-4 w-4" aria-hidden="true" />
                    <span>Restore</span>
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}

      {/* Add / Edit Dialog with Live Desktop/Mobile Preview */}
      {formOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="hero-slide-form-title"
        >
          <form
            onSubmit={(e) => void handleSaveSlide(e)}
            className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-[2px] border border-rule bg-ivory p-6 shadow-xl"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="hero-slide-form-title" className="font-display text-2xl text-ink">
                {form.id !== null ? "Edit hero slide" : "Add hero slide"}
              </h2>
              <div className="flex items-center gap-1 rounded-[2px] border border-rule bg-white p-1">
                <button
                  type="button"
                  onClick={() => setPreviewMode("desktop")}
                  className={cn(
                    "inline-flex min-h-[36px] items-center gap-1.5 rounded-[2px] px-3 text-xs font-medium",
                    previewMode === "desktop" ? "bg-ink text-ivory" : "text-ink",
                  )}
                >
                  <Monitor className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Desktop</span>
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewMode("mobile")}
                  className={cn(
                    "inline-flex min-h-[36px] items-center gap-1.5 rounded-[2px] px-3 text-xs font-medium",
                    previewMode === "mobile" ? "bg-ink text-ivory" : "text-ink",
                  )}
                >
                  <Smartphone className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Mobile</span>
                </button>
              </div>
            </div>

            {formError ? (
              <p role="alert" className="mt-3 rounded-[2px] bg-error/10 p-3 text-sm text-error">
                {formError}
              </p>
            ) : null}

            {/* Live whole-hero preview */}
            <div className="mt-4 rounded-[2px] border border-rule bg-linen/45 p-4">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                Live preview ({previewMode})
              </p>
              <div
                className={cn(
                  "mx-auto grid gap-4 rounded-[2px] border border-rule bg-ivory p-4",
                  previewMode === "desktop" ? "grid-cols-12 items-center" : "max-w-[300px] grid-cols-1",
                )}
              >
                <div className={previewMode === "desktop" ? "col-span-7" : "order-2"}>
                  {form.eyebrow ? (
                    <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-gold-text">
                      {form.eyebrow}
                    </p>
                  ) : null}
                  <p className="mt-1 font-display text-2xl leading-tight text-ink">
                    {renderHeadlineWithAccent(
                      form.headline || selectedProduct?.name || "Headline preview",
                      form.accent_word,
                    )}
                  </p>
                  {form.description ? (
                    <p className="mt-1.5 text-xs text-muted">{form.description}</p>
                  ) : null}
                  <div className="mt-3 flex flex-wrap items-center gap-1.5">
                    {form.primary_label ? (
                      <span className="inline-flex h-8 items-center rounded-[2px] bg-ink px-3 text-[11px] text-ivory">
                        {form.primary_label}
                      </span>
                    ) : null}
                    {form.secondary_label ? (
                      <span className="inline-flex h-8 items-center rounded-[2px] border border-ink px-3 text-[11px] text-ink">
                        {form.secondary_label}
                      </span>
                    ) : null}
                    {form.show_whatsapp ? (
                      <span className="inline-flex h-8 w-8 items-center justify-center rounded-[2px] border border-rule text-ink">
                        <MessageCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                    ) : null}
                  </div>
                </div>
                <div className={previewMode === "desktop" ? "col-span-5" : "order-1"}>
                  <div className="relative aspect-[4/5] w-full overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                    {editingSlide?.thumb_key ? (
                      <MediaImage
                        objectKey={editingSlide.thumb_key}
                        alt={editingSlide.alt_text || "Preview"}
                        variant="thumb"
                        fill
                        className="object-cover"
                      />
                    ) : null}
                    <div className="absolute inset-x-0 bottom-0 bg-ink/85 p-2 text-[10px] text-ivory">
                      {form.image_caption || selectedProduct?.name || "Caption"}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <label className="block text-sm font-medium text-ink sm:col-span-2">
                Linked product (live price & stock)
                <select
                  required
                  value={form.product_id}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, product_id: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                >
                  <option value="">Choose a product...</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.status})
                    </option>
                  ))}
                </select>
              </label>

              <label className="block text-sm font-medium text-ink">
                Eyebrow ({form.eyebrow.length}/120)
                <input
                  type="text"
                  maxLength={120}
                  value={form.eyebrow}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, eyebrow: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Chip label ({form.occasion_label.length}/60)
                <input
                  type="text"
                  maxLength={60}
                  value={form.occasion_label}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, occasion_label: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Headline ({form.headline.length}/140)
                <input
                  type="text"
                  maxLength={140}
                  value={form.headline}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, headline: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Italic accent word (must appear in headline)
                <input
                  type="text"
                  maxLength={60}
                  value={form.accent_word}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, accent_word: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink sm:col-span-2">
                Description ({form.description.length}/320)
                <textarea
                  rows={2}
                  maxLength={320}
                  value={form.description}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, description: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block w-full rounded-[2px] border border-rule bg-white px-3 py-2 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Primary button label ({form.primary_label.length}/60)
                <input
                  type="text"
                  maxLength={60}
                  value={form.primary_label}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, primary_label: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Primary button link (internal path or https)
                <input
                  type="text"
                  maxLength={300}
                  value={form.primary_link}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, primary_link: e.target.value }));
                    setDirty(true);
                  }}
                  placeholder="/shop"
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Secondary button label ({form.secondary_label.length}/60)
                <input
                  type="text"
                  maxLength={60}
                  value={form.secondary_label}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, secondary_label: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Secondary button link (internal path or https)
                <input
                  type="text"
                  maxLength={300}
                  value={form.secondary_link}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, secondary_link: e.target.value }));
                    setDirty(true);
                  }}
                  placeholder="/custom"
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Image caption ({form.image_caption.length}/160)
                <input
                  type="text"
                  maxLength={160}
                  value={form.image_caption}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, image_caption: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Status
                <select
                  value={form.status}
                  onChange={(e) => {
                    setForm((f) => ({
                      ...f,
                      status: e.target.value as FormState["status"],
                    }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft</option>
                  <option value="archived">Archived</option>
                </select>
              </label>

              <label className="block text-sm font-medium text-ink">
                Start date (optional)
                <input
                  type="datetime-local"
                  value={form.starts_at}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, starts_at: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                End date (optional)
                <input
                  type="datetime-local"
                  value={form.ends_at}
                  onChange={(e) => {
                    setForm((f) => ({ ...f, ends_at: e.target.value }));
                    setDirty(true);
                  }}
                  className="mt-1 block min-h-[44px] w-full rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
                />
              </label>

              <div className="flex flex-wrap gap-6 sm:col-span-2">
                <label className="flex min-h-[44px] items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={form.show_quick_add}
                    onChange={(e) => {
                      setForm((f) => ({ ...f, show_quick_add: e.target.checked }));
                      setDirty(true);
                    }}
                    className="h-5 w-5 accent-ink"
                  />
                  <span>Show Quick add</span>
                </label>
                <label className="flex min-h-[44px] items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={form.show_whatsapp}
                    onChange={(e) => {
                      setForm((f) => ({ ...f, show_whatsapp: e.target.checked }));
                      setDirty(true);
                    }}
                    className="h-5 w-5 accent-ink"
                  />
                  <span>Show WhatsApp button</span>
                </label>
                <label className="flex min-h-[44px] items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={form.is_visible}
                    onChange={(e) => {
                      setForm((f) => ({ ...f, is_visible: e.target.checked }));
                      setDirty(true);
                    }}
                    className="h-5 w-5 accent-ink"
                  />
                  <span>Visible on storefront</span>
                </label>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                disabled={savingSlide}
                onClick={() => {
                  setDirty(false);
                  setFormOpen(false);
                }}
                className="min-h-[44px] rounded-[2px] border border-rule bg-white px-4 text-sm font-medium text-ink hover:bg-linen"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={savingSlide}
                className="min-h-[44px] rounded-[2px] bg-ink px-5 text-sm font-medium text-ivory hover:bg-ink-hover disabled:opacity-50"
              >
                {savingSlide ? "Saving..." : "Save slide"}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete hero slide?"
        message="This moves the slide to trash. You can restore it within 30 days using the Show deleted toggle."
        confirmLabel="Delete slide"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
