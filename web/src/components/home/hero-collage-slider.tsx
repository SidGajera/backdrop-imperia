"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, ChevronLeft, ChevronRight, Pause, Play } from "lucide-react";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { MediaImage } from "@/components/ui/media-image";
import { cn } from "@/lib/cn";

export type HeroCollageImage = {
  objectKey: string;
  alt: string;
  blurDataURL?: string | null;
};

export type HeroCollageSlide = {
  id: string;
  eyebrow: string;
  headlinePrefix: string;
  headlineHighlight: string;
  description: string;
  ctaLabel: string;
  ctaHref: string;
  secondaryLabel?: string;
  secondaryHref?: string;
  note?: string;
  images: HeroCollageImage[];
};

const AUTO_ADVANCE_MS = 6500;
const SWIPE_THRESHOLD_PX = 50;

export function HeroCollageSlider({ slides }: { slides: HeroCollageSlide[] }) {
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [isHovering, setIsHovering] = useState(false);
  const [hasFocusWithin, setHasFocusWithin] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const pointerStartX = useRef<number | null>(null);
  const regionRef = useRef<HTMLElement | null>(null);

  const slideCount = slides.length;
  const safeIndex = slideCount > 0 ? activeIndex % slideCount : 0;

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const syncPreference = () => setPrefersReducedMotion(mediaQuery.matches);
    syncPreference();
    mediaQuery.addEventListener("change", syncPreference);
    return () => mediaQuery.removeEventListener("change", syncPreference);
  }, []);

  const isAutoPlaying =
    slideCount > 1 &&
    !isPaused &&
    !isHovering &&
    !hasFocusWithin &&
    !prefersReducedMotion;

  const goToSlide = useCallback(
    (index: number) => {
      if (slideCount === 0) return;
      const wrapped = ((index % slideCount) + slideCount) % slideCount;
      setActiveIndex(wrapped);
    },
    [slideCount],
  );

  const goNext = useCallback(() => {
    goToSlide(safeIndex + 1);
  }, [goToSlide, safeIndex]);

  const goPrev = useCallback(() => {
    goToSlide(safeIndex - 1);
  }, [goToSlide, safeIndex]);

  useEffect(() => {
    if (!isAutoPlaying) return;
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % slideCount);
    }, AUTO_ADVANCE_MS);
    return () => window.clearInterval(timer);
  }, [isAutoPlaying, slideCount]);

  if (slideCount === 0) {
    return null;
  }

  const handleKeyDown = (event: React.KeyboardEvent<HTMLElement>) => {
    if (slideCount <= 1) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      goNext();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      goPrev();
    }
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement | null;
    if (target?.closest("a, button")) {
      pointerStartX.current = null;
      return;
    }
    pointerStartX.current = event.clientX;
  };

  const handlePointerUp = (event: React.PointerEvent<HTMLDivElement>) => {
    if (pointerStartX.current === null || slideCount <= 1) return;
    const deltaX = event.clientX - pointerStartX.current;
    pointerStartX.current = null;
    if (Math.abs(deltaX) >= SWIPE_THRESHOLD_PX) {
      if (deltaX < 0) {
        goNext();
      } else {
        goPrev();
      }
    }
  };

  return (
    <section
      ref={regionRef}
      role="region"
      aria-roledescription="carousel"
      aria-label="Featured backdrop collections"
      onKeyDown={handleKeyDown}
      onMouseEnter={() => setIsHovering(true)}
      onMouseLeave={() => setIsHovering(false)}
      onFocusCapture={() => setHasFocusWithin(true)}
      onBlurCapture={(event) => {
        if (!regionRef.current?.contains(event.relatedTarget as Node | null)) {
          setHasFocusWithin(false);
        }
      }}
      className="relative scroll-mt-24 overflow-hidden border-y border-rule bg-linen/65 py-12 lg:py-16"
    >
      {/* Decorative soft brand circles */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 top-1/2 hidden h-[440px] w-[440px] -translate-y-1/2 rounded-full bg-gold-light/45 lg:block xl:-right-12 xl:h-[500px] xl:w-[500px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-16 left-[34%] hidden h-32 w-32 rounded-full bg-gold-light/35 lg:block"
      />

      <Container className="relative z-10">
        <div
          className="relative"
          onPointerDown={handlePointerDown}
          onPointerUp={handlePointerUp}
          onPointerCancel={() => {
            pointerStartX.current = null;
          }}
        >
          {/* Side arrow buttons on desktop */}
          {slideCount > 1 ? (
            <>
              <button
                type="button"
                onClick={goPrev}
                aria-label="Previous slide"
                className="absolute -left-3 top-1/2 z-20 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-rule bg-ivory/95 text-ink shadow-sm transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text lg:flex xl:-left-5"
              >
                <ChevronLeft className="h-5 w-5" strokeWidth={1.7} aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={goNext}
                aria-label="Next slide"
                className="absolute -right-3 top-1/2 z-20 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-rule bg-ivory/95 text-ink shadow-sm transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text lg:flex xl:-right-5"
              >
                <ChevronRight className="h-5 w-5" strokeWidth={1.7} aria-hidden="true" />
              </button>
            </>
          ) : null}

          {/* Slides stacked in one grid cell to keep height steady (no CLS) */}
          <div
            aria-live={isAutoPlaying ? "off" : "polite"}
            aria-atomic="false"
            className="grid"
          >
            {slides.map((slide, index) => {
              const isActive = index === safeIndex;
              const imgMain = slide.images[0] ?? null;
              const imgLeft = slide.images[1] ?? null;
              const imgRight = slide.images[2] ?? null;

              return (
                <div
                  key={slide.id}
                  id={`featured-slide-${slide.id}`}
                  role="group"
                  aria-roledescription="slide"
                  aria-label={`${index + 1} of ${slideCount}`}
                  aria-hidden={!isActive}
                  className={cn(
                    "col-start-1 row-start-1 grid grid-cols-1 items-center gap-10 transition-all duration-500 ease-out lg:grid-cols-12 lg:gap-10 lg:px-10",
                    isActive
                      ? "pointer-events-auto visible translate-y-0 opacity-100"
                      : "pointer-events-none invisible translate-y-2 opacity-0",
                  )}
                >
                  {/* Copy & action buttons */}
                  <div className="lg:col-span-6">
                    <div className="inline-flex items-center gap-2 rounded-full border border-rule bg-ivory px-3.5 py-1.5">
                      <span
                        className="h-2 w-2 rounded-full bg-gold"
                        aria-hidden="true"
                      />
                      <span className="font-body text-[12px] font-semibold uppercase tracking-[0.08em] text-ink">
                        {slide.eyebrow}
                      </span>
                    </div>

                    <h2 className="mt-5 font-display text-[42px] font-medium leading-[0.98] tracking-[-0.02em] text-ink sm:text-[54px] lg:text-[64px]">
                      {slide.headlinePrefix}{" "}
                      <em className="font-normal italic text-gold-text">
                        {slide.headlineHighlight}
                      </em>
                    </h2>

                    <p className="mt-5 max-w-[460px] font-body text-[16px] leading-[1.6] text-muted sm:text-[17px]">
                      {slide.description}
                    </p>

                    <div className="mt-7 flex flex-wrap items-center gap-3">
                      <Link
                        href={slide.ctaHref}
                        tabIndex={isActive ? undefined : -1}
                        className={buttonClasses({
                          variant: "gold",
                          size: "md",
                          className: "min-h-[48px] px-6",
                        })}
                      >
                        <span>{slide.ctaLabel}</span>
                        <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                      </Link>

                      {slide.secondaryLabel && slide.secondaryHref ? (
                        <Link
                          href={slide.secondaryHref}
                          tabIndex={isActive ? undefined : -1}
                          className={buttonClasses({
                            variant: "outline",
                            size: "md",
                            className: "min-h-[48px] bg-ivory/80 px-5",
                          })}
                        >
                          {slide.secondaryLabel}
                        </Link>
                      ) : null}

                      {slide.note ? (
                        <span className="font-body text-[13.5px] text-muted">
                          {slide.note}
                        </span>
                      ) : null}
                    </div>
                  </div>

                  {/* Tilted 3-photo overlapping collage */}
                  <div className="relative mx-auto flex min-h-[290px] w-full max-w-[480px] items-center justify-center sm:min-h-[360px] lg:col-span-6 lg:min-h-[390px] lg:max-w-none">
                    {/* Soft accent circle on mobile */}
                    <div
                      aria-hidden="true"
                      className="pointer-events-none absolute right-2 top-1/2 h-[240px] w-[240px] -translate-y-1/2 rounded-full bg-gold-light/55 sm:h-[300px] sm:w-[300px] lg:hidden"
                    />

                    {/* Back top-right photo */}
                    {imgRight ? (
                      <div className="absolute right-1 top-2 w-[34%] max-w-[175px] rotate-6 overflow-hidden rounded-[6px] border border-rule/60 bg-ivory p-1.5 shadow-md sm:right-2 sm:top-3 sm:p-2 lg:right-0 lg:top-2">
                        <div className="relative aspect-square w-full overflow-hidden rounded-[3px] bg-placeholder">
                          <MediaImage
                            objectKey={imgRight.objectKey}
                            alt={imgRight.alt}
                            variant="thumb"
                            fill
                            blurDataURL={imgRight.blurDataURL ?? undefined}
                            sizes="(max-width: 640px) 32vw, 175px"
                            className="object-cover"
                          />
                        </div>
                      </div>
                    ) : null}

                    {/* Main center photo */}
                    {imgMain ? (
                      <div className="relative z-10 w-[56%] max-w-[295px] -rotate-1 overflow-hidden rounded-[6px] border border-rule/70 bg-ivory p-1.5 shadow-xl sm:p-2 lg:w-[58%] lg:max-w-[310px]">
                        <div className="relative aspect-square w-full overflow-hidden rounded-[3px] bg-placeholder">
                          <MediaImage
                            objectKey={imgMain.objectKey}
                            alt={imgMain.alt}
                            variant="main"
                            fill
                            blurDataURL={imgMain.blurDataURL ?? undefined}
                            sizes="(max-width: 640px) 54vw, 310px"
                            className="object-cover"
                          />
                        </div>
                      </div>
                    ) : null}

                    {/* Front bottom-left photo */}
                    {imgLeft ? (
                      <div className="absolute bottom-2 left-1 z-20 w-[36%] max-w-[185px] -rotate-6 overflow-hidden rounded-[6px] border border-rule/60 bg-ivory p-1.5 shadow-lg sm:bottom-3 sm:left-2 sm:p-2 lg:bottom-2 lg:left-2">
                        <div className="relative aspect-square w-full overflow-hidden rounded-[3px] bg-placeholder">
                          <MediaImage
                            objectKey={imgLeft.objectKey}
                            alt={imgLeft.alt}
                            variant="thumb"
                            fill
                            blurDataURL={imgLeft.blurDataURL ?? undefined}
                            sizes="(max-width: 640px) 34vw, 185px"
                            className="object-cover"
                          />
                        </div>
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Bottom controls bar: mobile prev/next + accessible dots + pause/play */}
          {slideCount > 1 ? (
            <div className="mt-8 flex items-center justify-center gap-1 sm:gap-2">
              <button
                type="button"
                onClick={goPrev}
                aria-label="Previous slide"
                className="flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text lg:hidden"
              >
                <ChevronLeft className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
              </button>

              <div className="flex items-center" role="group" aria-label="Choose a slide">
                {slides.map((slide, index) => {
                  const isActive = index === safeIndex;
                  return (
                    <button
                      key={slide.id}
                      type="button"
                      onClick={() => goToSlide(index)}
                      aria-label={`Go to slide ${index + 1}: ${slide.eyebrow}`}
                      aria-current={isActive ? "true" : undefined}
                      className="flex h-11 w-11 items-center justify-center rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                    >
                      <span
                        className={cn(
                          "block h-2.5 rounded-full transition-all duration-300",
                          isActive
                            ? "w-7 bg-gold-text"
                            : "w-2.5 bg-rule hover:bg-muted",
                        )}
                      />
                    </button>
                  );
                })}
              </div>

              <button
                type="button"
                onClick={() => setIsPaused((prev) => !prev)}
                aria-pressed={isPaused}
                aria-label={isPaused ? "Play slideshow" : "Pause slideshow"}
                className="flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
              >
                {isPaused ? (
                  <Play className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
                ) : (
                  <Pause className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
                )}
              </button>

              <button
                type="button"
                onClick={goNext}
                aria-label="Next slide"
                className="flex h-11 w-11 items-center justify-center rounded-full border border-rule bg-ivory text-ink transition-colors hover:border-ink hover:bg-ink hover:text-ivory focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text lg:hidden"
              >
                <ChevronRight className="h-4 w-4" strokeWidth={1.8} aria-hidden="true" />
              </button>
            </div>
          ) : null}
        </div>
      </Container>
    </section>
  );
}
