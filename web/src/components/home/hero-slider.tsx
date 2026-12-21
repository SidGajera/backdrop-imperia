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
import { ROUTES } from "@/lib/routes";

type HeroSliderProps = {
  slides: HeroSlidePublic[];
  enabled: boolean;
  autoAdvance: boolean;
  intervalMs: number;
  startingPriceLabel: string;
};

export function HeroSlider({
  slides,
  enabled,
  autoAdvance,
  intervalMs,
  startingPriceLabel,
}: HeroSliderProps) {
  const effectiveSlides = enabled ? slides : slides.slice(0, 1);
  const count = effectiveSlides.length;
  const isCarousel = enabled && count > 1;

  const trackRef = useRef<HTMLDivElement | null>(null);
  const regionRef = useRef<HTMLDivElement | null>(null);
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

  // Preload only the next slide image on idle after mount
  useEffect(() => {
    if (!isCarousel || typeof window === "undefined") return;
    const nextSlide = effectiveSlides[(safeIndex + 1) % count];
    if (!nextSlide?.media.object_key) return;
    const preload = () => {
      const img = new window.Image();
      img.src = getMediaVariantUrl(nextSlide.media.object_key, "main");
    };
    const timer = window.setTimeout(preload, 1200);
    return () => window.clearTimeout(timer);
  }, [count, effectiveSlides, isCarousel, safeIndex]);

  const scrollToSlide = useCallback(
    (index: number, focusChip = false) => {
      if (count === 0) return;
      const wrapped = ((index % count) + count) % count;
      setActiveIndex(wrapped);
      setPickerSlideId(null);
      const track = trackRef.current;
      if (track) {
        const behavior: ScrollBehavior = prefersReducedMotion ? "auto" : "smooth";
        track.scrollTo({ left: wrapped * track.clientWidth, behavior });
      }
      if (focusChip && regionRef.current) {
        const tab = regionRef.current.querySelector<HTMLButtonElement>(
          `#hero-tab-${wrapped}`,
        );
        tab?.focus();
      }
    },
    [count, prefersReducedMotion],
  );

  // Sync activeIndex when user swipes/scrolls manually
  const handleScroll = useCallback(() => {
    const track = trackRef.current;
    if (!track || track.clientWidth <= 0) return;
    const idx = Math.round(track.scrollLeft / track.clientWidth);
    if (idx !== safeIndex && idx >= 0 && idx < count) {
      setActiveIndex(idx);
      setPickerSlideId(null);
    }
  }, [count, safeIndex]);

  const shouldAutoAdvance =
    isCarousel &&
    autoAdvance &&
    !isPaused &&
    !loopCompleted &&
    !isHovering &&
    !hasFocusWithin &&
    !prefersReducedMotion &&
    pickerSlideId === null;

  // Auto-advance (OFF by default; stops after one full loop per 1.30)
  useEffect(() => {
    if (!shouldAutoAdvance) return;
    const timer = window.setInterval(() => {
      if (safeIndex + 1 >= count) {
        setLoopCompleted(true);
        return;
      }
      scrollToSlide(safeIndex + 1);
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [count, intervalMs, safeIndex, scrollToSlide, shouldAutoAdvance]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (!isCarousel) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      scrollToSlide(safeIndex + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      scrollToSlide(safeIndex - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      scrollToSlide(0);
    } else if (event.key === "End") {
      event.preventDefault();
      scrollToSlide(count - 1);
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
    return (
      <div className="relative aspect-[4/5] w-full overflow-hidden rounded-[2px] border border-rule/80 bg-placeholder flex items-center justify-center p-6 text-center">
        <span className="font-body text-[13px] uppercase tracking-[1.4px] text-[#3D4841]">
          Featured backdrops load from the catalog
        </span>
      </div>
    );
  }

  return (
    <div
      ref={regionRef}
      role={isCarousel ? "region" : undefined}
      aria-roledescription={isCarousel ? "carousel" : undefined}
      aria-label={isCarousel ? "Featured backdrops" : undefined}
      onKeyDown={handleKeyDown}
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
      <div className="relative">
        {/* Scroll-snap track */}
        <div
          ref={trackRef}
          onScroll={handleScroll}
          aria-live={shouldAutoAdvance ? "off" : "polite"}
          aria-atomic="false"
          className="flex snap-x snap-mandatory overflow-x-auto rounded-[2px] border border-rule/80 bg-placeholder [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {effectiveSlides.map((slide, index) => {
            const isActive = index === safeIndex;
            const showQuickAdd =
              slide.cta_set === "full" && slide.variants.length > 0;
            const showWhatsApp =
              slide.cta_set === "full" || slide.cta_set === "view_whatsapp";
            const pickerOpen = pickerSlideId === slide.id;
            const slideFeedback =
              feedback && feedback.slideId === slide.id ? feedback : null;

            return (
              <div
                key={slide.id}
                id={`hero-slide-${index}`}
                role={isCarousel ? "group" : undefined}
                aria-roledescription={isCarousel ? "slide" : undefined}
                aria-label={isCarousel ? `${index + 1} of ${count}` : undefined}
                aria-hidden={isCarousel ? !isActive : undefined}
                className="relative w-full shrink-0 snap-start overflow-hidden bg-ink sm:aspect-[4/5] sm:bg-placeholder"
              >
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

                {/* Solid dark panel on mobile (never covers subject); gradient scrim on desktop (>= 4.5:1) */}
                <div className="relative bg-ink p-4 sm:absolute sm:inset-x-0 sm:bottom-0 sm:bg-transparent sm:bg-gradient-to-t sm:from-ink sm:via-ink/90 sm:to-transparent sm:p-5 sm:pt-24">
                  {/* Inline Quick Add size picker drawer */}
                  {pickerOpen ? (
                    <div className="mb-3 rounded-[2px] border border-dark-rule bg-ink p-3 text-ivory shadow-lg">
                      <div className="mb-2 flex items-center justify-between gap-2">
                        <p className="font-body text-[12px] font-medium uppercase tracking-[0.08em] text-gold-light">
                          Choose size to add
                        </p>
                        <button
                          type="button"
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
                            <span className="whitespace-nowrap">{variant.size_label}</span>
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

                  {/* Slide title + live price */}
                  <div className="flex items-end justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-display text-[26px] font-medium leading-[1.05] text-ivory sm:text-[32px]">
                        {slide.title}
                      </p>
                      <p className="mt-1 font-body text-[13px] font-medium text-gold-light">
                        From {formatInrFromPaise(slide.price_paise)}
                      </p>
                    </div>
                  </div>

                  {/* Action buttons inside every slide (single line, >= 44px) */}
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Link
                      href={ROUTES.product(slide.product_slug)}
                      tabIndex={isActive ? undefined : -1}
                      aria-label={`View backdrop: ${slide.product_name}`}
                      onClick={() => {
                        void trackMarketingEvent("hero_cta_click", {
                          slide_id: slide.id,
                          button: "view_backdrop",
                          product_slug: slide.product_slug,
                        });
                      }}
                      className="inline-flex min-h-[44px] items-center justify-center gap-1.5 whitespace-nowrap rounded-[2px] border border-gold bg-gold px-4 font-body text-[13.5px] font-medium text-ink transition-colors hover:border-gold-light hover:bg-gold-light focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                    >
                      <span>View backdrop</span>
                      <ArrowRight className="h-3.5 w-3.5 shrink-0" strokeWidth={1.8} aria-hidden="true" />
                    </Link>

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
                        className="inline-flex min-h-[44px] items-center justify-center gap-1.5 whitespace-nowrap rounded-[2px] border border-ivory/70 bg-ink/80 px-4 font-body text-[13.5px] font-medium text-ivory transition-colors hover:border-ivory hover:bg-ivory hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                      >
                        <Plus className="h-3.5 w-3.5 shrink-0" strokeWidth={1.8} aria-hidden="true" />
                        <span>Quick add</span>
                      </button>
                    ) : null}

                    {showWhatsApp ? (
                      <a
                        href={slide.whatsapp_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        tabIndex={isActive ? undefined : -1}
                        aria-label={`Ask on WhatsApp about ${slide.product_name}`}
                        onClick={() => {
                          void trackMarketingEvent("hero_cta_click", {
                            slide_id: slide.id,
                            button: "whatsapp",
                            product_slug: slide.product_slug,
                          });
                        }}
                        className="inline-flex min-h-[44px] items-center justify-center gap-1.5 whitespace-nowrap rounded-[2px] border border-dark-rule bg-ink/90 px-4 font-body text-[13.5px] font-medium text-ivory transition-colors hover:border-ivory hover:bg-ink-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-light"
                      >
                        <MessageCircle className="h-3.5 w-3.5 shrink-0" strokeWidth={1.8} aria-hidden="true" />
                        <span>Ask on WhatsApp</span>
                      </a>
                    ) : null}
                  </div>

                  {/* Confirmation / error feedback */}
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
                          className="font-medium underline underline-offset-4 hover:text-gold-text"
                        >
                          View bag
                        </Link>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </div>
            );
          })}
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

        {/* Prev / Next buttons (hidden when single slide or disabled) */}
        {isCarousel ? (
          <>
            <button
              type="button"
              onClick={() => scrollToSlide(safeIndex - 1)}
              aria-label="Previous featured backdrop"
              className="absolute left-3 top-[38%] z-10 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-rule bg-ivory/95 text-ink shadow-sm transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
            >
              <ChevronLeft className="h-5 w-5" strokeWidth={1.8} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => scrollToSlide(safeIndex + 1)}
              aria-label="Next featured backdrop"
              className="absolute right-3 top-[38%] z-10 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-rule bg-ivory/95 text-ink shadow-sm transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
            >
              <ChevronRight className="h-5 w-5" strokeWidth={1.8} aria-hidden="true" />
            </button>
          </>
        ) : null}
      </div>

      {/* Chips as tabs + dot indicators + optional pause/play (hidden for single slide) */}
      {isCarousel ? (
        <div className="mt-4 flex flex-col gap-3">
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
                    scrollToSlide(index);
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
            {effectiveSlides.map((slide, index) => {
              const isActive = index === safeIndex;
              return (
                <button
                  key={`dot-${slide.id}`}
                  type="button"
                  onClick={() => scrollToSlide(index)}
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

            {autoAdvance ? (
              <button
                type="button"
                onClick={() => {
                  setLoopCompleted(false);
                  setIsPaused((prev) => !prev);
                }}
                aria-pressed={isPaused}
                aria-label={
                  isPaused
                    ? "Play hero slideshow"
                    : "Pause hero slideshow"
                }
                className="ml-auto flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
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
  );
}
