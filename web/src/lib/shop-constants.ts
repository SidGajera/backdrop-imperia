export const PRICE_OPTIONS = [
  { key: "any", label: "Any price", min: undefined, max: undefined },
  { key: "under-1400", label: "Under \u20B91,400", min: undefined, max: 139999 },
  { key: "1400-1700", label: "\u20B91,400 to \u20B91,700", min: 140000, max: 170000 },
  { key: "above-1700", label: "Above \u20B91,700", min: 170001, max: undefined },
] as const;
