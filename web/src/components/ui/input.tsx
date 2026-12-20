import { forwardRef, useId, type InputHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  containerClassName?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, error, hint, id, className, containerClassName, ...props },
  ref,
) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const messageId = error || hint ? `${inputId}-message` : undefined;

  return (
    <div className={cn("flex w-full flex-col gap-1.5", containerClassName)}>
      {label ? (
        <label
          htmlFor={inputId}
          className="font-body text-[13.5px] font-medium text-ink"
        >
          {label}
        </label>
      ) : null}
      <input
        ref={ref}
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={messageId}
        className={cn(
          "min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory px-4 font-body text-[15px] text-ink placeholder:text-muted/75 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text disabled:cursor-not-allowed disabled:opacity-60",
          error && "border-error",
          className,
        )}
        {...props}
      />
      {error ? (
        <p id={messageId} role="alert" className="font-body text-[13px] text-error">
          {error}
        </p>
      ) : hint ? (
        <p id={messageId} className="font-body text-[13px] text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
});
