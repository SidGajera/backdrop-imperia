"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AdminTableSkeleton, useAdmin } from "@/components/admin/admin-shell";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { adminFetch, can, rupeesFromPaise } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { ROUTES } from "@/lib/routes";
import { apiUrl } from "@/lib/urls";

type OrderDetail = {
  id: number;
  order_number: string;
  customer_name: string;
  customer_phone: string;
  customer_email: string | null;
  shipping_address: Record<string, string>;
  status: string;
  allowed_transitions: string[];
  payment_method: string;
  total_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  igst_paise: number;
  invoice_number: string | null;
  items: Array<{
    id: number;
    title: string;
    size_label: string;
    sku: string;
    quantity: number;
    line_total_paise: number;
  }>;
  notes: Array<{ id: number; note: string; created_at: string | null }>;
  refunds: Array<{ id: number; amount_paise: number; reason: string; reference: string | null }>;
};

export function OrderDetailView({ orderId }: { orderId: number }) {
  const { user, toast } = useAdmin();
  const writable = can(user, "orders:write");
  const canRefund = can(user, "orders:refund");

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [noteText, setNoteText] = useState("");
  const [refundRupees, setRefundRupees] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const [refundRef, setRefundRef] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await adminFetch<OrderDetail>(API_ROUTES.adminOrder(orderId));
      setOrder(res);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not load order.", "error");
    } finally {
      setLoading(false);
    }
  }, [orderId, toast]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(id);
  }, [load]);

  const changeStatus = async (nextStatus: string) => {
    setBusy(true);
    try {
      await adminFetch(API_ROUTES.adminOrderStatus(orderId), {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      toast(`Order moved to ${nextStatus}.`);
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Status change failed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const addNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    setBusy(true);
    try {
      await adminFetch(API_ROUTES.adminOrderNotes(orderId), {
        method: "POST",
        body: JSON.stringify({ note: noteText.trim() }),
      });
      setNoteText("");
      toast("Note added.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not add note.", "error");
    } finally {
      setBusy(false);
    }
  };

  const recordRefund = async (e: FormEvent) => {
    e.preventDefault();
    const paise = Math.round(Number(refundRupees) * 100);
    if (paise <= 0 || !refundReason.trim()) return;
    setBusy(true);
    try {
      await adminFetch(API_ROUTES.adminOrderRefunds(orderId), {
        method: "POST",
        body: JSON.stringify({
          amount_paise: paise,
          reason: refundReason.trim(),
          reference: refundRef.trim() || null,
        }),
      });
      setRefundRupees("");
      setRefundReason("");
      setRefundRef("");
      toast("Manual refund recorded.");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Refund record failed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const resendInvoice = async () => {
    try {
      await adminFetch(API_ROUTES.adminOrderResendInvoice(orderId), { method: "POST" });
      toast("Invoice resend queued.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to queue invoice.", "error");
    }
  };

  if (loading || !order) return <AdminTableSkeleton rows={6} />;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Order detail</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">{order.order_number}</h1>
          <div className="mt-2 flex items-center gap-2">
            <Badge variant="ink">{order.status}</Badge>
            <span className="text-sm text-muted">{rupeesFromPaise(order.total_paise)}</span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={apiUrl(API_ROUTES.orderInvoice(order.order_number))}
            target="_blank"
            rel="noreferrer"
            className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}
          >
            Invoice PDF
          </a>
          <a
            href={apiUrl(API_ROUTES.adminOrderPackingSlip(order.id))}
            target="_blank"
            rel="noreferrer"
            className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px]" })}
          >
            Packing slip
          </a>
          {writable ? (
            <button
              type="button"
              onClick={resendInvoice}
              className={buttonClasses({ variant: "ghost", size: "compact", className: "min-h-[44px]" })}
            >
              Resend invoice
            </button>
          ) : null}
          <Link href={ROUTES.adminOrders} className={buttonClasses({ variant: "ghost", size: "compact", className: "min-h-[44px]" })}>
            Back
          </Link>
        </div>
      </div>

      {writable && order.allowed_transitions.length > 0 ? (
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-muted">
            Allowed next status
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {order.allowed_transitions.map((t) => (
              <button
                key={t}
                type="button"
                disabled={busy}
                onClick={() => changeStatus(t)}
                className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}
              >
                Mark {t}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Customer</h2>
          <p className="mt-2 text-sm font-medium text-ink">{order.customer_name}</p>
          <p className="text-sm text-muted">{order.customer_phone}</p>
          {order.customer_email ? <p className="text-sm text-muted">{order.customer_email}</p> : null}
          <p className="mt-3 text-sm text-muted">
            {order.shipping_address.line1}, {order.shipping_address.city},{" "}
            {order.shipping_address.state} {order.shipping_address.pin_code}
          </p>
        </div>
        <div className="rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Tax & total</h2>
          <dl className="mt-2 space-y-1 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted">CGST</dt>
              <dd>{rupeesFromPaise(order.cgst_paise)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">SGST</dt>
              <dd>{rupeesFromPaise(order.sgst_paise)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">IGST</dt>
              <dd>{rupeesFromPaise(order.igst_paise)}</dd>
            </div>
            <div className="flex justify-between border-t border-rule pt-2 font-semibold">
              <dt>Total</dt>
              <dd>{rupeesFromPaise(order.total_paise)}</dd>
            </div>
          </dl>
        </div>
      </div>

      <div className="rounded-[2px] border border-rule bg-white p-5">
        <h2 className="font-display text-2xl text-ink">Items</h2>
        <div className="mt-3 divide-y divide-rule text-sm">
          {order.items.map((it) => (
            <div key={it.id} className="flex items-center justify-between py-2.5">
              <div>
                <p className="font-medium text-ink">{it.title}</p>
                <p className="text-xs text-muted">
                  {it.sku} | {it.size_label} | Qty {it.quantity}
                </p>
              </div>
              <p className="font-medium text-ink">{rupeesFromPaise(it.line_total_paise)}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <section className="space-y-3 rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Internal notes</h2>
          {writable ? (
            <form onSubmit={addNote} className="flex gap-2">
              <Input
                placeholder="Add internal note..."
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
              />
              <button
                type="submit"
                disabled={busy}
                className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px] shrink-0" })}
              >
                Add
              </button>
            </form>
          ) : null}
          <ul className="space-y-2 text-sm">
            {order.notes.map((n) => (
              <li key={n.id} className="rounded-[2px] border border-rule bg-ivory/60 p-3">
                <p className="text-ink">{n.note}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="space-y-3 rounded-[2px] border border-rule bg-white p-5">
          <h2 className="font-display text-2xl text-ink">Manual refunds (log only)</h2>
          {canRefund ? (
            <form onSubmit={recordRefund} className="space-y-2">
              <Input
                type="number"
                placeholder="Amount ₹"
                value={refundRupees}
                onChange={(e) => setRefundRupees(e.target.value)}
              />
              <Input
                placeholder="Reason"
                value={refundReason}
                onChange={(e) => setRefundReason(e.target.value)}
              />
              <Input
                placeholder="Reference ID (optional)"
                value={refundRef}
                onChange={(e) => setRefundRef(e.target.value)}
              />
              <button
                type="submit"
                disabled={busy}
                className={buttonClasses({ variant: "outline", size: "compact", className: "min-h-[44px] w-full" })}
              >
                Record refund
              </button>
            </form>
          ) : null}
          <ul className="space-y-2 text-sm">
            {order.refunds.map((r) => (
              <li key={r.id} className="rounded-[2px] border border-rule bg-ivory/60 p-3">
                <p className="font-medium text-ink">
                  {rupeesFromPaise(r.amount_paise)} {r.reference ? `(${r.reference})` : ""}
                </p>
                <p className="text-xs text-muted">{r.reason}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
