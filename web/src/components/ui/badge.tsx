import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type BadgeVariant = "gold" | "ink" | "ivory" | "outline";

type BadgeProps = {
  children: ReactNode;
  variant?: BadgeVariant;
  className?: string;
};

const variantClasses: Record<BadgeVariant, string> = {
  gold: "bg-gold text-ink",
  ink: "bg-ink text-ivory",
  ivory: "bg-ivory text-ink border border-rule",
  outline: "bg-transparent text-ink border border-ink",
};

export function Badge({
  children,
  variant = "ivory",
  className,
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-[2px] px-2.5 py-1 font-body text-[11px] font-semibold uppercase leading-none tracking-[1.3px]",
        variantClasses[variant],
        className,
      )}
    >
      {children}
    </span>
  );
}
