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
import { adminFetch, can, rupeesFromPaise } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";
import { apiUrl } from "@/lib/urls";

type OrderRow = {
  id: number;
  order_number: string;
  customer_name: string;
  customer_phone: string;
  status: string;
  payment_method: string;
  total_paise: number;
  created_at: string | null;
};

type PagedOrders = { items: OrderRow[]; next_cursor: number | null; has_more: boolean };

export function OrdersView() {
  const { user, toast } = useAdmin();
  const canExport = can(user, "orders:export");
  const [items, setItems] = useState<OrderRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [paymentFilter, setPaymentFilter] = useState("");
  const [nextCursor, setNextCursor] = useState<number | null>(null);

  const load = useCallback(
    async (cursor?: number | null, append = false) => {
      if (!append) setLoading(true);
      try {
        const qs = new URLSearchParams({ limit: "30" });
        if (statusFilter) qs.set("status", statusFilter);
        if (paymentFilter) qs.set("payment_method", paymentFilter);
        if (cursor) qs.set("before_id", String(cursor));
        const res = await adminFetch<PagedOrders>(`${API_ROUTES.adminOrders}?${qs.toString()}`);
        setItems((prev) => (append ? [...prev, ...res.items] : res.items));
        setNextCursor(res.next_cursor);
      } catch (err) {
        toast(err instanceof Error ? err.message : "Could not load orders.", "error");
      } finally {
        setLoading(false);
      }
    },
    [statusFilter, paymentFilter, toast],
  );

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load(null, false);
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const exportUrl = statusFilter
    ? apiUrl(`${API_ROUTES.adminOrdersCsv}?status=${encodeURIComponent(statusFilter)}`)
    : apiUrl(API_ROUTES.adminOrdersCsv);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Fulfillment</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Orders</h1>
        </div>
        {canExport ? (
          <a href={exportUrl} className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}>
            Export CSV
          </a>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-3 rounded-[2px] border border-rule bg-white p-4">
        <select
          aria-label="Filter order status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm"
        >
          <option value="">All statuses</option>
          <option value="pending_payment">Pending payment</option>
          <option value="whatsapp_enquiry">WhatsApp enquiry</option>
          <option value="paid">Paid</option>
          <option value="printing">Printing</option>
          <option value="shipped">Shipped</option>
          <option value="delivered">Delivered</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <select
          aria-label="Filter payment method"
          value={paymentFilter}
          onChange={(e) => setPaymentFilter(e.target.value)}
          className="min-h-[44px] rounded-[2px] border border-rule bg-white px-3 text-sm"
        >
          <option value="">All payment methods</option>
          <option value="razorpay">Razorpay</option>
          <option value="whatsapp">WhatsApp</option>
        </select>
      </div>

      {loading ? (
        <AdminTableSkeleton rows={6} />
      ) : items.length === 0 ? (
        <AdminEmptyState
          icon="empty-orders"
          title="No orders yet"
          description="Orders placed from the storefront will appear here."
        />
      ) : (
        <div className="overflow-x-auto rounded-[2px] border border-rule bg-white">
          <table className="w-full min-w-[680px] border-collapse text-left text-sm">
            <thead className="border-b border-rule bg-linen/50 text-xs uppercase tracking-wider text-muted">
              <tr>
                <th className="px-4 py-3">Order</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Payment</th>
                <th className="px-4 py-3">Total</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {items.map((o) => (
                <tr key={o.id} className="hover:bg-ivory/40">
                  <td className="px-4 py-3 font-medium text-ink">{o.order_number}</td>
                  <td className="px-4 py-3 text-muted">
                    {o.customer_name} ({o.customer_phone})
                  </td>
                  <td className="px-4 py-3 text-muted">{o.payment_method}</td>
                  <td className="px-4 py-3 font-medium text-ink">
                    {rupeesFromPaise(o.total_paise)}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={o.status === "delivered" ? "ink" : "ivory"}>{o.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      href={ROUTES.adminOrderDetail(o.id)}
                      className="inline-flex min-h-[38px] items-center rounded-[2px] border border-rule px-3 text-xs font-medium text-ink hover:border-ink"
                    >
                      Open
                    </Link>
                  </td>
                </tr>
              ))}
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
