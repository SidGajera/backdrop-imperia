export type GuideArticle = {
  slug: string;
  title: string;
  description: string;
  publishedAt: string;
  readingMinutes: number;
  sections: Array<{ heading: string; paragraphs: string[] }>;
};

export const GUIDES: GuideArticle[] = [
  {
    slug: "how-to-choose-backdrop-size",
    title: "How to choose the right photography backdrop size",
    description:
      "A practical guide to matching 5 x 7, 6 x 8, 8 x 8 and 8 x 10 ft backdrops to newborn, birthday and maternity shoots.",
    publishedAt: "2026-12-01",
    readingMinutes: 3,
    sections: [
      {
        heading: "Start with who is inside the frame",
        paragraphs: [
          "A 5 x 7 ft backdrop works comfortably for newborn baskets, seated babies and tight upper-body portraits where the camera stays close.",
          "For first-birthday cake smashes and standing toddlers, 6 x 8 ft or 8 x 8 ft leaves extra room on both sides so edges stay out of the crop when subjects move.",
        ],
      },
      {
        heading: "Leave floor sweep for full-length portraits",
        paragraphs: [
          "Maternity gowns and family frames look seamless when the fabric curves from the wall onto the floor. Choose 8 x 10 ft when you want a gentle sweep under standing subjects.",
          "If your studio wall is wider or taller than standard sizes, send the exact measurements on the Custom size page before paying.",
        ],
      },
    ],
  },
  {
    slug: "matte-washable-fabric-care",
    title: "Caring for matte washable photography backdrops",
    description:
      "How to wash, dry, store and remove creases from washable fabric backdrops without introducing shine or fading.",
    publishedAt: "2026-12-05",
    readingMinutes: 3,
    sections: [
      {
        heading: "Keep studio lighting soft and glare-free",
        paragraphs: [
          "Unlike glossy vinyl, matte fabric absorbs harsh highlights from strobes and continuous LEDs so skin tones stay natural.",
          "After cake smashes or messy baby sessions, blot spills promptly before washing gently in cold water.",
        ],
      },
      {
        heading: "Removing creases before a shoot",
        paragraphs: [
          "Hang the backdrop flat with spring clamps a short while before clients arrive, or apply gentle low steam from the reverse side.",
          "Store backdrops rolled loosely or folded inside dry cloth bags to keep colors crisp across repeat bookings.",
        ],
      },
    ],
  },
  {
    slug: "planning-a-studio-backdrop-set",
    title: "Planning a 3, 6 or 12 theme studio backdrop set",
    description:
      "How working photography studios rotate neutral, birthday and festive backdrops across the calendar without repeating sets.",
    publishedAt: "2026-12-10",
    readingMinutes: 4,
    sections: [
      {
        heading: "Balance timeless neutrals with seasonal themes",
        paragraphs: [
          "A starter 3-theme set works well with one soft newborn neutral, one playful birthday backdrop and one deep studio texture for maternity or family portraits.",
          "Studios booking weekly cake smashes often pick 6 or 12 themes in matched floor sizes so setups switch in under five minutes.",
        ],
      },
      {
        heading: "Confirm sizes once, reorder easily",
        paragraphs: [
          "Keeping a consistent width across your main stands makes clamps, lighting angles and floor boards predictable for every session.",
        ],
      },
    ],
  },
];

export function getGuideBySlug(slug: string): GuideArticle | undefined {
  return GUIDES.find((g) => g.slug === slug);
}
