"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AdminEmptyState,
  AdminTableSkeleton,
  useAdmin,
} from "@/components/admin/admin-shell";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import { adminFetch, can, rupeesFromPaise } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";

type ProductRow = {
  id: number;
  slug: string;
  name: string;
  occasion: string;
  style: string | null;
  starting_price_paise: number;
  status: string;
  variants: Array<{ id: number; sku: string; size_label: string; price_paise: number }>;
  media: Array<{ id: number; public_url: string; alt_text: string }>;
};

type PagedProducts = {
  items: ProductRow[];
  next_cursor: number | null;
  has_more: boolean;
};

export function ProductsView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "products:write");
  const [items, setItems] = useState<ProductRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [nextCursor, setNextCursor] = useState<number | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [bulkBusy, setBulkBusy] = useState(false);

  const load = useCallback(
    async (cursor?: number | null, append = false) => {
      if (!append) setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams();
        if (query.trim()) params.set("q", query.trim());
        if (statusFilter) params.set("status", statusFilter);
        if (cursor) params.set("before_id", String(cursor));
        params.set("limit", "25");
        const res = await adminFetch<PagedProducts>(
          `${API_ROUTES.adminProducts}?${params.toString()}`,
        );
        setItems((prev) => (append ? [...prev, ...res.items] : res.items));
        setNextCursor(res.next_cursor);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load products.");
      } finally {
        setLoading(false);
      }
    },
    [query, statusFilter],
  );

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const params = new URLSearchParams();
        if (query.trim()) params.set("q", query.trim());
        if (statusFilter) params.set("status", statusFilter);
        params.set("limit", "25");
        const res = await adminFetch<PagedProducts>(
          `${API_ROUTES.adminProducts}?${params.toString()}`,
        );
        if (!active) return;
        setItems(res.items);
        setNextCursor(res.next_cursor);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Could not load products.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [query, statusFilter]);

  const toggleSelect = (id: number) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleBulkStatus = async (status: "published" | "draft" | "archived") => {
    if (selected.length === 0) return;
    setBulkBusy(true);
    try {
      await adminFetch(API_ROUTES.adminProductsBulkStatus, {
        method: "POST",
        body: JSON.stringify({ product_ids: selected, status }),
      });
      toast(`Updated ${selected.length} product(s) to ${status}.`);
      setSelected([]);
      await load(null, false);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Bulk update failed.", "error");
    } finally {
      setBulkBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Catalog</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Products</h1>
        </div>
        {writable ? (
          <Link href={ROUTES.adminProductNew} className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
            New product
          </Link>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-[2px] border border-rule bg-white p-4">
        <Input
          aria-label="Search products"
          placeholder="Search name or slug..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="max-w-xs"
        />
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm text-ink"
        >
          <option value="">All statuses</option>
          <option value="published">Live</option>
          <option value="draft">Draft</option>
          <option value="archived">Archived</option>
        </select>

        {writable && selected.length > 0 ? (
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-muted">{selected.length} selected</span>
            <button
              type="button"
              disabled={bulkBusy}
              onClick={() => handleBulkStatus("published")}
              className="min-h-[40px] rounded-[2px] border border-rule bg-ivory px-3 text-xs font-medium text-ink hover:border-ink"
            >
              Set live
            </button>
            <button
              type="button"
              disabled={bulkBusy}
              onClick={() => handleBulkStatus("draft")}
              className="min-h-[40px] rounded-[2px] border border-rule bg-ivory px-3 text-xs font-medium text-ink hover:border-ink"
            >
              Set draft
            </button>
            <button
              type="button"
              disabled={bulkBusy}
              onClick={() => handleBulkStatus("archived")}
              className="min-h-[40px] rounded-[2px] border border-rule bg-ivory px-3 text-xs font-medium text-ink hover:border-ink"
            >
              Archive
            </button>
          </div>
        ) : null}
      </div>

      {error ? (
        <div className="rounded-[2px] border border-error/30 bg-white p-5">
          <p className="text-sm text-error">{error}</p>
          <button
            type="button"
            onClick={() => load(null, false)}
            className="mt-3 min-h-[44px] rounded-[2px] bg-ink px-4 text-sm text-ivory"
          >
            Retry
          </button>
        </div>
      ) : loading ? (
        <AdminTableSkeleton rows={6} />
      ) : items.length === 0 ? (
        <AdminEmptyState
          title="No products found"
          description="Try clearing your filters or add your first backdrop."
        />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[720px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase tracking-wider text-muted">
              <tr>
                {writable ? <th className="w-10 px-4 py-3">Sel</th> : null}
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Occasion</th>
                <th className="px-4 py-3">Price</th>
                <th className="px-4 py-3">Variants</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {items.map((p) => {
                const thumb = p.media[0]?.public_url;
                return (
                  <tr key={p.id} className="hover:bg-ivory/40">
                    {writable ? (
                      <td className="px-4 py-3">
                        <input
                          type="checkbox"
                          aria-label={`Select ${p.name}`}
                          checked={selected.includes(p.id)}
                          onChange={() => toggleSelect(p.id)}
                          className="h-4 w-4"
                        />
                      </td>
                    ) : null}
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        {thumb ? (
                          <MediaImage
                            objectKey={thumb}
                            variant="thumb"
                            alt={p.media[0]?.alt_text || p.name}
                            width={48}
                            height={48}
                            className="h-12 w-12 rounded-[2px] border border-rule object-cover"
                          />
                        ) : (
                          <div className="h-12 w-12 rounded-[2px] border border-rule bg-placeholder" />
                        )}
                        <div>
                          <p className="font-medium text-ink">{p.name}</p>
                          <p className="text-xs text-muted">{p.slug}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-muted">{p.occasion}</td>
                    <td className="px-4 py-3 font-medium text-ink">
                      {rupeesFromPaise(p.starting_price_paise)}
                    </td>
                    <td className="px-4 py-3 text-muted">{p.variants.length}</td>
                    <td className="px-4 py-3">
                      <Badge variant={p.status === "published" ? "ink" : "ivory"}>
                        {p.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={ROUTES.adminProductEdit(p.id)}
                        className="inline-flex min-h-[38px] items-center rounded-[2px] border border-rule px-3 text-xs font-medium text-ink hover:border-ink"
                      >
                        {writable ? "Edit" : "View"}
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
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
    </div>
  );
}
