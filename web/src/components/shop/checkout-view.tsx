"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import { readAttribution, trackMarketingEvent } from "@/lib/analytics";
import { formatInrFromPaise, getApiBaseUrl } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { siteConfig } from "@/lib/site-config";

type CartItem = {
  id: number;
  product_id: number;
  product_slug: string;
  product_name: string;
  variant_id: number;
  sku: string;
  size_label: string;
  quantity: number;
  unit_price_paise: number;
  line_total_paise: number;
  media_key: string | null;
  media_alt: string | null;
};

type CartState = {
  items: CartItem[];
  item_count: number;
  subtotal_paise: number;
  shipping_paise: number;
  total_paise: number;
};

type CheckoutApiResponse = {
  order: {
    order_number: string;
    status: string;
    payment_method: string;
    total_paise: number;
  };
  razorpay_order_id: string | null;
  razorpay_key_id: string | null;
  razorpay_amount_paise: number | null;
  razorpay_mode: string | null;
};

export function CheckoutView() {
  const router = useRouter();
  const [cart, setCart] = useState<CartState | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("+91");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("Surat");
  const [stateName, setStateName] = useState("Gujarat");
  const [pinCode, setPinCode] = useState("395004");
  const [gstin, setGstin] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<"razorpay" | "whatsapp_enquiry">("razorpay");

  const [pendingSimOrder, setPendingSimOrder] = useState<CheckoutApiResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`${getApiBaseUrl()}/api/v1/cart`, {
      credentials: "include",
      cache: "no-store",
    })
      .then(async (res) => {
        if (!res.ok) throw new Error("Failed");
        return (await res.json()) as CartState;
      })
      .then((data) => {
        if (!cancelled) {
          setCart(data);
          if (data.items.length > 0) {
            void trackMarketingEvent("begin_checkout", {
              currency: "INR",
              value: data.total_paise / 100,
              num_items: data.item_count,
            });
          }
        }
      })
      .catch(() => {
        if (!cancelled) setError("Could not load your bag for checkout.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      const params = new URLSearchParams(window.location.search);
      const storedAttr = readAttribution();
      void trackMarketingEvent("add_payment_info", {
        payment_type: paymentMethod,
        currency: "INR",
        value: (cart?.total_paise ?? 0) / 100,
      });
      const res = await fetch(`${getApiBaseUrl()}/api/v1/checkout`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_name: customerName,
          customer_phone: customerPhone,
          address_line1: addressLine1,
          city,
          state: stateName,
          pin_code: pinCode,
          gstin: gstin.trim() || undefined,
          payment_method: paymentMethod,
          utm_source: params.get("utm_source") ?? storedAttr.utm_source ?? undefined,
          utm_medium: params.get("utm_medium") ?? storedAttr.utm_medium ?? undefined,
          utm_campaign: params.get("utm_campaign") ?? storedAttr.utm_campaign ?? undefined,
          fbclid: params.get("fbclid") ?? storedAttr.fbclid ?? undefined,
          gclid: params.get("gclid") ?? storedAttr.gclid ?? undefined,
        }),
      });

      if (!res.ok) {
        const msg = await res.text().catch(() => "Checkout failed.");
        setError(msg || "Could not place your order. Please check the fields and try again.");
        return;
      }

      const data = (await res.json()) as CheckoutApiResponse;
      window.dispatchEvent(new CustomEvent("bi-cart-updated", { detail: { count: 0 } }));

      if (paymentMethod === "whatsapp_enquiry") {
        void trackMarketingEvent("generate_lead", {
          lead_type: "whatsapp_checkout_enquiry",
          order_number: data.order.order_number,
          currency: "INR",
          value: data.order.total_paise / 100,
        });
        router.push(
          `/confirmed?order=${encodeURIComponent(data.order.order_number)}&via=whatsapp`,
        );
        return;
      }

      if (data.razorpay_mode === "test_simulator") {
        setPendingSimOrder(data);
        return;
      }

      // Live/test Razorpay Checkout script flow can be invoked here when real keys are configured.
      void trackMarketingEvent("purchase", {
        transaction_id: data.order.order_number,
        currency: "INR",
        value: data.order.total_paise / 100,
      });
      router.push(`/confirmed?order=${encodeURIComponent(data.order.order_number)}`);
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function completeTestPayment() {
    if (!pendingSimOrder) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch(
        `${getApiBaseUrl()}/api/v1/payments/razorpay/test-complete/${encodeURIComponent(
          pendingSimOrder.order.order_number,
        )}`,
        { method: "POST" },
      );
      if (!res.ok) {
        setError("Test payment verification failed.");
        return;
      }
      void trackMarketingEvent("purchase", {
        transaction_id: pendingSimOrder.order.order_number,
        currency: "INR",
        value: pendingSimOrder.order.total_paise / 100,
      });
      router.push(
        `/confirmed?order=${encodeURIComponent(pendingSimOrder.order.order_number)}`,
      );
    } catch {
      setError("Could not complete test payment.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[320px] items-center justify-center rounded-[2px] border border-rule bg-linen px-6 py-14 text-center font-body text-[15px] text-muted">
        Loading checkout...
      </div>
    );
  }

  if (pendingSimOrder) {
    return (
      <div className="max-w-[560px] rounded-[2px] border border-rule bg-linen p-8">
        <p className="font-body text-[12px] font-semibold uppercase tracking-[1.5px] text-gold-text">
          Razorpay test mode simulator
        </p>
        <h2 className="mt-3 font-display text-[38px] font-medium leading-[1.06] text-ink">
          Complete test payment for {pendingSimOrder.order.order_number}
        </h2>
        <p className="mt-3 font-body text-[15px] text-muted">
          Amount: {formatInrFromPaise(pendingSimOrder.order.total_paise)}. Clicking
          below verifies an HMAC-SHA256 payment signature on the backend and marks
          the order paid.
        </p>
        {error ? (
          <p role="alert" className="mt-4 font-body text-[14px] text-error">
            {error}
          </p>
        ) : null}
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={submitting}
            onClick={completeTestPayment}
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            {submitting ? "Verifying..." : "Simulate successful payment"}
          </button>
          <Link
            href={`/confirmed?order=${encodeURIComponent(pendingSimOrder.order.order_number)}`}
            className={buttonClasses({ variant: "outline", size: "md" })}
          >
            Leave pending
          </Link>
        </div>
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="flex min-h-[320px] flex-col items-center justify-center rounded-[2px] border border-rule bg-linen px-6 py-14 text-center">
        <Icon name="empty-bag" size={56} className="mb-4 text-ink" />
        <h2 className="font-display text-[36px] font-medium text-ink">Your bag is empty.</h2>
        <p className="mx-auto mt-3 max-w-[420px] font-body text-[15px] text-muted">
          Add a backdrop to your bag before checking out.
        </p>
        <div className="mt-7">
          <Link href="/shop" className={buttonClasses({ variant: "primary", size: "md" })}>
            Shop backdrops
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="space-y-10 lg:col-span-8">
        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Contact
          </h2>
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Full name"
              required
              placeholder="Your name"
              value={customerName}
              onChange={(event) => setCustomerName(event.target.value)}
            />
            <Input
              label="WhatsApp number"
              required
              type="tel"
              placeholder="+91"
              value={customerPhone}
              onChange={(event) => setCustomerPhone(event.target.value)}
            />
          </div>
        </section>

        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Delivery address
          </h2>
          <div className="mt-5 space-y-4">
            <Input
              label="Address"
              required
              placeholder="House, street, area"
              value={addressLine1}
              onChange={(event) => setAddressLine1(event.target.value)}
            />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <Input
                label="City"
                required
                value={city}
                onChange={(event) => setCity(event.target.value)}
              />
              <Input
                label="State"
                required
                value={stateName}
                onChange={(event) => setStateName(event.target.value)}
              />
              <Input
                label="PIN code"
                required
                inputMode="numeric"
                value={pinCode}
                onChange={(event) => setPinCode(event.target.value)}
              />
            </div>
            <Input
              label="GSTIN (optional)"
              placeholder="For studio tax invoice"
              value={gstin}
              onChange={(event) => setGstin(event.target.value)}
            />
          </div>
        </section>

        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Payment
          </h2>
          <div className="mt-5 space-y-3">
            <label
              className={cn(
                "flex min-h-[58px] cursor-pointer items-center gap-3 rounded-[2px] border px-4 py-3 font-body text-[15px] text-ink transition-colors",
                paymentMethod === "razorpay"
                  ? "border-ink bg-ivory"
                  : "border-rule bg-ivory hover:border-ink/60",
              )}
            >
              <input
                type="radio"
                name="payment_method"
                checked={paymentMethod === "razorpay"}
                onChange={() => setPaymentMethod("razorpay")}
                className="h-4 w-4 accent-ink"
              />
              <span>UPI or card ({siteConfig.business.paymentGateway})</span>
            </label>

            <label
              className={cn(
                "flex min-h-[58px] cursor-pointer items-center gap-3 rounded-[2px] border px-4 py-3 font-body text-[15px] text-ink transition-colors",
                paymentMethod === "whatsapp_enquiry"
                  ? "border-ink bg-ivory"
                  : "border-rule bg-ivory hover:border-ink/60",
              )}
            >
              <input
                type="radio"
                name="payment_method"
                checked={paymentMethod === "whatsapp_enquiry"}
                onChange={() => setPaymentMethod("whatsapp_enquiry")}
                className="h-4 w-4 accent-ink"
              />
              <span>
                Pay after we confirm on WhatsApp{" "}
                <span className="text-[13px] text-muted">(enquiry, not a payment)</span>
              </span>
            </label>
          </div>
        </section>
      </div>

      <aside className="lg:col-span-4">
        <div className="rounded-[2px] bg-linen p-7">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Your order
          </h2>

          <ul className="mt-5 divide-y divide-rule">
            {cart.items.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 py-4">
                <div className="flex items-center gap-3">
                  <div className="relative h-14 w-14 shrink-0 overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                    {item.media_key ? (
                      <MediaImage
                        objectKey={item.media_key}
                        variant="thumb"
                        alt={item.media_alt ?? item.product_name}
                        fill
                        className="object-cover"
                      />
                    ) : null}
                  </div>
                  <div>
                    <p className="font-display text-[20px] font-medium leading-tight text-ink">
                      {item.product_name}
                    </p>
                    <p className="font-body text-[12.5px] text-muted">
                      {item.size_label} &middot; Qty {item.quantity}
                    </p>
                  </div>
                </div>
                <p className="shrink-0 font-body text-[14.5px] font-medium text-ink">
                  {formatInrFromPaise(item.line_total_paise)}
                </p>
              </li>
            ))}
          </ul>

          <dl className="mt-3 space-y-2 border-t border-rule pt-4 font-body text-[14px]">
            <div className="flex items-center justify-between">
              <dt className="text-muted">Delivery</dt>
              <dd className="text-muted">
                {cart.shipping_paise > 0
                  ? formatInrFromPaise(cart.shipping_paise)
                  : siteConfig.business.deliveryChargeLabel}
              </dd>
            </div>
            <div className="flex items-center justify-between pt-2 text-[17px]">
              <dt className="font-semibold text-ink">Total</dt>
              <dd className="font-semibold text-ink">
                {formatInrFromPaise(cart.total_paise)}
              </dd>
            </div>
          </dl>

          {error ? (
            <p role="alert" className="mt-4 font-body text-[13.5px] text-error">
              {error}
            </p>
          ) : null}

          <button
            type="submit"
            disabled={submitting}
            className={buttonClasses({
              variant: "primary",
              size: "md",
              fullWidth: true,
              className: "mt-6",
            })}
          >
            {submitting
              ? "Submitting..."
              : paymentMethod === "whatsapp_enquiry"
                ? "Send WhatsApp enquiry"
                : "Place order"}
          </button>

          <p className="mt-4 font-body text-[12.5px] leading-[1.55] text-muted">
            We confirm size, print and delivery date on WhatsApp before
            production starts.
          </p>
        </div>
      </aside>
    </form>
  );
}
