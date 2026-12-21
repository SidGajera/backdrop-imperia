"use client";

import { UploadCloud } from "lucide-react";
import { useCallback, useEffect, useState, type DragEvent } from "react";
import {
  AdminEmptyState,
  AdminTableSkeleton,
  ConfirmDialog,
  useAdmin,
} from "@/components/admin/admin-shell";
import { MediaQuarantinePanel } from "@/components/admin/media-quarantine-panel";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import { adminFetch, adminUploadWithProgress, can } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";

type MediaRow = {
  id: number;
  storage_key: string;
  public_url: string;
  alt_text: string;
  product_id: number | null;
  sort_order: number;
  is_primary: boolean;
  width: number | null;
  height: number | null;
};

type PagedMedia = { items: MediaRow[]; next_cursor: number | null; has_more: boolean };

export function MediaLibraryView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "media:write");
  const deletable = can(user, "media:delete");

  const [items, setItems] = useState<MediaRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [nextCursor, setNextCursor] = useState<number | null>(null);
  const [altText, setAltText] = useState("");
  const [productIdInput, setProductIdInput] = useState("");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState<Record<string, number>>({});
  const [deleteId, setDeleteId] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async (cursor?: number | null, append = false) => {
    if (!append) setLoading(true);
    try {
      const qs = new URLSearchParams({ limit: "36" });
      if (cursor) qs.set("before_id", String(cursor));
      const res = await adminFetch<PagedMedia>(`${API_ROUTES.adminMedia}?${qs.toString()}`);
      setItems((prev) => (append ? [...prev, ...res.items] : res.items));
      setNextCursor(res.next_cursor);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not load media.", "error");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load(null, false);
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const uploadFiles = async (files: FileList | File[]) => {
    const list = Array.from(files);
    if (list.length === 0) return;
    if (altText.trim().length < 3) {
      toast("Alt text is required before uploading (min 3 characters).", "error");
      return;
    }
    setUploading(true);
    for (const file of list) {
      const key = `${file.name}-${Date.now()}`;
      setProgress((prev) => ({ ...prev, [key]: 0 }));
      try {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("alt_text", altText.trim());
        if (productIdInput.trim()) fd.append("product_id", productIdInput.trim());
        await adminUploadWithProgress(API_ROUTES.adminMediaUpload, fd, (pct) => {
          setProgress((prev) => ({ ...prev, [key]: pct }));
        });
        toast(`Uploaded ${file.name}.`);
      } catch (err) {
        toast(err instanceof Error ? err.message : `Failed ${file.name}`, "error");
      }
    }
    setUploading(false);
    setProgress({});
    await load(null, false);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (writable) void uploadFiles(e.dataTransfer.files);
  };

  const makePrimary = async (row: MediaRow) => {
    if (!row.product_id) return;
    try {
      await adminFetch(API_ROUTES.adminMediaItem(row.id), {
        method: "PATCH",
        body: JSON.stringify({ is_primary: true }),
      });
      toast("Updated primary image.");
      await load(null, false);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not update.", "error");
    }
  };

  const confirmDelete = async () => {
    if (!deleteId) return;
    setDeleting(true);
    try {
      await adminFetch(API_ROUTES.adminMediaItem(deleteId), { method: "DELETE" });
      toast("Deleted media from disk and database.");
      setDeleteId(null);
      await load(null, false);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Eyebrow>Assets</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Media library</h1>
      </div>

      {writable ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`rounded-[2px] border-2 border-dashed p-6 transition-colors ${
            dragging ? "border-ink bg-linen/70" : "border-rule bg-white"
          }`}
        >
          <div className="flex flex-col items-center gap-3 text-center">
            <UploadCloud className="h-8 w-8 text-muted" />
            <p className="text-sm font-medium text-ink">
              Drag and drop photos here, or pick multiple files
            </p>
            <p className="text-xs text-muted">
              EXIF GPS is stripped, content type and size are verified, and AVIF/WebP sizes are
              saved into the sharded /media layout.
            </p>
          </div>
          <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-3">
            <Input
              aria-label="Required alt text"
              placeholder="Required alt text (min 3 chars)"
              value={altText}
              onChange={(e) => setAltText(e.target.value)}
            />
            <Input
              aria-label="Optional product ID"
              placeholder="Product ID (optional)"
              type="number"
              value={productIdInput}
              onChange={(e) => setProductIdInput(e.target.value)}
            />
            <label className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px] cursor-pointer text-center" })}>
              {uploading ? "Uploading..." : "Select photos"}
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp,image/avif"
                className="sr-only"
                disabled={uploading}
                onChange={(e) => {
                  if (e.target.files) void uploadFiles(e.target.files);
                  e.target.value = "";
                }}
              />
            </label>
          </div>
          {Object.entries(progress).length > 0 ? (
            <div className="mt-4 space-y-2">
              {Object.entries(progress).map(([k, pct]) => (
                <div key={k} className="h-2 overflow-hidden rounded bg-linen">
                  <div className="h-full bg-ink transition-all" style={{ width: `${pct}%` }} />
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {loading ? (
        <AdminTableSkeleton rows={6} />
      ) : items.length === 0 ? (
        <AdminEmptyState
          title="No media assets"
          description="Upload your first backdrop photo above."
        />
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
          {items.map((m) => (
            <article key={m.id} className="flex flex-col rounded-[2px] border border-rule bg-white p-2">
              <div className="relative aspect-[4/3] overflow-hidden rounded-[2px] bg-placeholder">
                <MediaImage
                  objectKey={m.storage_key}
                  variant="thumb"
                  alt={m.alt_text}
                  fill
                  className="object-cover"
                />
                {m.is_primary ? (
                  <span className="absolute left-1.5 top-1.5 rounded-[2px] bg-ink px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-ivory">
                    Primary
                  </span>
                ) : null}
              </div>
              <p className="mt-2 line-clamp-2 text-xs font-medium text-ink">{m.alt_text}</p>
              <p className="mt-0.5 truncate text-[11px] text-muted">{m.storage_key}</p>
              <div className="mt-auto flex items-center justify-between gap-2 pt-2">
                {writable && m.product_id && !m.is_primary ? (
                  <button
                    type="button"
                    onClick={() => makePrimary(m)}
                    className="text-xs font-medium text-ink hover:underline"
                  >
                    Set primary
                  </button>
                ) : (
                  <span className="text-[11px] text-muted">
                    {m.product_id ? `P#${m.product_id}` : "Site"}
                  </span>
                )}
                {deletable ? (
                  <button
                    type="button"
                    onClick={() => setDeleteId(m.id)}
                    className="text-xs font-medium text-error hover:underline"
                  >
                    Delete
                  </button>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      )}

      {nextCursor ? (
        <div className="flex justify-center">
          <button
            type="button"
            onClick={() => load(nextCursor, true)}
            className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}
          >
            Load more
          </button>
        </div>
      ) : null}

      <MediaQuarantinePanel />

      <ConfirmDialog
        open={deleteId !== null}
        title="Delete media asset?"
        message="This permanently removes the image and all derived sizes from disk and MySQL."
        confirmLabel="Delete"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
}
