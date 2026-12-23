import Link from "next/link";
import { ProductCardActions } from "@/components/shop/product-card-actions";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { MediaImage } from "@/components/ui/media-image";
import { formatInrFromPaise, type ProductListItem } from "@/lib/api-client";

function badgeVariantFor(label: string): BadgeVariant {
  const lower = label.toLowerCase();
  if (lower === "bestseller") return "ivory";
  if (lower === "festival") return "gold";
  if (lower === "luxury") return "ink";
  return "ivory";
}

type ProductCardProps = {
  product: ProductListItem;
  showMetaRow?: boolean;
  priority?: boolean;
};

export function ProductCard({
  product,
  showMetaRow = true,
  priority = false,
}: ProductCardProps) {
  const media = product.primary_media;
  const priceLabel = `From ${formatInrFromPaise(product.starting_price_paise)}`;

  return (
    <article className="group block">
      <Link
        href={`/product/${product.slug}`}
        className="block focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
      >
        <div className="relative aspect-[4/5] w-full overflow-hidden rounded-[2px] border border-rule/80 bg-placeholder">
          {media ? (
            <MediaImage
              objectKey={media.thumb_storage_key ?? media.object_key}
              variant="thumb"
              alt={media.alt_text}
              fill
              priority={priority}
              blurDataURL={media.blur_data_url ?? undefined}
              sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
              className="object-cover transition-transform duration-300 group-hover:scale-[1.02]"
            />
          ) : (
            <div
              aria-label={`${product.name} photo placeholder`}
              className="flex h-full w-full items-center justify-center bg-placeholder p-4 text-center"
            >
              <span className="font-body text-[12px] uppercase tracking-[1.2px] text-[#3D4841]">
                Photo pending
              </span>
            </div>
          )}

          {product.badge ? (
            <div className="absolute top-3 left-3">
              <Badge variant={badgeVariantFor(product.badge)} className="shadow-none">
                {product.badge}
              </Badge>
            </div>
          ) : null}
        </div>

        {showMetaRow ? (
          <div className="mt-3 flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="truncate font-display text-[22px] font-medium leading-[1.15] text-ink transition-colors group-hover:text-gold-text">
                {product.name}
              </h3>
              <p className="mt-0.5 font-body text-[13px] text-muted">
                {product.occasion}
                {product.style ? ` \u00B7 ${product.style}` : ""}
              </p>
            </div>
            <p className="shrink-0 pt-1 font-body text-[13px] font-medium text-ink">
              {priceLabel}
            </p>
          </div>
        ) : (
          <div className="mt-3 flex items-baseline justify-between gap-2">
            <h3 className="truncate font-display text-[21px] font-medium leading-[1.15] text-ink transition-colors group-hover:text-gold-text">
              {product.name}
            </h3>
            <p className="shrink-0 font-body text-[12.5px] text-muted">{priceLabel}</p>
          </div>
        )}
      </Link>
      {showMetaRow ? (
        <ProductCardActions
          productId={product.id}
          productSlug={product.slug}
          productName={product.name}
          startingPricePaise={product.starting_price_paise}
          thumbKey={media?.thumb_storage_key ?? media?.object_key ?? null}
        />
      ) : null}
    </article>
  );
}
