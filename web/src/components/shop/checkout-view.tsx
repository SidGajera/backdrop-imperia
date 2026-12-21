"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { buttonClasses } from "@/components/ui/button";
import { FormErrorSummary, type FormErrorState } from "@/components/ui/form-feedback";
import { Icon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { MediaImage } from "@/components/ui/media-image";
import { readAttribution, trackMarketingEvent } from "@/lib/analytics";
import {
  ApiError,
  completeRazorpayTestPayment,
  formatInrFromPaise,
  getCart,
  getPublicSiteSettings,
  submitCheckout,
  type CartState,
  type CheckoutApiResponse,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { cleanPublicValue } from "@/lib/site-config";
import {
  checkoutFormSchema,
  extractApiFieldErrors,
  extractZodFieldErrors,
  focusFirstInvalidField,
  type FieldErrorsMap,
} from "@/lib/validation";

export function CheckoutView() {
  const formRef = useRef<HTMLFormElement>(null);
  const router = useRouter();
  const [cart, setCart] = useState<CartState | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<FormErrorState | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorsMap>({});

  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("+91");
  const [customerEmail, setCustomerEmail] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("Surat");
  const [stateName, setStateName] = useState("Gujarat");
  const [pinCode, setPinCode] = useState("395004");
  const [gstin, setGstin] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<"razorpay" | "whatsapp_enquiry">("razorpay");

  const [pendingSimOrder, setPendingSimOrder] = useState<CheckoutApiResponse | null>(null);
  const [codEnabled, setCodEnabled] = useState(false);
  const [codMaxPaise, setCodMaxPaise] = useState(500000);
  const [bulkDiscountEnabled, setBulkDiscountEnabled] = useState(false);
  const [bulkTiers, setBulkTiers] = useState<Array<{ min_qty: number; percent: number }>>([]);
  const [onlineEnabled, setOnlineEnabled] = useState(true);
  const [whatsappEnabled, setWhatsappEnabled] = useState(true);
  const [gatewayLabel, setGatewayLabel] = useState<string | null>("Razorpay");

  function clearField(field: string) {
    if (fieldErrors[field]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[field];
        return next;
      });
    }
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([getCart(), getPublicSiteSettings()])
      .then(([data, settings]) => {
        if (!cancelled) {
          setCart(data);
          const onOn = settings.payment_online_enabled !== "false";
          const waOn = settings.payment_whatsapp_enabled !== "false";
          setOnlineEnabled(onOn);
          setWhatsappEnabled(waOn);
          setGatewayLabel(cleanPublicValue(settings.payment_gateway_label) ?? "Razorpay");
          if (!onOn && waOn) setPaymentMethod("whatsapp_enquiry");
          setCodEnabled(settings.cod_enabled === "true");
          const parsedMax = Number(settings.cod_max_order_paise || "500000");
          if (Number.isFinite(parsedMax) && parsedMax > 0) setCodMaxPaise(parsedMax);
          setBulkDiscountEnabled(settings.bulk_discount_enabled === "true");
          if (settings.bulk_discount_tiers_json) {
            try {
              const parsed = JSON.parse(settings.bulk_discount_tiers_json) as unknown;
              if (Array.isArray(parsed)) {
                setBulkTiers(
                  parsed.filter(
                    (t): t is { min_qty: number; percent: number } =>
                      Boolean(t) &&
                      typeof (t as { min_qty: number }).min_qty === "number" &&
                      typeof (t as { percent: number }).percent === "number",
                  ),
                );
              }
            } catch {
              // Ignore invalid JSON.
            }
          }
          if (data.items.length > 0) {
            void trackMarketingEvent("begin_checkout", {
              currency: "INR",
              value: data.total_paise / 100,
              num_items: data.item_count,
            });
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setFormError({
            summary:
              err instanceof ApiError
                ? err.message
                : "Could not load your bag for checkout. Please try again.",
            requestId: err instanceof ApiError ? err.requestId : null,
            status: err instanceof ApiError ? err.status : undefined,
          });
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const cleanPin = pinCode.replace(/\D/g, "");
    if (cleanPin.length !== 6 && !city.trim()) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      getCart({ city: city.trim(), pinCode: cleanPin })
        .then((updated) => {
          if (!cancelled) setCart(updated);
        })
        .catch(() => undefined);
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [city, pinCode]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setFormError(null);

    const parsed = checkoutFormSchema.safeParse({
      customer_name: customerName,
      customer_phone: customerPhone,
      customer_email: customerEmail,
      address_line1: addressLine1,
      city,
      state: stateName,
      pin_code: pinCode,
      gstin,
    });
    if (!parsed.success) {
      const errs = extractZodFieldErrors(parsed);
      setFieldErrors(errs);
      setFormError({ summary: "Please check the highlighted fields and try again." });
      focusFirstInvalidField(formRef.current, errs);
      return;
    }

    setFieldErrors({});
    setSubmitting(true);
    try {
      const params = new URLSearchParams(window.location.search);
      const storedAttr = readAttribution();
      void trackMarketingEvent("add_payment_info", {
        payment_type: paymentMethod,
        currency: "INR",
        value: (cart?.total_paise ?? 0) / 100,
      });
      const data = await submitCheckout({
        customer_name: parsed.data.customer_name,
        customer_phone: parsed.data.customer_phone,
        customer_email: parsed.data.customer_email || undefined,
        address_line1: parsed.data.address_line1,
        city: parsed.data.city,
        state: parsed.data.state,
        pin_code: parsed.data.pin_code,
        gstin: parsed.data.gstin || undefined,
        payment_method: paymentMethod,
        utm_source: params.get("utm_source") ?? storedAttr.utm_source ?? undefined,
        utm_medium: params.get("utm_medium") ?? storedAttr.utm_medium ?? undefined,
        utm_campaign: params.get("utm_campaign") ?? storedAttr.utm_campaign ?? undefined,
        fbclid: params.get("fbclid") ?? storedAttr.fbclid ?? undefined,
        gclid: params.get("gclid") ?? storedAttr.gclid ?? undefined,
      });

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

      void trackMarketingEvent("purchase", {
        transaction_id: data.order.order_number,
        currency: "INR",
        value: data.order.total_paise / 100,
      });
      router.push(`/confirmed?order=${encodeURIComponent(data.order.order_number)}`);
    } catch (err) {
      if (err instanceof ApiError) {
        const apiFields = extractApiFieldErrors(err);
        if (Object.keys(apiFields).length > 0) {
          setFieldErrors(apiFields);
          focusFirstInvalidField(formRef.current, apiFields);
        }
        setFormError({ summary: err.message, requestId: err.requestId, status: err.status });
      } else {
        setFormError({ summary: "Could not place your order. Please try again." });
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function completeTestPayment() {
    if (!pendingSimOrder || submitting) return;
    setSubmitting(true);
    setFormError(null);
    try {
      await completeRazorpayTestPayment(pendingSimOrder.order.order_number);
      void trackMarketingEvent("purchase", {
        transaction_id: pendingSimOrder.order.order_number,
        currency: "INR",
        value: pendingSimOrder.order.total_paise / 100,
      });
      router.push(
        `/confirmed?order=${encodeURIComponent(pendingSimOrder.order.order_number)}`,
      );
    } catch (err) {
      setFormError({
        summary: err instanceof ApiError ? err.message : "Could not complete test payment.",
        requestId: err instanceof ApiError ? err.requestId : null,
        status: err instanceof ApiError ? err.status : undefined,
      });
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
        {formError ? (
          <div className="mt-4">
            <FormErrorSummary error={formError} />
          </div>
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
    <form
      ref={formRef}
      noValidate
      onSubmit={handleSubmit}
      className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-12"
    >
      <div className="space-y-10 lg:col-span-8">
        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Contact
          </h2>
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              name="customer_name"
              label="Full name"
              required
              autoComplete="name"
              placeholder="Your name"
              value={customerName}
              error={fieldErrors.customer_name}
              onChange={(event) => {
                setCustomerName(event.target.value);
                clearField("customer_name");
              }}
            />
            <Input
              name="customer_phone"
              label="WhatsApp number"
              required
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder="+91 98765 43210"
              value={customerPhone}
              error={fieldErrors.customer_phone}
              onChange={(event) => {
                setCustomerPhone(event.target.value);
                clearField("customer_phone");
              }}
            />
            <Input
              name="customer_email"
              label="Email for invoice (optional)"
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={customerEmail}
              error={fieldErrors.customer_email}
              containerClassName="sm:col-span-2"
              onChange={(event) => {
                setCustomerEmail(event.target.value);
                clearField("customer_email");
              }}
            />
          </div>
        </section>

        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Delivery address
          </h2>
          <div className="mt-5 space-y-4">
            <Input
              name="address_line1"
              label="Address"
              required
              autoComplete="street-address"
              placeholder="House, street, area"
              value={addressLine1}
              error={fieldErrors.address_line1}
              onChange={(event) => {
                setAddressLine1(event.target.value);
                clearField("address_line1");
              }}
            />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <Input
                name="city"
                label="City"
                required
                autoComplete="address-level2"
                value={city}
                error={fieldErrors.city}
                onChange={(event) => {
                  setCity(event.target.value);
                  clearField("city");
                }}
              />
              <Input
                name="state"
                label="State"
                required
                autoComplete="address-level1"
                value={stateName}
                error={fieldErrors.state}
                onChange={(event) => {
                  setStateName(event.target.value);
                  clearField("state");
                }}
              />
              <Input
                name="pin_code"
                label="PIN code"
                required
                inputMode="numeric"
                autoComplete="postal-code"
                value={pinCode}
                error={fieldErrors.pin_code}
                onChange={(event) => {
                  setPinCode(event.target.value);
                  clearField("pin_code");
                }}
              />
            </div>
            <Input
              name="gstin"
              label="GSTIN (optional)"
              placeholder="For studio tax invoice"
              value={gstin}
              error={fieldErrors.gstin}
              onChange={(event) => {
                setGstin(event.target.value);
                clearField("gstin");
              }}
            />
          </div>
        </section>

        <section className="border-t border-rule pt-6">
          <h2 className="font-display text-[30px] font-medium leading-none text-ink">
            Payment
          </h2>
          <div className="mt-5 space-y-3">
            {onlineEnabled ? (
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
                <span>
                  UPI or card{gatewayLabel ? ` (${gatewayLabel})` : ""}
                </span>
              </label>
            ) : null}

            {whatsappEnabled ? (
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
            ) : null}

            {!onlineEnabled && !whatsappEnabled ? (
              <p className="font-body text-[14px] text-muted">
                No payment method is currently enabled. Please contact us on WhatsApp.
              </p>
            ) : null}

            {codEnabled && cart.total_paise <= codMaxPaise ? (
              <div className="rounded-[2px] border border-rule bg-linen/70 px-4 py-3 font-body text-[13.5px] text-ink">
                Cash on Delivery is enabled for orders up to {formatInrFromPaise(codMaxPaise)}. Confirm your COD request via WhatsApp above.
              </div>
            ) : null}
            {bulkDiscountEnabled && bulkTiers.length > 0 ? (
              <div className="rounded-[2px] border border-rule bg-linen/70 px-4 py-3 font-body text-[13.5px] text-ink">
                <p className="font-semibold">Studio bulk discount tiers</p>
                <p className="mt-1 text-muted">
                  {bulkTiers.map((t) => `${t.min_qty}+ backdrops: ${t.percent}% off`).join(" · ")}
                </p>
              </div>
            ) : null}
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
              <dd className="font-medium text-ink">
                {cart.shipping_status === "pending_pin"
                  ? "Calculated at checkout"
                  : cart.shipping_paise > 0
                    ? formatInrFromPaise(cart.shipping_paise)
                    : "Free"}
              </dd>
            </div>
            {(cart.amount_to_free_shipping_paise ?? 0) > 0 ? (
              <p className="font-body text-[12px] text-muted">
                Add {formatInrFromPaise(cart.amount_to_free_shipping_paise ?? 0)} more for free delivery.
              </p>
            ) : null}
            <div className="flex items-center justify-between pt-2 text-[17px]">
              <dt className="font-semibold text-ink">Total</dt>
              <dd className="font-semibold text-ink">
                {formatInrFromPaise(cart.total_paise)}
              </dd>
            </div>
          </dl>

          {formError ? (
            <div className="mt-4">
              <FormErrorSummary error={formError} />
            </div>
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
