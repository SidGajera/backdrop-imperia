import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Container } from "@/components/ui/container";
import { Icon } from "@/components/ui/icon";
import { ICON_NAMES, ICON_STATS, type IconName } from "@/icons/generated";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Icon Preview (Dev Only)",
  robots: { index: false, follow: false },
};

const GROUPS: Array<{ title: string; names: IconName[] }> = [
  {
    title: "Occasions and styles",
    names: [
      "newborn",
      "birthday",
      "maternity",
      "festival",
      "christmas",
      "janmashtami",
      "boho",
      "luxury",
      "balloon",
      "wings",
      "curtain",
      "vintage",
      "texture",
      "kids",
    ],
  },
  {
    title: "Trust and service",
    names: [
      "delivery",
      "washable-fabric",
      "studio-sets",
      "custom-size",
      "secure-payment",
      "easy-returns",
      "whatsapp-support",
      "fifteen-years",
      "quality-check",
    ],
  },
  {
    title: "Process steps",
    names: ["step-choose", "step-size", "step-delivered"],
  },
  {
    title: "Empty states",
    names: ["empty-results", "empty-bag", "empty-orders"],
  },
];

const SIZES = [16, 24, 48, 96] as const;

export default function DevIconsPage() {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <section className="py-12">
      <Container>
        <p className="font-body text-[12px] font-semibold uppercase tracking-[1.5px] text-gold-text">
          Development preview only
        </p>
        <h1 className="mt-2 font-display text-[48px] font-medium leading-none text-ink">
          Crafted icon system
        </h1>
        <p className="mt-3 font-body text-[15px] text-muted">
          {ICON_STATS.count} duotone SVGs on a 48 px grid (1.75px stroke). Sprite size:{" "}
          {(ICON_STATS.rawBytes / 1024).toFixed(2)} KB raw,{" "}
          {(ICON_STATS.gzipBytes / 1024).toFixed(2)} KB gzip (budget 40 KB gzip).
          All {ICON_NAMES.length} icons verified with zero fixed colors and zero external references.
        </p>

        <div className="mt-10 space-y-12">
          {GROUPS.map((group) => (
            <div key={group.title}>
              <h2 className="border-b border-rule pb-2 font-display text-[30px] font-medium text-ink">
                {group.title}
              </h2>
              <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
                {group.names.map((name) => (
                  <div
                    key={name}
                    className="overflow-hidden rounded-[2px] border border-rule bg-ivory"
                  >
                    <div className="flex items-center justify-between border-b border-rule bg-linen px-4 py-2">
                      <span className="font-body text-[13px] font-semibold text-ink">
                        {name}
                      </span>
                      <span className="font-body text-[12px] text-muted">
                        16 / 24 / 48 / 96 px
                      </span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2">
                      <div className="flex items-end justify-around bg-ivory px-4 py-5 text-ink">
                        {SIZES.map((sz) => (
                          <div key={`light-${sz}`} className="flex flex-col items-center gap-1">
                            <Icon name={name} size={sz} />
                            <span className="font-body text-[10px] text-muted">{sz}</span>
                          </div>
                        ))}
                      </div>
                      <div
                        data-icon-surface="dark"
                        className="flex items-end justify-around bg-ink px-4 py-5 text-ivory"
                      >
                        {SIZES.map((sz) => (
                          <div key={`dark-${sz}`} className="flex flex-col items-center gap-1">
                            <Icon name={name} size={sz} />
                            <span className="font-body text-[10px] text-ivory/70">{sz}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
