import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export type ButtonVariant = "primary" | "outline" | "gold" | "ghost";
export type ButtonSize = "compact" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-ink text-ivory border border-ink hover:bg-ink-hover hover:border-ink-hover",
  outline:
    "bg-transparent text-ink border border-ink hover:bg-ink hover:text-ivory",
  gold: "bg-gold text-ink border border-gold hover:bg-gold-light hover:border-gold-light",
  ghost:
    "bg-transparent text-ink border border-transparent hover:bg-linen",
};

const sizeClasses: Record<ButtonSize, string> = {
  compact: "min-h-[44px] px-5 text-[14px]",
  md: "min-h-[52px] px-7 text-[15px]",
  lg: "min-h-[62px] px-9 text-[16px]",
};

export function buttonClasses({
  variant = "primary",
  size = "md",
  fullWidth = false,
  className,
}: {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  className?: string;
} = {}): string {
  return cn(
    "inline-flex items-center justify-center gap-2 rounded-[2px] font-body font-medium leading-none tracking-[0.01em] whitespace-nowrap transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text disabled:cursor-not-allowed disabled:opacity-50",
    variantClasses[variant],
    sizeClasses[size],
    fullWidth && "w-full",
    className,
  );
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    {
      variant = "primary",
      size = "md",
      fullWidth = false,
      type = "button",
      className,
      ...props
    },
    ref,
  ) {
    return (
      <button
        ref={ref}
        type={type}
        className={buttonClasses({ variant, size, fullWidth, className })}
        {...props}
      />
    );
  },
);
