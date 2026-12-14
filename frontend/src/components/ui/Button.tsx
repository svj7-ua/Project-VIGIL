import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-bg hover:brightness-110 disabled:opacity-50",
  secondary: "border border-border bg-surface-2 text-text hover:border-accent disabled:opacity-50",
  danger: "border border-sev-critical/60 text-sev-critical hover:bg-sev-critical/10 disabled:opacity-50",
  ghost: "text-muted hover:bg-surface-2 hover:text-text disabled:opacity-50",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  small?: boolean;
}

export function Button({ variant = "secondary", small, className = "", type = "button", ...rest }: Props) {
  return (
    <button
      type={type}
      className={`rounded font-medium transition ${small ? "px-2 py-1 text-xs" : "px-3 py-1.5 text-sm"} ${VARIANTS[variant]} ${className}`}
      {...rest}
    />
  );
}
