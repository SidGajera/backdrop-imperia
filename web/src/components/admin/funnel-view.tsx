"use client";

import { useCallback, useEffect, useState } from "react";
import { AdminTableSkeleton, useAdmin } from "@/components/admin/admin-shell";
import { Eyebrow } from "@/components/ui/eyebrow";
import { adminFetch } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";

type FunnelStep = {
  step: string;
  count: number;
  step_conversion_pct: number;
  drop_off_pct: number;
};

type BreakdownRow = {
  key: string;
  views: number;
  purchases: number;
  conversion_pct: number;
};

type SearchRow = { query: string; count: number };

type FunnelData = {
  days: number;
  total_events: number;
  whatsapp_clicks: number;
  steps: FunnelStep[];
  by_source: BreakdownRow[];
  by_device: BreakdownRow[];
  top_searches: SearchRow[];
  zero_result_searches: SearchRow[];
};

const STEP_LABELS: Record<string, string> = {
  view_item: "1. View product",
  add_to_cart: "2. Add to bag",
  begin_checkout: "3. Begin checkout",
  add_payment_info: "4. Add payment",
  purchase: "5. Purchase",
};

export function FunnelView() {
  const { toast } = useAdmin();
  const [days, setDays] = useState(30);
  const [data, setData] = useState<FunnelData | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await adminFetch<FunnelData>(`${API_ROUTES.adminFunnel}?days=${days}`);
      setData(res);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not load funnel data.", "error");
    } finally {
      setLoading(false);
    }
  }, [days, toast]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  if (loading || !data) return <AdminTableSkeleton rows={6} />;

  const maxCount = Math.max(1, ...data.steps.map((s) => s.count));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Consent-aware analytics</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Conversion funnel</h1>
        </div>
        <select
          aria-label="Date range"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm"
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <p className="text-xs uppercase tracking-wider text-muted">Consented events</p>
          <p className="mt-2 font-display text-4xl text-ink">{data.total_events}</p>
        </div>
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <p className="text-xs uppercase tracking-wider text-muted">WhatsApp clicks</p>
          <p className="mt-2 font-display text-4xl text-ink">{data.whatsapp_clicks}</p>
        </div>
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <p className="text-xs uppercase tracking-wider text-muted">Zero-result searches</p>
          <p className="mt-2 font-display text-4xl text-ink">
            {data.zero_result_searches.reduce((sum, r) => sum + r.count, 0)}
          </p>
        </div>
      </div>

      <section className="rounded-[2px] border border-rule bg-white p-6">
        <h2 className="font-display text-2xl text-ink">Step drop-off</h2>
        <div className="mt-4 space-y-4">
          {data.steps.map((s) => (
            <div key={s.step} className="space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="font-medium text-ink">{STEP_LABELS[s.step] ?? s.step}</span>
                <span className="text-muted">
                  {s.count} ({s.step_conversion_pct}% step conv, {s.drop_off_pct}% drop-off)
                </span>
              </div>
              <div className="h-3 overflow-hidden rounded-[2px] bg-linen">
                <div
                  className="h-full bg-ink transition-all"
                  style={{ width: `${Math.max(s.count > 0 ? 2 : 0, (s.count / maxCount) * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Conversion by source</h2>
          {data.by_source.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No consented source data yet.</p>
          ) : (
            <table className="mt-3 w-full text-left text-sm">
              <thead className="border-b border-rule text-xs uppercase text-muted">
                <tr>
                  <th className="py-2">Source</th>
                  <th className="py-2">Views</th>
                  <th className="py-2">Orders</th>
                  <th className="py-2">Conv %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-rule">
                {data.by_source.map((r) => (
                  <tr key={r.key}>
                    <td className="py-2 font-medium text-ink">{r.key}</td>
                    <td className="py-2">{r.views}</td>
                    <td className="py-2">{r.purchases}</td>
                    <td className="py-2">{r.conversion_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Conversion by device</h2>
          {data.by_device.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No consented device data yet.</p>
          ) : (
            <table className="mt-3 w-full text-left text-sm">
              <thead className="border-b border-rule text-xs uppercase text-muted">
                <tr>
                  <th className="py-2">Device</th>
                  <th className="py-2">Views</th>
                  <th className="py-2">Orders</th>
                  <th className="py-2">Conv %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-rule">
                {data.by_device.map((r) => (
                  <tr key={r.key}>
                    <td className="py-2 font-medium text-ink">{r.key}</td>
                    <td className="py-2">{r.views}</td>
                    <td className="py-2">{r.purchases}</td>
                    <td className="py-2">{r.conversion_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Top searches</h2>
          {data.top_searches.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No searches recorded yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-rule text-sm">
              {data.top_searches.map((r) => (
                <li key={r.query} className="flex justify-between py-2">
                  <span className="text-ink">{r.query}</span>
                  <span className="font-medium text-muted">{r.count}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Zero-result searches</h2>
          {data.zero_result_searches.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No zero-result searches recorded.</p>
          ) : (
            <ul className="mt-3 divide-y divide-rule text-sm">
              {data.zero_result_searches.map((r) => (
                <li key={r.query} className="flex justify-between py-2">
                  <span className="text-ink">{r.query}</span>
                  <span className="font-medium text-error">{r.count}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
