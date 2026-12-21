"use client";

import {
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  MessageCircle,
  Pause,
  Play,
  Plus,
  X,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon } from "@/components/ui/icon";
import { MediaImage } from "@/components/ui/media-image";
import { trackMarketingEvent } from "@/lib/analytics";
import {
  addCartItem,
  ApiError,
  formatInrFromPaise,
  type HeroSlidePublic,
  type HeroSlideVariant,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { getMediaVariantUrl } from "@/lib/media-loader";
import { renderHeadlineWithAccent } from "@/lib/headline";
import { ROUTES } from "@/lib/routes";

const SWIPE_THRESHOLD_PX = 50;

type HeroSliderProps = {
  slides: HeroSlidePublic[];
  enabled: boolean;
  autoAdvance: boolean;
  intervalMs: number;
  startingPriceLabel: string;
  yearsValue: string;
  deliveriesValue: string;
};

export function HeroSlider({
  slides,
  enabled,
  autoAdvance,
  intervalMs,
  startingPriceLabel,
  yearsValue,
  deliveriesValue,
}: HeroSliderProps) {
  const effectiveSlides = enabled ? slides : slides.slice(0, 1);
  const count = effectiveSlides.length;
  const isCarousel = enabled && count > 1;

  const regionRef = useRef<HTMLDivElement | null>(null);
  const pointerStartX = useRef<number | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [loopCompleted, setLoopCompleted] = useState(false);
  const [isHovering, setIsHovering] = useState(false);
  const [hasFocusWithin, setHasFocusWithin] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const [pickerSlideId, setPickerSlideId] = useState<string | null>(null);
  const [addingVariantId, setAddingVariantId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{
    slideId: string;
    message: string;
    tone: "ok" | "error";
  } | null>(null);

  const viewedRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setPrefersReducedMotion(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  const safeIndex = count > 0 ? Math.min(activeIndex, count - 1) : 0;
  const activeSlide = effectiveSlides[safeIndex];

  // Track slide view once per session per slide (consent-aware)
  useEffect(() => {
    if (!activeSlide || viewedRef.current.has(activeSlide.id)) return;
    viewedRef.current.add(activeSlide.id);
    void trackMarketingEvent("hero_slide_view", {
      slide_id: activeSlide.id,
      slide_index: safeIndex,
      product_slug: activeSlide.product_slug,
    });
  }, [activeSlide, safeIndex]);

  // Preload only the next slide image on idle
  useEffect(() => {
    if (!isCarousel || typeof window === "undefined") return;
    const nextSlide = effectiveSlides[(safeIndex + 1) % count];
    if (!nextSlide?.media.object_key) return;
    const timer = window.setTimeout(() => {
      const img = new window.Image();
      img.src = getMediaVariantUrl(nextSlide.media.object_key, "main");
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [count, effectiveSlides, isCarousel, safeIndex]);

  const goToSlide = useCallback(
    (index: number, focusChip = false) => {
      if (count === 0) return;
      const wrapped = ((index % count) + count) % count;
      setActiveIndex(wrapped);
      setPickerSlideId(null);
      if (focusChip && regionRef.current) {
        const tab = regionRef.current.querySelector<HTMLButtonElement>(
          `#hero-tab-${wrapped}`,
        );
        tab?.focus();
      }
    },
    [count],
  );

  const shouldAutoAdvance =
    isCarousel &&
    autoAdvance &&
    !isPaused &&
    !loopCompleted &&
    !isHovering &&
    !hasFocusWithin &&
    !prefersReducedMotion &&
    pickerSlideId === null;

  useEffect(() => {
    if (!shouldAutoAdvance) return;
    const timer = window.setInterval(() => {
      if (safeIndex + 1 >= count) {
        setLoopCompleted(true);
        return;
      }
      goToSlide(safeIndex + 1);
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [count, goToSlide, intervalMs, safeIndex, shouldAutoAdvance]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (!isCarousel) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      goToSlide(safeIndex + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      goToSlide(safeIndex - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      goToSlide(0);
    } else if (event.key === "End") {
      event.preventDefault();
      goToSlide(count - 1);
    }
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement | null;
    if (target?.closest("a, button, input, select")) {
      pointerStartX.current = null;
      return;
    }
    pointerStartX.current = event.clientX;
  };

  const handlePointerUp = (event: React.PointerEvent<HTMLDivElement>) => {
    if (pointerStartX.current === null || !isCarousel) return;
    const delta = event.clientX - pointerStartX.current;
    pointerStartX.current = null;
    if (Math.abs(delta) >= SWIPE_THRESHOLD_PX) {
      goToSlide(delta < 0 ? safeIndex + 1 : safeIndex - 1);
    }
  };

  const handleQuickAdd = async (slide: HeroSlidePublic, variant: HeroSlideVariant) => {
    setAddingVariantId(variant.id);
    setFeedback(null);
    try {
      const cart = await addCartItem(variant.id, 1);
      window.dispatchEvent(
        new CustomEvent("bi-cart-updated", { detail: { count: cart.item_count } }),
      );
      setPickerSlideId(null);
      setFeedback({
        slideId: slide.id,
        message: `Added ${slide.product_name} (${variant.size_label}) to bag.`,
        tone: "ok",
      });
      void trackMarketingEvent("hero_cta_click", {
        slide_id: slide.id,
        button: "quick_add",
        variant_sku: variant.sku,
      });
    } catch (err) {
      setFeedback({
        slideId: slide.id,
        message:
          err instanceof ApiError
            ? err.message
            : "Could not add this size to your bag. Please try again.",
        tone: "error",
      });
    } finally {
      setAddingVariantId(null);
    }
  };

  if (count === 0) {
    return null;
  }

  return (
    <div>
      {/* Carousel region: WHOLE hero block slides together in one CSS grid stack (CLS 0) */}
      <div
        ref={regionRef}
        role={isCarousel ? "region" : undefined}
        aria-roledescription={isCarousel ? "carousel" : undefined}
        aria-label={isCarousel ? "Featured backdrops" : undefined}
        onKeyDown={handleKeyDown}
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onPointerCancel={() => {
          pointerStartX.current = null;
        }}
        onMouseEnter={() => setIsHovering(true)}
        onMouseLeave={() => setIsHovering(false)}
        onFocusCapture={() => setHasFocusWithin(true)}
        onBlurCapture={(e) => {
          if (!regionRef.current?.contains(e.relatedTarget as Node | null)) {
            setHasFocusWithin(false);
          }
        }}
        className="relative"
      >
        <div
          aria-live={shouldAutoAdvance ? "off" : "polite"}
          aria-atomic="false"
          className="grid"
        >
          {effectiveSlides.map((slide, index) => {
            const isActive = index === safeIndex;
            const eyebrow = slide.eyebrow?.trim() || "";
            const headline = slide.headline?.trim() || slide.title || "";
            const description = slide.description?.trim() || "";
            const primaryLabel = slide.primary_label?.trim() || "";
            const primaryLink = slide.primary_link?.trim() || ROUTES.product(slide.product_slug);
            const secondaryLabel = slide.secondary_label?.trim() || "";
            const secondaryLink = slide.secondary_link?.trim() || "";
            const showQuickAdd =
              (slide.show_quick_add ?? true) &&
              slide.cta_set !== "view_only" &&
              slide.cta_set !== "view_whatsapp" &&
              slide.variants.length > 0;
            const showWhatsApp =
              (slide.show_whatsapp ?? true) && slide.cta_set !== "view_only";
            const caption = slide.image_caption?.trim() || slide.title || "";
            const pickerOpen = pickerSlideId === slide.id;
            const slideFeedback =
              feedback && feedback.slideId === slide.id ? feedback : null;
            const HeadingTag = index === 0 ? "h1" : "h2";

            return (
              <div
                key={slide.id}
                id={`hero-slide-${index}`}
                role={isCarousel ? "group" : undefined}
                aria-roledescription={isCarousel ? "slide" : undefined}
                aria-label={isCarousel ? `${index + 1} of ${count}` : undefined}
                aria-hidden={isCarousel ? !isActive : undefined}
                className={cn(
                  "col-start-1 row-start-1 grid grid-cols-1 items-center gap-8 transition-all duration-300 ease-out lg:grid-cols-12 lg:gap-12",
                  isActive
                    ? "pointer-events-auto visible translate-y-0 opacity-100"
                    : "pointer-events-none invisible translate-y-2 opacity-0",
                  prefersReducedMotion && "transition-none translate-y-0",
                )}
              >
                {/* Text column (left on desktop, below image on mobile per 1.31) */}
                <div className="order-2 lg:order-1 lg:col-span-6">
                  {eyebrow ? (
                    <div className="flex items-center gap-3">
                      <span
                        className="hidden h-px w-8 bg-gold-text lg:block"
                        aria-hidden="true"
                      />
                      <Eyebrow>{eyebrow}</Eyebrow>
                    </div>
                  ) : null}

                  {headline ? (
                    <HeadingTag className="mt-4 font-display text-[44px] font-medium leading-[0.96] tracking-[-0.025em] text-ink sm:text-[64px] lg:mt-5 lg:text-[78px]">
                      {renderHeadlineWithAccent(headline, slide.accent_word)}
                    </HeadingTag>
                  ) : null}

                  {description ? (
                    <p className="mt-5 max-w-[450px] font-body text-[16px] leading-[1.65] text-muted sm:text-[17px]">
                      {description}
                    </p>
                  ) : null}

                  {/* Max 2 text buttons + optional WhatsApp icon button (real links/buttons) */}
                  <div className="mt-7 flex flex-wrap items-center gap-3">
                    {primaryLabel ? (
                      <Link
                        href={primaryLink}
                        tabIndex={isActive ? undefined : -1}
                        onClick={() => {
                          void trackMarketingEvent("hero_cta_click", {
                            slide_id: slide.id,
                            button: "primary",
                            product_slug: slide.product_slug,
                          });
                        }}
                        className={buttonClasses({
                          variant: "primary",
                          size: "md",
                          className: "min-h-[48px] px-6 whitespace-nowrap",
                        })}
                      >
                        {primaryLabel}
                      </Link>
                    ) : null}

                    {secondaryLabel && secondaryLink ? (
                      <Link
                        href={secondaryLink}
                        tabIndex={isActive ? undefined : -1}
                        onClick={() => {
                          void trackMarketingEvent("hero_cta_click", {
                            slide_id: slide.id,
                            button: "secondary",
                            product_slug: slide.product_slug,
                          });
                        }}
                        className={buttonClasses({
                          variant: "outline",
                          size: "md",
                          className: "min-h-[48px] px-5 whitespace-nowrap",
                        })}
                      >
                        {secondaryLabel}
                      </Link>
                    ) : null}

                    {showWhatsApp ? (
                      <a
                        href={slide.whatsapp_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        tabIndex={isActive ? undefined : -1}
                        aria-label={`Ask on WhatsApp about ${slide.product_name}`}
                        title={`Ask on WhatsApp about ${slide.product_name}`}
                        onClick={() => {
                          void trackMarketingEvent("hero_cta_click", {
                            slide_id: slide.id,
                            button: "whatsapp",
                            product_slug: slide.product_slug,
                          });
                        }}
                        className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-[2px] border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                      >
                        <MessageCircle className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                      </a>
                    ) : null}
                  </div>
                </div>

                {/* Image card column (right on desktop, first on mobile per 1.31) */}
                <div className="order-1 lg:order-2 lg:col-span-6">
                  <div className="relative">
                    <div className="relative overflow-hidden rounded-[2px] border border-rule/80 bg-ink sm:aspect-[4/5] sm:bg-placeholder">
                      <div className="relative aspect-[4/5] w-full overflow-hidden bg-placeholder sm:absolute sm:inset-0 sm:h-full">
                        <MediaImage
                          objectKey={slide.media.object_key}
                          alt={slide.media.alt_text}
                          variant="main"
                          fill
                          priority={index === 0}
                          fetchPriority={index === 0 ? "high" : undefined}
                          blurDataURL={slide.media.blur_data_url ?? undefined}
                          sizes="(max-width: 640px) calc(100vw - 40px), (max-width: 1024px) 92vw, 50vw"
                          className="object-cover"
                        />
                      </div>

                      {/* Bottom scrim bar (solid below image on mobile, gradient overlay on desktop) */}
                      <div className="relative bg-ink p-4 sm:absolute sm:inset-x-0 sm:bottom-0 sm:bg-transparent sm:bg-gradient-to-t sm:from-ink sm:via-ink/85 sm:to-transparent sm:p-5 sm:pt-20">
                        {pickerOpen ? (
                          <div className="mb-3 rounded-[2px] border border-dark-rule bg-ink p-3 text-ivory shadow-lg">
                            <div className="mb-2 flex items-center justify-between gap-2">
                              <p className="font-body text-[12px] font-medium uppercase tracking-[0.08em] text-gold-light">
                                Choose size to add
                              </p>
                              <button
                                type="button"
                                tabIndex={isActive ? undefined : -1}
                                onClick={() => setPickerSlideId(null)}
                                aria-label={`Close size picker for ${slide.product_name}`}
                                className="flex h-11 w-11 items-center justify-center rounded-[2px] text-ivory hover:bg-ink-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                              >
                                <X className="h-4 w-4" aria-hidden="true" />
                              </button>
                            </div>
                            <div className="grid grid-cols-2 gap-2">
                              {slide.variants.map((variant) => (
                                <button
                                  key={variant.id}
                                  type="button"
                                  disabled={addingVariantId === variant.id}
                                  tabIndex={isActive ? undefined : -1}
                                  onClick={() => void handleQuickAdd(slide, variant)}
                                  className="flex min-h-[44px] items-center justify-between gap-2 rounded-[2px] border border-dark-rule bg-ivory px-3 font-body text-[13px] font-medium text-ink transition-colors hover:border-gold hover:bg-linen disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                                >
                                  <span className="whitespace-nowrap">
                                    {variant.size_label}
                                  </span>
                                  <span className="whitespace-nowrap text-[12px] text-muted">
                                    {addingVariantId === variant.id
                                      ? "Adding..."
                                      : formatInrFromPaise(variant.price_paise)}
                                  </span>
                                </button>
                              ))}
                            </div>
                          </div>
                        ) : null}

                        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
                          <div className="w-full min-w-0 sm:w-auto sm:flex-1">
                            {caption ? (
                              <p className="truncate font-display text-[22px] font-medium leading-[1.1] text-ivory sm:text-[26px]">
                                {caption}
                              </p>
                            ) : null}
                            <p className="mt-0.5 font-body text-[13px] font-medium text-gold-light">
                              From {formatInrFromPaise(slide.price_paise)}
                            </p>
                          </div>

                          <div className="flex flex-wrap items-center gap-2">
                            {showQuickAdd ? (
                              <button
                                type="button"
                                tabIndex={isActive ? undefined : -1}
                                aria-expanded={pickerOpen}
                                aria-label={`Quick add ${slide.product_name} to bag`}
                                onClick={() => {
                                  setFeedback(null);
                                  setPickerSlideId((prev) =>
                                    prev === slide.id ? null : slide.id,
                                  );
                                }}
                                className="inline-flex min-h-[44px] items-center justify-center gap-1.5 whitespace-nowrap rounded-[2px] border border-gold bg-gold px-4 font-body text-[13.5px] font-medium text-ink transition-colors hover:border-gold-light hover:bg-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                              >
                                <Plus className="h-3.5 w-3.5 shrink-0" strokeWidth={1.9} aria-hidden="true" />
                                <span>Quick add</span>
                              </button>
                            ) : null}
                            <Link
                              href={ROUTES.product(slide.product_slug)}
                              tabIndex={isActive ? undefined : -1}
                              aria-label={`View backdrop: ${slide.product_name}`}
                              className="inline-flex min-h-[44px] items-center gap-1 whitespace-nowrap rounded-[2px] border border-ivory/60 bg-ink/80 px-3.5 font-body text-[13px] font-medium text-ivory transition-colors hover:border-ivory hover:bg-ivory hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                            >
                              <span>View backdrop</span>
                              <ArrowRight className="h-3.5 w-3.5 shrink-0" strokeWidth={1.8} aria-hidden="true" />
                            </Link>
                          </div>
                        </div>

                        {slideFeedback ? (
                          <div
                            role="status"
                            className={cn(
                              "mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-[2px] px-3 py-2 font-body text-[12.5px]",
                              slideFeedback.tone === "ok"
                                ? "bg-ivory text-ink"
                                : "bg-error text-ivory",
                            )}
                          >
                            <span className="inline-flex items-center gap-1.5">
                              {slideFeedback.tone === "ok" ? (
                                <Check className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                              ) : null}
                              {slideFeedback.message}
                            </span>
                            {slideFeedback.tone === "ok" ? (
                              <Link
                                href={ROUTES.cart}
                                tabIndex={isActive ? undefined : -1}
                                className="font-medium underline underline-offset-4 hover:text-gold-text"
                              >
                                View bag
                              </Link>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    </div>

                    {/* Preserved starting price tag (desktop) */}
                    <div className="pointer-events-none absolute top-6 -left-3 hidden rounded-[2px] border border-rule bg-ivory px-5 py-4 shadow-sm lg:block">
                      <p className="font-display text-[30px] font-medium leading-none text-ink">
                        {startingPriceLabel}
                      </p>
                      <p className="mt-1 font-body text-[12px] text-muted">
                        Starting price per backdrop
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Controls row: Prev/Next arrows + Occasion chip tabs + Dots + optional Pause/Play */}
        {isCarousel ? (
          <div className="mt-6 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div
              role="tablist"
              aria-label="Featured backdrop slides"
              className="flex flex-wrap items-center gap-2"
            >
              {effectiveSlides.map((slide, index) => {
                const isActive = index === safeIndex;
                return (
                  <button
                    key={slide.id}
                    id={`hero-tab-${index}`}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    aria-controls={`hero-slide-${index}`}
                    onClick={() => {
                      goToSlide(index);
                      void trackMarketingEvent("hero_chip_click", {
                        slide_id: slide.id,
                        slide_index: index,
                      });
                    }}
                    className={cn(
                      "inline-flex min-h-[44px] items-center rounded-full border px-4 font-body text-[12.5px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                      isActive
                        ? "border-ink bg-ink text-ivory hover:bg-ink-hover"
                        : "border-rule bg-ivory text-ink hover:border-ink",
                    )}
                  >
                    {slide.occasion_label}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => goToSlide(safeIndex - 1)}
                aria-label="Previous featured backdrop"
                className="flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
              >
                <ChevronLeft className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
              </button>

              <div className="flex items-center">
                {effectiveSlides.map((slide, index) => {
                  const isActive = index === safeIndex;
                  return (
                    <button
                      key={`dot-${slide.id}`}
                      type="button"
                      onClick={() => goToSlide(index)}
                      aria-label={`Show slide ${index + 1}: ${slide.occasion_label}`}
                      aria-current={isActive ? "true" : undefined}
                      className="flex h-11 w-11 items-center justify-center rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                    >
                      <span
                        className={cn(
                          "block h-2 rounded-full transition-all",
                          isActive ? "w-6 bg-ink" : "w-2 bg-rule",
                        )}
                      />
                    </button>
                  );
                })}
              </div>

              <button
                type="button"
                onClick={() => goToSlide(safeIndex + 1)}
                aria-label="Next featured backdrop"
                className="flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
              >
                <ChevronRight className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
              </button>

              {autoAdvance ? (
                <button
                  type="button"
                  onClick={() => {
                    setLoopCompleted(false);
                    setIsPaused((prev) => !prev);
                  }}
                  aria-pressed={isPaused}
                  aria-label={isPaused ? "Play hero slideshow" : "Pause hero slideshow"}
                  className="ml-1 flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                >
                  {isPaused || loopCompleted ? (
                    <Play className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Pause className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>

      {/* Site-level trust stats OUTSIDE the slider (never change between slides per 1.31) */}
      <div className="mt-8 hidden items-center gap-10 border-t border-rule/70 pt-6 lg:flex">
        <div>
          <p className="font-display text-[30px] font-medium leading-none text-ink">
            {yearsValue} years
          </p>
          <p className="mt-1 font-body text-[13px] text-muted">printing backdrops</p>
        </div>
        <div>
          <p className="font-display text-[30px] font-medium leading-none text-ink">
            {deliveriesValue}
          </p>
          <p className="mt-1 font-body text-[13px] text-muted">deliveries made</p>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 lg:hidden">
        <div className="rounded-[2px] bg-linen px-4 py-4">
          <Icon name="fifteen-years" size={28} className="mb-2 text-ink" />
          <p className="font-display text-[26px] font-medium leading-none text-ink">
            {yearsValue} years
          </p>
          <p className="mt-1 font-body text-[12.5px] text-muted">in the business</p>
        </div>
        <div className="rounded-[2px] bg-linen px-4 py-4">
          <Icon name="delivery" size={28} className="mb-2 text-ink" />
          <p className="font-display text-[26px] font-medium leading-none text-ink">
            {deliveriesValue}
          </p>
          <p className="mt-1 font-body text-[12.5px] text-muted">deliveries made</p>
        </div>
      </div>
    </div>
  );
}
