import type { Metadata } from "next";
import Link from "next/link";
import { Star } from "lucide-react";
import { JsonLd } from "@/components/seo/json-ld";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { getVerifiedReviews } from "@/lib/api-client";
import { buildBreadcrumbJsonLd, buildMetadata, staticPreviewKey } from "@/lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: "Verified Customer Reviews",
  description:
    "Honest feedback from verified Backdrop Imperia orders only. No imported or unverified ratings.",
  path: "/reviews",
  imageKey: staticPreviewKey("home"),
  imageAlt: "Backdrop Imperia verified reviews",
});

export default async function ReviewsPage() {
  const data = await getVerifiedReviews(48);
  const breadcrumb = buildBreadcrumbJsonLd([
    { name: "Home", path: "/" },
    { name: "Reviews", path: "/reviews" },
  ]);

  return (
    <section className="py-12 lg:py-20">
      <JsonLd data={breadcrumb} />
      <Container>
        <Eyebrow>Verified orders only</Eyebrow>
        <h1 className="mt-4 font-display text-[48px] font-medium leading-[0.98] tracking-[-0.025em] text-ink sm:text-[62px]">
          Customer reviews
        </h1>
        <p className="mt-4 max-w-[560px] font-body text-[16px] leading-[1.65] text-muted">
          Every review published here comes from a confirmed, completed order.
          We never import, buy or invent ratings.
        </p>

        {data.items.length === 0 ? (
          <div className="mt-10 max-w-[600px] rounded-[2px] border border-rule bg-linen p-8">
            <h2 className="font-display text-[30px] font-medium text-ink">
              No verified reviews published yet
            </h2>
            <p className="mt-3 font-body text-[15px] leading-[1.6] text-muted">
              Once customers leave feedback on delivered orders and our team
              approves them, they will appear right here.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/shop" className={buttonClasses({ variant: "primary", size: "md" })}>
                Browse backdrops
              </Link>
              <Link href="/account" className={buttonClasses({ variant: "outline", size: "md" })}>
                View your orders
              </Link>
            </div>
          </div>
        ) : (
          <>
            {typeof data.average_rating === "number" ? (
              <div className="mt-8 inline-flex items-center gap-3 rounded-[2px] border border-rule bg-linen px-5 py-3">
                <span className="font-display text-[32px] font-medium leading-none text-ink">
                  {data.average_rating.toFixed(1)}
                </span>
                <div className="font-body text-[13px] text-muted">
                  <p className="font-medium text-ink">
                    {data.review_count} verified review{data.review_count === 1 ? "" : "s"}
                  </p>
                  <p>From confirmed purchases</p>
                </div>
              </div>
            ) : null}

            <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
              {data.items.map((review) => (
                <article
                  key={review.id}
                  className="flex flex-col justify-between rounded-[2px] border border-rule bg-linen p-6"
                >
                  <div>
                    <div
                      className="flex items-center gap-0.5 text-gold-text"
                      aria-label={`${review.rating} out of 5 stars`}
                    >
                      {Array.from({ length: 5 }).map((_, idx) => (
                        <Star
                          key={idx}
                          className="h-4 w-4"
                          fill={idx < review.rating ? "currentColor" : "none"}
                          strokeWidth={1.6}
                          aria-hidden="true"
                        />
                      ))}
                    </div>
                    <p className="mt-3 font-body text-[15px] leading-[1.6] text-ink">
                      {review.body}
                    </p>
                  </div>
                  <div className="mt-5 border-t border-rule pt-4 font-body text-[13px] text-muted">
                    <p className="font-medium text-ink">
                      {review.reviewer_name}
                      {review.reviewer_location ? `, ${review.reviewer_location}` : ""}
                    </p>
                    <Link
                      href={`/product/${review.product_slug}`}
                      className="mt-1 inline-flex underline underline-offset-4 hover:text-gold-text"
                    >
                      {review.product_name}
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </Container>
    </section>
  );
}
