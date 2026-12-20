"use client";

import { AlertTriangle } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AdminTableSkeleton } from "@/components/admin/admin-shell";
import { Eyebrow } from "@/components/ui/eyebrow";
import { adminFetch, rupeesFromPaise } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";

type DashboardData = {
  today_orders: number;
  today_revenue_paise: number;
  week_orders: number;
  week_revenue_paise: number;
  pending_orders: number;
  new_enquiries: number;
  total_products: number;
  warnings: {
    products_missing_photos: number;
    media_missing_alt_text: number;
    products_missing_seo: number;
  };
};

export function DashboardView() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await adminFetch<DashboardData>(API_ROUTES.adminDashboard);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load dashboard.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const res = await adminFetch<DashboardData>(API_ROUTES.adminDashboard);
        if (active) setData(res);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Could not load dashboard.");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <div className="rounded-[2px] border border-error/30 bg-white p-6">
        <p className="text-sm text-error">{error}</p>
        <button
          type="button"
          onClick={load}
          className="mt-4 min-h-[44px] rounded-[2px] bg-ink px-4 text-sm font-medium text-ivory"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) return <AdminTableSkeleton rows={5} />;

  const stats = [
    { label: "Today orders", value: String(data.today_orders), href: ROUTES.adminOrders },
    { label: "Today revenue", value: rupeesFromPaise(data.today_revenue_paise), href: ROUTES.adminOrders },
    { label: "7-day orders", value: String(data.week_orders), href: ROUTES.adminOrders },
    { label: "7-day revenue", value: rupeesFromPaise(data.week_revenue_paise), href: ROUTES.adminOrders },
    { label: "Pending orders", value: String(data.pending_orders), href: ROUTES.adminOrders },
    { label: "New enquiries", value: String(data.new_enquiries), href: ROUTES.adminEnquiries },
    { label: "Total products", value: String(data.total_products), href: ROUTES.adminProducts },
  ];

  const warnings = [
    {
      label: "Live products missing photos",
      count: data.warnings.products_missing_photos,
      href: ROUTES.adminProducts,
    },
    {
      label: "Media items missing alt text",
      count: data.warnings.media_missing_alt_text,
      href: ROUTES.adminMedia,
    },
    {
      label: "Live products missing SEO title or description",
      count: data.warnings.products_missing_seo,
      href: ROUTES.adminProducts,
    },
  ];

  return (
    <div className="space-y-8">
      <div>
        <Eyebrow>Overview</Eyebrow>
        <h1 className="mt-1 font-display text-4xl text-ink">Dashboard</h1>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((s) => (
          <Link
            key={s.label}
            href={s.href}
            className="rounded-[2px] border border-rule bg-white p-5 transition-colors hover:border-ink"
          >
            <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted">
              {s.label}
            </p>
            <p className="mt-2 font-display text-4xl text-ink">{s.value}</p>
          </Link>
        ))}
      </div>

      <section aria-labelledby="warnings-heading" className="rounded-[2px] border border-rule bg-white p-6">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 text-gold-text" />
          <h2 id="warnings-heading" className="font-display text-2xl text-ink">
            Catalog health checks
          </h2>
        </div>
        <div className="mt-4 divide-y divide-rule">
          {warnings.map((w) => (
            <div key={w.label} className="flex items-center justify-between gap-4 py-3">
              <p className="text-sm text-ink">{w.label}</p>
              <Link
                href={w.href}
                className="min-h-[36px] rounded-[2px] border border-rule bg-ivory px-3 py-1.5 text-sm font-semibold text-ink hover:border-ink"
              >
                {w.count}
              </Link>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
