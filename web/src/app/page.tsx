import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Plus } from "lucide-react";
import {
  HeroCollageSlider,
  type HeroCollageImage,
  type HeroCollageSlide,
} from "@/components/home/hero-collage-slider";
import { ProductCard } from "@/components/shop/product-card";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon, type IconName } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import { buildMetadata, staticPreviewKey } from "@/lib/seo";
import {
  formatInrFromPaise,
  getCmsBundle,
  listProducts,
  type ProductListItem,
} from "@/lib/api-client";
import { buildWhatsAppUrl, cleanPublicValue, siteConfig } from "@/lib/site-config";

export const dynamic = "force-dynamic";

export const metadata: Metadata = buildMetadata({
  title: `${siteConfig.brand.name} | Washable Photography Backdrops, Printed in Surat`,
  description: siteConfig.brand.description,
  path: "/",
  imageKey: staticPreviewKey("home"),
  imageAlt: `${siteConfig.brand.name} washable photography backdrops`,
  absoluteTitle: true,
});

const HERO_PILLS = [
  { label: "Newborn Boho", href: "/product/newborn-boho", active: true },
  { label: "Rainbow Birthday", href: "/product/rainbow-birthday", active: false },
  { label: "Jungle Safari", href: "/product/jungle-safari", active: false },
  { label: "Maternity Taupe", href: "/product/maternity-taupe", active: false },
] as const;

const MOMENT_CARDS = [
  {
    slug: "newborn",
    title: "Newborn",
    subtitle: "Soft boho, arches, texture",
    href: "/collections/newborn",
  },
  {
    slug: "birthday",
    title: "Birthday",
    subtitle: "Rainbow, castle, jungle, balloons",
    href: "/collections/birthday",
  },
  {
    slug: "maternity",
    title: "Maternity",
    subtitle: "Quiet, elegant, timeless",
    href: "/collections/maternity",
  },
  {
    slug: "festival",
    title: "Festival",
    subtitle: "Traditional and festive sets",
    href: "/collections/festival",
  },
] as const;

const TICKER_ITEMS: ReadonlyArray<{ label: string; icon: IconName }> = [
  { label: "Washable", icon: "washable-fabric" },
  { label: "Wrinkle resistant", icon: "quality-check" },
  { label: "Matte, no glare", icon: "texture" },
  { label: "Any size you need", icon: "custom-size" },
  { label: "Printed in Surat", icon: "fifteen-years" },
];

const STYLE_LINKS: ReadonlyArray<{ label: string; href: string; icon: IconName }> = [
  { label: "Newborn", href: "/collections/newborn", icon: "newborn" },
  { label: "Birthday", href: "/collections/birthday", icon: "birthday" },
  { label: "Maternity", href: "/collections/maternity", icon: "maternity" },
  { label: "Festival", href: "/collections/festival", icon: "festival" },
  { label: "Christmas", href: "/shop?q=christmas", icon: "christmas" },
  { label: "Janmashtami", href: "/shop?q=janmashtami", icon: "janmashtami" },
  { label: "Boho", href: "/shop?q=boho", icon: "boho" },
  { label: "Luxury", href: "/shop?q=luxury", icon: "luxury" },
  { label: "Balloon", href: "/shop?q=balloon", icon: "balloon" },
  { label: "Wings", href: "/shop?q=wings", icon: "wings" },
  { label: "Curtain", href: "/shop?q=curtain", icon: "curtain" },
  { label: "Vintage", href: "/shop?q=vintage", icon: "vintage" },
  { label: "Texture", href: "/shop?q=texture", icon: "texture" },
  { label: "Kids", href: "/shop?q=kids", icon: "kids" },
];

const HOME_FAQS = [
  {
    question: "Can you print to my wall size?",
    answer:
      "Yes. Alongside 5 x 7, 6 x 8, 8 x 8 and 8 x 10 ft, we print custom wall and floor sizes on request. Share your measurements on the custom size page and we confirm price and delivery before you pay.",
  },
  {
    question: "Can I wash it?",
    answer: `Yes. Every backdrop is printed on washable, wrinkle resistant fabric.${cleanPublicValue(siteConfig.business.washSteps) ? ` ${cleanPublicValue(siteConfig.business.washSteps)}` : ""}`,
  },
  {
    question: "How fast can you deliver?",
    answer: `Every backdrop is printed to order in Surat.${cleanPublicValue(siteConfig.business.deliveryDaysByCity) ? ` Delivery timelines: ${cleanPublicValue(siteConfig.business.deliveryDaysByCity)}` : " We confirm the dispatch date on WhatsApp before printing."}`,
  },
  {
    question: "Do studios get a better rate?",
    answer: `Yes. Pick 3, 6 or 12 themes in our studio sets for bundle pricing matched to your floor sizes.${cleanPublicValue(siteConfig.business.bundleTerms) ? ` ${cleanPublicValue(siteConfig.business.bundleTerms)}` : ""}`,
  },
] as const;

async function fetchBestsellers(): Promise<ProductListItem[]> {
  try {
    const res = await listProducts(
      { sort: "featured", page: 1, page_size: 8 },
      { next: { revalidate: 60 } },
    );
    return res.items;
  } catch {
    return [];
  }
}

async function fetchCollectionProducts(
  collectionSlug: string,
  pageSize = 6,
): Promise<{ items: ProductListItem[]; total: number }> {
  try {
    const res = await listProducts(
      { collection: collectionSlug, sort: "featured", page: 1, page_size: pageSize },
      { next: { revalidate: 60 } },
    );
    return { items: res.items, total: res.total };
  } catch {
    return { items: [], total: 0 };
  }
}

async function fetchCollectionMedia(collectionSlug: string) {
  const { items } = await fetchCollectionProducts(collectionSlug, 4);
  return items.find((p) => p.primary_media)?.primary_media ?? null;
}

function pickSlideImages(
  items: ProductListItem[],
  fallbackItems: ProductListItem[],
  max = 3,
): HeroCollageImage[] {
  const chosen: HeroCollageImage[] = [];
  const seenKeys = new Set<string>();
  const seenBlurs = new Set<string>();
  for (const product of [...items, ...fallbackItems]) {
    const media = product.primary_media;
    if (!media?.object_key || seenKeys.has(media.object_key)) continue;
    if (media.blur_data_url && seenBlurs.has(media.blur_data_url)) continue;
    seenKeys.add(media.object_key);
    if (media.blur_data_url) seenBlurs.add(media.blur_data_url);
    chosen.push({
      objectKey: media.object_key,
      alt: media.alt_text || product.name,
      blurDataURL: media.blur_data_url ?? null,
    });
    if (chosen.length >= max) break;
  }
  return chosen;
}

async function fetchProductMedia(slug: string) {
  try {
    const res = await listProducts(
      { q: slug.replace(/-/g, " "), sort: "featured", page: 1, page_size: 4 },
      { next: { revalidate: 60 } },
    );
    return (
      res.items.find((p) => p.slug === slug)?.primary_media ??
      res.items.find((p) => p.primary_media)?.primary_media ??
      null
    );
  } catch {
    return null;
  }
}

export default async function HomePage() {
  const [
    cmsBundle,
    bestsellers,
    newbornMedia,
    newbornData,
    birthdayData,
    maternityData,
    festivalData,
    textureMedia,
    studioMedia,
  ] = await Promise.all([
    getCmsBundle({ next: { revalidate: 30 } }),
    fetchBestsellers(),
    fetchProductMedia("newborn-boho"),
    fetchCollectionProducts("newborn", 12),
    fetchCollectionProducts("birthday", 6),
    fetchCollectionProducts("maternity", 6),
    fetchCollectionProducts("festival", 6),
    fetchCollectionMedia("texture"),
    fetchCollectionMedia("luxury"),
  ]);
  const birthdayMedia = birthdayData.items.find((p) => p.primary_media)?.primary_media ?? null;
  const maternityMedia = maternityData.items.find((p) => p.primary_media)?.primary_media ?? null;
  const festivalMedia = festivalData.items.find((p) => p.primary_media)?.primary_media ?? null;
  const trustStats = cmsBundle?.trust_stats ?? [];
  const yearsStat = trustStats.find((s) => s.stat_key === "years_printing");
  const deliveriesStat = trustStats.find((s) => s.stat_key === "deliveries_made");
  const studiosStat = trustStats.find((s) => s.stat_key === "studios_supplied");
  const yearsValue = yearsStat?.value_text ?? siteConfig.brand.yearsInBusiness;
  const deliveriesValue = deliveriesStat?.value_text ?? siteConfig.brand.deliveriesMade;
  const studiosValue = studiosStat?.value_text ?? siteConfig.brand.studiosSupplied;
  const homeFaqs =
    cmsBundle?.home_faqs && cmsBundle.home_faqs.length > 0
      ? cmsBundle.home_faqs.map((f) => ({ question: f.question, answer: f.answer }))
      : HOME_FAQS;
  const momentMediaBySlug: Record<string, typeof newbornMedia> = {
    newborn: newbornMedia,
    birthday: birthdayMedia,
    maternity: maternityMedia,
    festival: festivalMedia,
  };
  const heroProduct =
    bestsellers.find((p) => p.slug === "newborn-boho" && p.primary_media) ??
    bestsellers.find((p) => p.primary_media) ??
    bestsellers[0];
  const heroMedia = heroProduct?.primary_media ?? newbornMedia ?? null;
  const startingPrice = formatInrFromPaise(siteConfig.brand.startingPriceInr * 100);
  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I would like to ask about a backdrop.",
  );

  const calmNewbornItems = [...newbornData.items].sort((a, b) => {
    const aHoli = a.name.toLowerCase().includes("holi") ? 1 : 0;
    const bHoli = b.name.toLowerCase().includes("holi") ? 1 : 0;
    if (aHoli !== bHoli) return aHoli - bHoli;
    const aPrimary = a.slug === "newborn-boho" ? 0 : 1;
    const bPrimary = b.slug === "newborn-boho" ? 0 : 1;
    return aPrimary - bPrimary;
  });

  const sliderSlides: HeroCollageSlide[] = [
    {
      id: "newborn",
      eyebrow: "Newborn collection",
      headlinePrefix: "Soft frames for",
      headlineHighlight: "first days.",
      description:
        "Warm boho tones, matte arches and gentle textures printed on washable, glare-free fabric for calm newborn sessions.",
      ctaLabel: "Shop Newborn",
      ctaHref: "/collections/newborn",
      secondaryLabel: "Plan your size",
      secondaryHref: "/planner",
      note: newbornData.total > 0 ? `${newbornData.total} designs available` : "Printed to order in Surat",
      images: pickSlideImages(calmNewbornItems, bestsellers, 3),
    },
    {
      id: "birthday",
      eyebrow: "Birthday collection",
      headlinePrefix: "Celebrate in",
      headlineHighlight: "full colour.",
      description:
        "Cake smash, jungle safari, balloon arches and pastel studio walls crafted to fold flat, hang cleanly and wash after every party.",
      ctaLabel: "Shop Birthday",
      ctaHref: "/collections/birthday",
      secondaryLabel: "Custom wall size",
      secondaryHref: "/custom",
      note: birthdayData.total > 0 ? `${birthdayData.total} designs ready to print` : "4 standard sizes + custom",
      images: pickSlideImages(birthdayData.items, bestsellers, 3),
    },
    {
      id: "maternity",
      eyebrow: "Maternity collection",
      headlinePrefix: "Timeless sets for",
      headlineHighlight: "quiet portraits.",
      description:
        "Subtle drapery, earthy plaster and refined tonal backdrops that keep the focus on every portrait under studio or daylight.",
      ctaLabel: "Shop Maternity",
      ctaHref: "/collections/maternity",
      secondaryLabel: "Studio bundles",
      secondaryHref: "/studios",
      note: maternityData.total > 0 ? `${maternityData.total} curated designs` : "Wrinkle resistant matte fabric",
      images: pickSlideImages(maternityData.items, bestsellers, 3),
    },
    {
      id: "festival",
      eyebrow: "Festival collection",
      headlinePrefix: "Seasonal walls,",
      headlineHighlight: "reused yearly.",
      description:
        "Rich festive backdrops designed to roll away cleanly after each season and come back sharp for next year's shoots.",
      ctaLabel: "Shop Festival",
      ctaHref: "/collections/festival",
      secondaryLabel: "All backdrops",
      secondaryHref: "/shop",
      note: festivalData.total > 0 ? `${festivalData.total} festive designs` : "Dispatched from Surat",
      images: pickSlideImages(festivalData.items, bestsellers, 3),
    },
  ].filter((slide) => slide.images.length > 0);

  const cmsHeroSlides = (cmsBundle?.banners ?? [])
    .filter((b) => b.placement === "hero_slide" && b.title.trim() && b.link_url?.startsWith("/"))
    .map((b, idx): HeroCollageSlide => ({
      id: `banner-${b.id}`,
      eyebrow: "Featured",
      headlinePrefix: b.title,
      headlineHighlight: "",
      description: b.body_text,
      ctaLabel: "Explore now",
      ctaHref: b.link_url!,
      secondaryLabel: "Shop all",
      secondaryHref: "/shop",
      images: pickSlideImages(bestsellers.slice(idx), bestsellers, 3),
    }));
  const allSliderSlides = [...cmsHeroSlides, ...sliderSlides];

  return (
    <div className="pb-20 lg:pb-0">
      {/* 1. Hero */}
      <section className="py-10 lg:py-14">
        <Container className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
          <div className="lg:col-span-6">
            <div className="flex items-center gap-3">
              <span className="hidden h-px w-8 bg-gold-text lg:block" aria-hidden="true" />
              <Eyebrow>Photography backdrops, printed to order</Eyebrow>
            </div>

            <h1 className="mt-5 font-display text-[46px] font-medium leading-[0.95] tracking-[-0.025em] text-ink sm:text-[66px] lg:text-[82px]">
              Where every first photo{" "}
              <em className="font-normal italic text-gold-text">begins.</em>
            </h1>

            <p className="mt-6 max-w-[440px] font-body text-[16px] leading-[1.65] text-muted sm:text-[17px]">
              {siteConfig.brand.shortDescription} Hang it, shoot it, wash it,
              shoot again.
            </p>

            <div className="mt-8 hidden flex-wrap gap-3 lg:flex">
              <Link
                href="/shop"
                className={buttonClasses({ variant: "primary", size: "md" })}
              >
                Shop backdrops from {startingPrice}
              </Link>
              <Link
                href="/custom"
                className={buttonClasses({ variant: "outline", size: "md" })}
              >
                Send us your wall size
              </Link>
            </div>

            <div className="mt-10 hidden items-center gap-10 lg:flex">
              <div>
                <p className="font-display text-[30px] font-medium leading-none text-ink">
                  {yearsValue} years
                </p>
                <p className="mt-1 font-body text-[13px] text-muted">
                  printing backdrops
                </p>
              </div>
              <div>
                <p className="font-display text-[30px] font-medium leading-none text-ink">
                  {deliveriesValue}
                </p>
                <p className="mt-1 font-body text-[13px] text-muted">
                  deliveries made
                </p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="relative">
              <Link
                href={`/product/${heroProduct?.slug ?? "newborn-boho"}`}
                className="group relative block aspect-[4/5] w-full overflow-hidden rounded-[2px] border border-rule/80 bg-placeholder focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
              >
                {heroMedia ? (
                  <MediaImage
                    objectKey={heroMedia.object_key}
                    alt={heroMedia.alt_text}
                    fill
                    priority
                    blurDataURL={heroMedia.blur_data_url ?? undefined}
                    sizes="(max-width: 640px) calc(100vw - 40px), (max-width: 1024px) 92vw, 50vw"
                    className="object-cover"
                  />
                ) : (
                  <div className="flex h-full w-full items-center justify-center bg-placeholder p-6 text-center">
                    <span className="font-body text-[13px] uppercase tracking-[1.4px] text-[#3D4841]">
                      Hero photo loads from media service
                    </span>
                  </div>
                )}

                <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink/80 via-ink/35 to-transparent p-5 pt-16 sm:p-6">
                  <div className="flex items-end justify-between gap-4">
                    <p className="font-display text-[30px] font-medium leading-none text-ivory sm:text-[34px]">
                      {heroProduct?.name ?? "Newborn Boho"}
                    </p>
                    <span className="hidden items-center gap-1 font-body text-[13px] text-ivory/90 underline underline-offset-4 sm:inline-flex">
                      View this backdrop
                      <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.7} aria-hidden="true" />
                    </span>
                  </div>
                </div>
              </Link>

              <div className="absolute top-6 -left-3 hidden rounded-[2px] border border-rule bg-ivory px-5 py-4 shadow-sm lg:block">
                <p className="font-display text-[30px] font-medium leading-none text-ink">
                  {startingPrice}
                </p>
                <p className="mt-1 font-body text-[12px] text-muted">
                  Starting price per backdrop
                </p>
              </div>
            </div>

            {/* Desktop hero pills */}
            <div className="mt-4 hidden flex-wrap gap-2 lg:flex">
              {HERO_PILLS.map((pill) => (
                <Link
                  key={pill.href}
                  href={pill.href}
                  className={
                    pill.active
                      ? "inline-flex min-h-[36px] items-center rounded-full border border-ink bg-ink px-4 font-body text-[12.5px] font-medium text-ivory transition-colors hover:bg-ink-hover"
                      : "inline-flex min-h-[36px] items-center rounded-full border border-rule bg-ivory px-4 font-body text-[12.5px] text-ink transition-colors hover:border-ink"
                  }
                >
                  {pill.label}
                </Link>
              ))}
            </div>

            {/* Mobile stat tiles */}
            <div className="mt-4 grid grid-cols-2 gap-3 lg:hidden">
              <div className="rounded-[2px] bg-linen px-4 py-4">
                <Icon name="fifteen-years" size={28} className="mb-2 text-ink" />
                <p className="font-display text-[26px] font-medium leading-none text-ink">
                  {yearsValue} years
                </p>
                <p className="mt-1 font-body text-[12.5px] text-muted">
                  in the business
                </p>
              </div>
              <div className="rounded-[2px] bg-linen px-4 py-4">
                <Icon name="delivery" size={28} className="mb-2 text-ink" />
                <p className="font-display text-[26px] font-medium leading-none text-ink">
                  {deliveriesValue}
                </p>
                <p className="mt-1 font-body text-[12.5px] text-muted">
                  deliveries made
                </p>
              </div>
            </div>
          </div>
        </Container>
      </section>

      {/* 2. Dark trust strip (desktop) */}
      <section className="hidden bg-ink py-11 text-ivory lg:block">
        <Container className="grid grid-cols-3 gap-8 text-center">
          <div className="flex flex-col items-center">
            <Icon name="fifteen-years" size={38} className="mb-3 text-ivory" />
            <p className="font-display text-[44px] font-medium leading-none text-ivory">
              {yearsValue}
            </p>
            <p className="mt-2 font-body text-[13.5px] text-ivory/80">
              {yearsStat?.label ?? "years in the backdrop business"}
            </p>
          </div>
          <div className="flex flex-col items-center">
            <Icon name="delivery" size={38} className="mb-3 text-ivory" />
            <p className="font-display text-[44px] font-medium leading-none text-ivory">
              {deliveriesValue}
            </p>
            <p className="mt-2 font-body text-[13.5px] text-ivory/80">
              {deliveriesStat?.label ?? "deliveries to studios and families"}
            </p>
          </div>
          <div className="flex flex-col items-center">
            <Icon name="studio-sets" size={38} className="mb-3 text-ivory" />
            <p className="font-display text-[44px] font-medium leading-none text-ivory">
              {studiosValue}
            </p>
            <p className="mt-2 font-body text-[13.5px] text-ivory/80">
              {studiosStat?.label ?? "studios we supply"}
            </p>
          </div>
        </Container>
      </section>

      {/* 3. Feature strip (desktop) */}
      <section className="hidden border-b border-rule bg-linen py-4 lg:block">
        <Container className="flex flex-wrap items-center justify-between gap-4 font-display text-[20px] italic text-ink">
          {TICKER_ITEMS.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-2.5">
              <Icon name={item.icon} size={24} className="text-ink" />
              <span>{item.label}</span>
            </span>
          ))}
        </Container>
      </section>

      {/* 3b. Featured collection collage slider */}
      <HeroCollageSlider slides={allSliderSlides} />

      {/* 4. Shop by the moment */}
      <section className="py-12 lg:py-20">
        <Container>
          <div className="flex items-end justify-between gap-4">
            <h2 className="font-display text-[36px] font-medium leading-[1.05] tracking-[-0.02em] text-ink sm:text-[46px]">
              Shop by the moment
            </h2>
            <Link
              href="/shop"
              className="hidden min-h-[44px] items-center font-body text-[14px] text-ink underline underline-offset-4 transition-colors hover:text-gold-text lg:inline-flex"
            >
              See every backdrop
            </Link>
          </div>

          <div className="mt-7 grid grid-cols-2 gap-4 lg:mt-9 lg:grid-cols-4 lg:gap-5">
            {MOMENT_CARDS.map((card) => {
              const cardMedia = momentMediaBySlug[card.slug] ?? heroMedia;
              return (
                <Link
                  key={card.slug}
                  href={card.href}
                  className="group relative block aspect-[3/4] overflow-hidden rounded-[2px] border border-rule/80 bg-placeholder focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
                >
                  {cardMedia ? (
                    <MediaImage
                      objectKey={cardMedia.object_key}
                      alt={`${card.title} photography backdrops`}
                      fill
                      blurDataURL={cardMedia.blur_data_url ?? undefined}
                      sizes="(max-width: 1024px) 50vw, 25vw"
                      className="object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                    />
                  ) : null}
                  <div className="absolute inset-0 bg-gradient-to-t from-ink/80 via-ink/25 to-transparent" />
                  <div className="absolute inset-x-0 bottom-0 p-4 sm:p-5">
                    <p className="font-display text-[26px] font-medium leading-none text-ivory sm:text-[30px]">
                      {card.title}
                    </p>
                    <p className="mt-1.5 hidden font-body text-[12.5px] text-ivory/85 sm:block">
                      {card.subtitle}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </Container>
      </section>

      {/* 5. The bestsellers */}
      <section className="border-t border-rule py-12 lg:py-20">
        <Container>
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <Eyebrow className="hidden lg:block">Most ordered</Eyebrow>
              <h2 className="font-display text-[36px] font-medium leading-[1.05] tracking-[-0.02em] text-ink sm:text-[46px] lg:mt-3">
                <span className="lg:hidden">Bestsellers</span>
                <span className="hidden lg:inline">The bestsellers</span>
              </h2>
            </div>
            <p className="hidden max-w-[360px] font-body text-[14.5px] leading-[1.6] text-muted lg:block">
              One backdrop, used again for every festival, birthday and milestone.
              That is why parents and studios re-order.
            </p>
          </div>

          {bestsellers.length > 0 ? (
            <div className="mt-7 grid grid-cols-2 gap-x-4 gap-y-8 lg:mt-9 lg:grid-cols-4 lg:gap-x-5 lg:gap-y-10">
              {bestsellers.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>
          ) : (
            <div className="mt-8 rounded-[2px] border border-rule bg-linen p-8 text-center">
              <p className="font-body text-[15px] text-muted">
                Products load from the catalog API. Start the API server to view live bestsellers.
              </p>
            </div>
          )}

          {/* Mobile urgent shoot callout */}
          <div className="mt-10 rounded-[2px] bg-ink p-6 text-ivory lg:hidden">
            <h2 className="font-display text-[32px] font-medium leading-[1.08] text-ivory">
              Shooting this week?
            </h2>
            <p className="mt-2 font-body text-[14.5px] leading-[1.6] text-ivory/85">
              Send your wall size and date. A person replies on WhatsApp
              {cleanPublicValue(siteConfig.contact.replyTime)
                ? ` within ${cleanPublicValue(siteConfig.contact.replyTime)}.`
                : "."}
            </p>
          </div>
        </Container>
      </section>

      {/* 5b. How it works (3 steps: Choose, Size, Delivered) */}
      <section className="border-t border-rule bg-ivory py-12 lg:py-16">
        <Container>
          <div className="max-w-[540px]">
            <Eyebrow>How it works</Eyebrow>
            <h2 className="mt-3 font-display text-[36px] font-medium leading-[1.05] text-ink sm:text-[44px]">
              From screen to studio in three simple steps.
            </h2>
          </div>
          <ol className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-3">
            <li className="rounded-[2px] border border-rule bg-linen/60 p-6">
              <div className="flex items-center justify-between">
                <span className="font-display text-[28px] font-medium text-gold-text">01</span>
                <Icon name="step-choose" size={44} className="text-ink" />
              </div>
              <h3 className="mt-3 font-body text-[16px] font-semibold text-ink">Choose your theme</h3>
              <p className="mt-1.5 font-body text-[14.5px] text-muted">
                Browse 600+ washable designs or send your own idea on WhatsApp.
              </p>
            </li>
            <li className="rounded-[2px] border border-rule bg-linen/60 p-6">
              <div className="flex items-center justify-between">
                <span className="font-display text-[28px] font-medium text-gold-text">02</span>
                <Icon name="step-size" size={44} className="text-ink" />
              </div>
              <h3 className="mt-3 font-body text-[16px] font-semibold text-ink">Pick your wall size</h3>
              <p className="mt-1.5 font-body text-[14.5px] text-muted">
                Select 5x7, 6x8, 8x8, 8x10 ft, or request any custom wall and floor measurement.
              </p>
            </li>
            <li className="rounded-[2px] border border-rule bg-linen/60 p-6">
              <div className="flex items-center justify-between">
                <span className="font-display text-[28px] font-medium text-gold-text">03</span>
                <Icon name="step-delivered" size={44} className="text-ink" />
              </div>
              <h3 className="mt-3 font-body text-[16px] font-semibold text-ink">Printed & delivered</h3>
              <p className="mt-1.5 font-body text-[14.5px] text-muted">
                Printed to order in Surat on matte fabric and shipped with tracking.
              </p>
            </li>
          </ol>

          <div className="mt-10 border-t border-rule pt-8">
            <h3 className="font-body text-[12px] font-semibold uppercase tracking-[1.5px] text-muted">
              Browse occasions and styles
            </h3>
            <div className="mt-4 flex flex-wrap gap-2.5">
              {STYLE_LINKS.map((item) => (
                <Link
                  key={item.label}
                  href={item.href}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-[2px] border border-rule bg-ivory px-3.5 font-body text-[13.5px] text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                >
                  <Icon name={item.icon} size={22} className="text-ink" />
                  <span>{item.label}</span>
                </Link>
              ))}
            </div>
          </div>
        </Container>
      </section>

      {/* 6. Why it feels different */}
      <section className="hidden border-y border-rule bg-linen lg:block">
        <div className="mx-auto grid max-w-[1360px] grid-cols-12 items-stretch">
          <div className="relative col-span-6 min-h-[520px] overflow-hidden bg-placeholder">
            {(textureMedia ?? heroMedia) ? (
              <MediaImage
                objectKey={(textureMedia ?? heroMedia)!.object_key}
                alt={(textureMedia ?? heroMedia)!.alt_text}
                fill
                blurDataURL={(textureMedia ?? heroMedia)!.blur_data_url ?? undefined}
                sizes="50vw"
                className="object-cover"
              />
            ) : null}
          </div>
          <div className="col-span-6 flex flex-col justify-center px-14 py-16">
            <Eyebrow>Why it feels different</Eyebrow>
            <h2 className="mt-4 font-display text-[46px] font-medium leading-[1.05] tracking-[-0.02em] text-ink">
              A backdrop should disappear, so the baby becomes the picture.
            </h2>

            <ol className="mt-8 space-y-6">
              <li className="flex items-start gap-4">
                <Icon name="quality-check" size={32} className="mt-0.5 text-ink" />
                <div>
                  <h3 className="font-body text-[15px] font-semibold text-ink">
                    Matte, never shiny
                  </h3>
                  <p className="mt-1 font-body text-[14.5px] text-muted">
                    No glare under studio lights.
                    {cleanPublicValue(siteConfig.business.fabricAndPrintShort)
                      ? ` ${cleanPublicValue(siteConfig.business.fabricAndPrintShort)}`
                      : ""}
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-4">
                <Icon name="washable-fabric" size={32} className="mt-0.5 text-ink" />
                <div>
                  <h3 className="font-body text-[15px] font-semibold text-ink">
                    Washes clean
                  </h3>
                  <p className="mt-1 font-body text-[14.5px] text-muted">
                    Milk, cake and accidents happen. Wash it and shoot again.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-4">
                <Icon name="custom-size" size={32} className="mt-0.5 text-ink" />
                <div>
                  <h3 className="font-body text-[15px] font-semibold text-ink">
                    Printed to your wall
                  </h3>
                  <p className="mt-1 font-body text-[14.5px] text-muted">
                    Tell us the size. Price and date are confirmed before you pay.
                  </p>
                </div>
              </li>
            </ol>

            <div className="mt-9">
              <Link
                href="/custom"
                className={buttonClasses({ variant: "primary", size: "md" })}
              >
                Get a custom size
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* 7. Photographers and studios */}
      <section className="hidden bg-ink py-16 text-ivory lg:block lg:py-20">
        <Container className="grid grid-cols-12 items-center gap-12">
          <div className="col-span-5">
            <Eyebrow tone="dark">Photographers and studios</Eyebrow>
            <h2 className="mt-4 font-display text-[48px] font-medium leading-[1.03] tracking-[-0.02em] text-ivory">
              Refresh the whole studio in one order.
            </h2>
            <p className="mt-5 font-body text-[15.5px] leading-[1.65] text-ivory/80">
              New sets bring new bookings. Pick 3, 6 or 12 themes and we match
              the sizes to your floor, so no client sees the same corner twice.
            </p>
            <div className="mt-8">
              <Link
                href="/studios"
                className={buttonClasses({ variant: "gold", size: "md" })}
              >
                See studio sets
              </Link>
            </div>
          </div>
          <div className="col-span-7">
            <div className="relative aspect-[16/10] w-full overflow-hidden rounded-[2px] border border-dark-rule bg-placeholder">
              {(studioMedia ?? heroMedia) ? (
                <MediaImage
                  objectKey={(studioMedia ?? heroMedia)!.object_key}
                  alt={(studioMedia ?? heroMedia)!.alt_text}
                  fill
                  blurDataURL={(studioMedia ?? heroMedia)!.blur_data_url ?? undefined}
                  sizes="58vw"
                  className="object-cover"
                />
              ) : null}
            </div>
          </div>
        </Container>
      </section>

      {/* 8. Reviews band (verified DB only, zero fake stars) */}
      <section className="hidden py-16 lg:block lg:py-20">
        <Container>
          <h2 className="text-center font-display text-[44px] font-medium leading-[1.06] tracking-[-0.02em] text-ink">
            Heard from people who shoot with them
          </h2>
          <div className="mt-10 grid grid-cols-3 gap-6">
            {[1, 2, 3].map((slot) => (
              <div
                key={slot}
                className="rounded-[2px] border border-rule/80 bg-linen p-7"
              >
                <p className="font-body text-[11.5px] font-medium uppercase tracking-[1.4px] text-gold-text">
                  Verified buyers only
                </p>
                <p className="mt-4 font-display text-[22px] font-normal leading-[1.35] text-ink">
                  Verified customer reviews appear here once delivered orders are reviewed.
                </p>
                <p className="mt-5 font-body text-[13px] text-muted">
                  From delivered Backdrop Imperia orders
                </p>
              </div>
            ))}
          </div>
        </Container>
      </section>

      {/* 9. Guarantee & FAQ preview */}
      <section className="hidden border-t border-rule py-16 lg:block lg:py-20">
        <Container className="grid grid-cols-12 gap-12">
          <div className="col-span-5">
            <Icon name="easy-returns" size={38} className="mb-4 text-ink" />
            <h2 className="font-display text-[44px] font-medium leading-[1.05] tracking-[-0.02em] text-ink">
              If it is not right, we fix it.
            </h2>
            {cleanPublicValue(siteConfig.policies.shortReturnPolicy) ? (
              <p className="mt-4 font-body text-[14.5px] leading-[1.65] text-muted">
                {cleanPublicValue(siteConfig.policies.shortReturnPolicy)}
              </p>
            ) : null}
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-5 inline-flex min-h-[44px] items-center gap-2 font-body text-[14px] font-medium text-ink underline underline-offset-4 transition-colors hover:text-gold-text"
            >
              <Icon name="whatsapp-support" size={20} className="text-ink" />
              <span>Ask us anything on WhatsApp</span>
            </a>
          </div>

          <div className="col-span-7 divide-y divide-rule border-y border-rule">
            {homeFaqs.map((faq) => (
              <details key={faq.question} className="group py-1">
                <summary className="flex min-h-[56px] cursor-pointer list-none items-center justify-between gap-4 font-display text-[24px] font-medium text-ink transition-colors hover:text-gold-text [&::-webkit-details-marker]:hidden">
                  <span>{faq.question}</span>
                  <Plus
                    className="h-5 w-5 shrink-0 text-gold-text transition-transform duration-150 group-open:rotate-45"
                    strokeWidth={1.6}
                    aria-hidden="true"
                  />
                </summary>
                <p className="pb-5 font-body text-[14.5px] leading-[1.65] text-muted">
                  {faq.answer}
                </p>
              </details>
            ))}
          </div>
        </Container>
      </section>

      {/* 10. Closing dark banner */}
      <section className="hidden bg-ink py-20 text-center text-ivory lg:block">
        <Container className="max-w-[780px]">
          <h2 className="font-display text-[52px] font-medium leading-[1.04] tracking-[-0.02em] text-ivory">
            Your next shoot is only as good as the wall behind it.
          </h2>
          <p className="mt-4 font-body text-[16px] text-ivory/80">
            Choose today so it is ready before the big day.
          </p>
          <div className="mt-8">
            <Link
              href="/shop"
              className={buttonClasses({ variant: "gold", size: "md" })}
            >
              Choose my backdrop
            </Link>
          </div>
        </Container>
      </section>

      {/* Mobile sticky bottom CTA bar matching Homepage mobile.png */}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-rule bg-ivory p-3 lg:hidden">
        <div className="grid grid-cols-2 gap-2.5">
          <Link
            href="/shop"
            className={buttonClasses({
              variant: "primary",
              size: "compact",
              fullWidth: true,
              className: "px-3 text-[13.5px]",
            })}
          >
            Shop from {startingPrice}
          </Link>
          <a
            href={whatsappUrl}
            target="_blank"
            rel="noopener noreferrer"
            className={buttonClasses({
              variant: "outline",
              size: "compact",
              fullWidth: true,
              className: "px-3 text-[13.5px]",
            })}
          >
            WhatsApp us
          </a>
        </div>
      </div>
    </div>
  );
}
