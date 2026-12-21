import type { ReactNode } from "react";

export function renderHeadlineWithAccent(
  headline: string,
  accentWord?: string | null,
): ReactNode {
  const accent = (accentWord ?? "").trim();
  if (!accent) return headline;
  const escaped = accent.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`(^|[^\\w])(${escaped})(?=$|[^\\w])`, "i").exec(headline);
  if (!match) return headline;
  const start = match.index + (match[1]?.length ?? 0);
  const end = start + (match[2]?.length ?? 0);
  return (
    <>
      {headline.slice(0, start)}
      <em className="font-normal italic text-gold-text">{headline.slice(start, end)}</em>
      {headline.slice(end)}
    </>
  );
}
