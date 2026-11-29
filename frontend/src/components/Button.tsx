/**
 * Buttons and button-styled links. Tap targets are at least 44 px on phones. Owner: P1.
 * `icon` is for functional icons only (chevrons, menu); actions are named in words.
 */
import type { ButtonHTMLAttributes, ComponentType, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";
import type { LucideProps } from "lucide-react";
import { cn } from "@/lib/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md" | "lg";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-ink text-paper hover:bg-ink/90 border border-ink",
  secondary: "bg-paper-50 text-ink border border-ink/25 hover:border-ink/60",
  ghost: "bg-transparent text-ink hover:bg-mist/70 border border-transparent",
  // destructive demo actions (tamper): umber outline, never red-on-person
  danger: "bg-paper text-umber border-2 border-umber hover:bg-paper-200",
};

const SIZES: Record<Size, string> = {
  sm: "h-9 px-3 text-sm max-md:h-11",
  md: "h-11 px-4 text-[15px]",
  lg: "h-12 px-5 text-base",
};

function classes(variant: Variant, size: Size, full?: boolean, className?: string) {
  return cn(
    "inline-flex items-center justify-center gap-2 rounded-full font-medium transition-[transform,background-color,border-color,color] duration-150 ease-out active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100",
    VARIANTS[variant],
    SIZES[size],
    full && "w-full",
    className,
  );
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  icon?: ComponentType<LucideProps>;
  loading?: boolean;
  full?: boolean;
  children: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  icon: Icon,
  loading,
  full,
  className,
  children,
  disabled,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={classes(variant, size, full, className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? (
        <span aria-hidden className="spinner size-4" />
      ) : (
        Icon && <Icon aria-hidden className="size-4" />
      )}
      {children}
    </button>
  );
}

interface ButtonLinkProps extends LinkProps {
  variant?: Variant;
  size?: Size;
  icon?: ComponentType<LucideProps>;
  full?: boolean;
}

export function ButtonLink({
  variant = "secondary",
  size = "md",
  icon: Icon,
  full,
  className,
  children,
  ...rest
}: ButtonLinkProps) {
  return (
    <Link className={classes(variant, size, full, className as string)} {...rest}>
      {Icon && <Icon aria-hidden className="size-4" />}
      {children}
    </Link>
  );
}
