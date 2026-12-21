import type { Metadata } from "next";
import Link from "next/link";
import { Download } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { MediaImage } from "@/components/ui/media-image";
import {
  formatInrFromPaise,
  getOrderByNumber,
  listProducts,
  type OrderData,
} from "@/lib/api-client";
import { getBrowserApiBaseUrl } from "@/lib/env";
import { cleanPublicValue, siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Order confirmed",
  robots: { index: false, follow: false },
};

async function fetchOrder(orderNumber: string): Promise<OrderData | null> {
  if (!orderNumber) return null;
  try {
    return await getOrderByNumber(orderNumber);
  } catch {
    return null;
  }
}

export default async function OrderConfirmedPage({
  searchParams,
}: {
  searchParams: Promise<{ order?: string; via?: string }>;
}) {
  const { order: orderNumber = "", via } = await searchParams;
  const order = await fetchOrder(orderNumber);
  const publicApiBase = getBrowserApiBaseUrl();
  let confirmMedia = null;
  try {
    const res = await listProducts(
      { sort: "featured", page: 1, page_size: 4 },
      { next: { revalidate: 60 } },
    );
    confirmMedia = res.items.find((p) => p.primary_media)?.primary_media ?? null;
  } catch {
    confirmMedia = null;
  }

  const isEnquiry = via === "whatsapp" || order?.payment_method === "whatsapp_enquiry";

  return (
    <section className="py-12 lg:py-20">
      <Container className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <Eyebrow>{isEnquiry ? "Enquiry received" : "Order received"}</Eyebrow>
          <h1 className="mt-4 font-display text-[50px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[66px]">
            Thank you. We are on it.
          </h1>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <p className="font-body text-[16px] text-muted">
              {order
                ? `Order ${order.order_number} (${formatInrFromPaise(order.total_paise)}).`
                : `Order ${orderNumber || "[ORDER NUMBER]"}.`}{" "}
              A message from us is on its way to your WhatsApp to confirm size,
              print and delivery date.
            </p>
            {order ? (
              <Badge variant={order.status === "paid" ? "ink" : "gold"}>
                {order.status.replace(/_/g, " ")}
              </Badge>
            ) : null}
          </div>

          <ol className="mt-8 divide-y divide-rule border-y border-rule">
            <li className="flex gap-5 py-5">
              <span className="font-display text-[22px] font-medium leading-none text-gold-text">
                01
              </span>
              <div>
                <h2 className="font-body text-[15px] font-semibold text-ink">
                  We confirm on WhatsApp
                </h2>
                <p className="mt-1 font-body text-[14px] text-muted">
                  Size, print preview and delivery date.
                </p>
              </div>
            </li>
            <li className="flex gap-5 py-5">
              <span className="font-display text-[22px] font-medium leading-none text-gold-text">
                02
              </span>
              <div>
                <h2 className="font-body text-[15px] font-semibold text-ink">
                  We print to order in Surat
                </h2>
                {cleanPublicValue(siteConfig.business.productionTime) ? (
                  <p className="mt-1 font-body text-[14px] text-muted">
                    Usually {cleanPublicValue(siteConfig.business.productionTime)}.
                  </p>
                ) : null}
              </div>
            </li>
            <li className="flex gap-5 py-5">
              <span className="font-display text-[22px] font-medium leading-none text-gold-text">
                03
              </span>
              <div>
                <h2 className="font-body text-[15px] font-semibold text-ink">
                  It ships to your door
                </h2>
                <p className="mt-1 font-body text-[14px] text-muted">
                  Tracking link on WhatsApp.
                </p>
              </div>
            </li>
          </ol>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/shop"
              className={buttonClasses({ variant: "primary", size: "md" })}
            >
              Keep shopping
            </Link>
            <Link
              href="/contact"
              className={buttonClasses({ variant: "outline", size: "md" })}
            >
              Contact us
            </Link>
            {order ? (
              <a
                href={`${publicApiBase}${order.invoice_url}`}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses({ variant: "outline", size: "md" })}
              >
                <Download className="h-4 w-4" strokeWidth={1.7} aria-hidden="true" />
                <span>Download GST invoice</span>
              </a>
            ) : null}
            {isEnquiry && order?.whatsapp_url ? (
              <a
                href={order.whatsapp_url}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses({ variant: "gold", size: "md" })}
              >
                Open WhatsApp confirmation
              </a>
            ) : null}
          </div>

          <div className="mt-8 rounded-[2px] border border-rule bg-linen p-5">
            <p className="font-body text-[14px] font-medium text-ink">
              Want to track this order later? (Optional)
            </p>
            <p className="mt-1 font-body text-[13.5px] text-muted">
              Sign in with your email code to save addresses and download GST invoices anytime.
            </p>
            <Link
              href="/account/login"
              className="mt-3 inline-flex min-h-[44px] items-center font-body text-[14px] font-medium text-ink underline underline-offset-4 hover:text-gold-text"
            >
              Save my details with email OTP
            </Link>
          </div>
        </div>

        <div className="lg:col-span-6">
          <div className="relative aspect-[4/5] w-full overflow-hidden rounded-[2px] border border-rule bg-placeholder">
            {confirmMedia ? (
              <MediaImage
                objectKey={confirmMedia.object_key}
                alt={confirmMedia.alt_text}
                fill
                priority
                blurDataURL={confirmMedia.blur_data_url ?? undefined}
                sizes="(max-width: 1024px) 100vw, 50vw"
                className="object-cover"
              />
            ) : null}
          </div>
        </div>
      </Container>
    </section>
  );
}
