import type { ElementType, ReactNode } from "react";
import { cn } from "@/lib/cn";

type EyebrowProps = {
  children: ReactNode;
  tone?: "light" | "dark";
  className?: string;
  as?: ElementType;
};

export function Eyebrow({
  children,
  tone = "light",
  className,
  as: Component = "p",
}: EyebrowProps) {
  return (
    <Component
      className={cn(
        "font-body text-[12.5px] font-medium uppercase leading-none tracking-[1.7px]",
        tone === "light" ? "text-gold-text" : "text-gold-light",
        className,
      )}
    >
      {children}
    </Component>
  );
}
