"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Icon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/cn";
import { buildWhatsAppUrl } from "@/lib/site-config";

type ShootTypeId = "newborn" | "birthday" | "maternity" | "festival" | "studio";

type ShootTypeOption = {
  id: ShootTypeId;
  label: string;
  collectionHref: string;
  tip: string;
  recommendedFloor: boolean;
};

const DEFAULT_SHOOT_TYPE: ShootTypeOption = {
  id: "newborn",
  label: "Newborn & sitter",
  collectionHref: "/collections/newborn",
  tip: "Lower floor angles keep baby safely framed inside a softer scene.",
  recommendedFloor: true,
};

const SHOOT_TYPES: ShootTypeOption[] = [
  DEFAULT_SHOOT_TYPE,
  {
    id: "birthday",
    label: "Birthday & cake smash",
    collectionHref: "/collections/birthday",
    tip: "Allow extra width beside props, balloons and cake stands.",
    recommendedFloor: true,
  },
  {
    id: "maternity",
    label: "Maternity portraits",
    collectionHref: "/collections/maternity",
    tip: "Taller drops give full standing framing with flowing dresses.",
    recommendedFloor: true,
  },
  {
    id: "festival",
    label: "Festival & family",
    collectionHref: "/collections/festival",
    tip: "Wider drops keep groups of 3 to 5 people comfortably inside the frame.",
    recommendedFloor: false,
  },
  {
    id: "studio",
    label: "Portrait & studio wall",
    collectionHref: "/shop",
    tip: "Match the full visible wall so you can shoot wide without cropping.",
    recommendedFloor: false,
  },
];

type SizeRecommendation = {
  sizeLabel: string;
  title: string;
  reason: string;
  shopQuerySize?: string;
  needsCustom: boolean;
};

function recommendSize(
  shootType: ShootTypeId,
  widthFt: number,
  heightFt: number,
  includeFloorSweep: boolean,
): SizeRecommendation {
  const effectiveHeight = includeFloorSweep ? heightFt + 2 : heightFt;
  if (widthFt <= 5 && effectiveHeight <= 7 && !includeFloorSweep && shootType === "newborn") {
    return {
      sizeLabel: "5 x 7 ft",
      title: "5 x 7 ft fits neatly",
      reason:
        "Works cleanly for tight newborn setups, beanbag poses and seated cake smash portraits in compact rooms.",
      shopQuerySize: "5x7",
      needsCustom: false,
    };
  }
  if (widthFt <= 5 && effectiveHeight <= 7) {
    return {
      sizeLabel: "5 x 7 ft",
      title: "5 x 7 ft standard drop",
      reason:
        "Compact width and height fit smaller studio walls and solo or seated shoots without trimming fabric.",
      shopQuerySize: "5x7",
      needsCustom: false,
    };
  }
  if (widthFt <= 6 && effectiveHeight <= 8) {
    return {
      sizeLabel: "6 x 8 ft",
      title: "6 x 8 ft balanced drop",
      reason:
        "Gives breathing room around props and toddlers while staying easy to hang on standard portable stands.",
      shopQuerySize: "6x8",
      needsCustom: false,
    };
  }
  if (widthFt <= 8 && effectiveHeight <= 8) {
    return {
      sizeLabel: "8 x 8 ft",
      title: "8 x 8 ft square studio drop",
      reason:
        "Strong choice for standing maternity, birthday props and family groups up to three people.",
      shopQuerySize: "8x8",
      needsCustom: false,
    };
  }
  if (widthFt <= 8 && effectiveHeight <= 10) {
    return {
      sizeLabel: "8 x 10 ft",
      title: "8 x 10 ft full wall + sweep",
      reason:
        includeFloorSweep
          ? "Covers the wall and curves gently onto the floor so standing shoes and props stay inside the scene."
          : "Tall framing for full-length portraits, draped gowns and wide group shots.",
      shopQuerySize: "8x10",
      needsCustom: false,
    };
  }
  return {
    sizeLabel: `${Math.ceil(widthFt)} x ${Math.ceil(effectiveHeight)} ft (custom)`,
    title: "Custom wall size recommended",
    reason:
      "Your planned wall or floor sweep exceeds our largest ready size (8 x 10 ft). Share your exact measurements and we will print it to fit.",
    needsCustom: true,
  };
}

export function ShootPlanner() {
  const [shootType, setShootType] = useState<ShootTypeId>("birthday");
  const [widthInput, setWidthInput] = useState("6");
  const [heightInput, setHeightInput] = useState("7");
  const [floorSweep, setFloorSweep] = useState(true);

  const widthFt = Math.max(3, Math.min(24, Number(widthInput) || 6));
  const heightFt = Math.max(4, Math.min(18, Number(heightInput) || 7));

  const selectedOption: ShootTypeOption =
    SHOOT_TYPES.find((s) => s.id === shootType) ?? DEFAULT_SHOOT_TYPE;

  const rec = useMemo(
    () => recommendSize(shootType, widthFt, heightFt, floorSweep),
    [shootType, widthFt, heightFt, floorSweep],
  );

  const whatsappUrl = buildWhatsAppUrl(
    `Hello Backdrop Imperia, I used the Shoot Planner for a ${selectedOption.label} shoot. Wall: ${widthFt} ft wide x ${heightFt} ft tall, floor sweep: ${floorSweep ? "yes" : "no"}. Suggested size: ${rec.sizeLabel}.`,
  );

  return (
    <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
      <div className="space-y-8 lg:col-span-7">
        <fieldset>
          <legend className="font-body text-[13px] font-semibold uppercase tracking-[1.2px] text-ink">
            1. What are you shooting?
          </legend>
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {SHOOT_TYPES.map((item) => {
              const active = item.id === shootType;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setShootType(item.id);
                    setFloorSweep(item.recommendedFloor);
                  }}
                  className={cn(
                    "min-h-[56px] rounded-[2px] border px-4 py-3 text-left font-body text-[14.5px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text",
                    active
                      ? "border-ink bg-ink text-ivory"
                      : "border-rule bg-ivory text-ink hover:border-ink/60 hover:bg-linen",
                  )}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
          <p className="mt-3 font-body text-[13.5px] text-muted">{selectedOption.tip}</p>
        </fieldset>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            id="planner-width"
            label="Visible wall width (feet)"
            type="number"
            inputMode="decimal"
            min={3}
            max={24}
            step="0.5"
            value={widthInput}
            onChange={(e) => setWidthInput(e.target.value)}
          />
          <Input
            id="planner-height"
            label="Ceiling or stand height (feet)"
            type="number"
            inputMode="decimal"
            min={4}
            max={18}
            step="0.5"
            value={heightInput}
            onChange={(e) => setHeightInput(e.target.value)}
          />
        </div>

        <label className="flex min-h-[48px] cursor-pointer items-start gap-3 rounded-[2px] border border-rule bg-linen/60 p-4 font-body text-[14.5px] text-ink">
          <input
            type="checkbox"
            checked={floorSweep}
            onChange={(e) => setFloorSweep(e.target.checked)}
            className="mt-1 h-4 w-4 shrink-0 accent-ink"
          />
          <span>
            Include extra length for a floor sweep (+2 ft added so fabric flows smoothly under the subject)
          </span>
        </label>
      </div>

      <aside className="lg:col-span-5">
        <div className="rounded-[2px] border border-rule bg-linen p-7">
          <Eyebrow>Suggested fit</Eyebrow>
          <p className="mt-3 font-display text-[44px] font-medium leading-none text-ink">
            {rec.sizeLabel}
          </p>
          <h2 className="mt-3 font-display text-[24px] font-medium text-ink">
            {rec.title}
          </h2>
          <p className="mt-2 font-body text-[15px] leading-[1.6] text-muted">
            {rec.reason}
          </p>

          <dl className="mt-6 space-y-2 border-t border-rule pt-4 font-body text-[13.5px]">
            <div className="flex items-center justify-between">
              <dt className="text-muted">Shoot type</dt>
              <dd className="font-medium text-ink">{selectedOption.label}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-muted">Wall size entered</dt>
              <dd className="font-medium text-ink">
                {widthFt} x {heightFt} ft
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-muted">Floor sweep</dt>
              <dd className="font-medium text-ink">{floorSweep ? "Included (+2 ft)" : "Wall only"}</dd>
            </div>
          </dl>

          <div className="mt-6 flex flex-col gap-3">
            {rec.needsCustom ? (
              <Link
                href="/custom"
                className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
              >
                Request this custom size
              </Link>
            ) : (
              <Link
                href={
                  rec.shopQuerySize
                    ? `${selectedOption.collectionHref}?size=${encodeURIComponent(rec.shopQuerySize)}`
                    : selectedOption.collectionHref
                }
                className={buttonClasses({ variant: "primary", size: "md", fullWidth: true })}
              >
                Browse {selectedOption.label.toLowerCase()} backdrops
              </Link>
            )}
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClasses({ variant: "outline", size: "md", fullWidth: true })}
            >
              Confirm this wall on WhatsApp
            </a>
          </div>

          <div className="mt-5 flex items-center gap-2 font-body text-[12.5px] text-muted">
            <Icon name="washable-fabric" size={18} className="shrink-0 text-ink" />
            <span>Every standard and custom drop is printed on washable matte fabric in Surat.</span>
          </div>
        </div>
      </aside>
    </div>
  );
}
