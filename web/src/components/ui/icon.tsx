import { ICON_BODIES, type IconName } from "@/icons/generated";
import { cn } from "@/lib/cn";

export type { IconName };

export type IconProps = {
  name: IconName;
  size?: number | "sm" | "md" | "lg" | "xl";
  label?: string;
  className?: string;
};

const SIZE_MAP = {
  sm: 20,
  md: 24,
  lg: 36,
  xl: 48,
} as const;

export function Icon({ name, size = "md", label, className }: IconProps) {
  const px = typeof size === "number" ? size : SIZE_MAP[size];
  const markup = ICON_BODIES[name];

  if (label) {
    return (
      <svg
        viewBox="0 0 48 48"
        width={px}
        height={px}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.75}
        strokeLinecap="round"
        strokeLinejoin="round"
        role="img"
        aria-label={label}
        className={cn("inline-block shrink-0 align-middle", className)}
        dangerouslySetInnerHTML={{ __html: markup }}
      />
    );
  }

  return (
    <svg
      viewBox="0 0 48 48"
      width={px}
      height={px}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className={cn("inline-block shrink-0 align-middle", className)}
      dangerouslySetInnerHTML={{ __html: markup }}
    />
  );
}
