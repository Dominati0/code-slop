// Shared button styles. Square-ish corners, hairline borders, one solid primary.
type Variant = "primary" | "secondary" | "ghost" | "spark";
type Size = "sm" | "md" | "lg";

const BASE =
  "inline-flex items-center justify-center gap-2 whitespace-nowrap font-medium select-none transition-[background-color,border-color,color,opacity,transform] duration-150 active:translate-y-px disabled:pointer-events-none disabled:opacity-40";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-fg text-bg border border-fg hover:opacity-85",
  secondary: "bg-raised text-fg border border-line-strong hover:border-fg",
  ghost: "text-muted border border-transparent hover:text-fg hover:bg-surface",
  spark: "bg-fg text-bg border border-fg hover:opacity-85",
};

const SIZES: Record<Size, string> = {
  sm: "h-7 px-2.5 text-xs rounded-md",
  md: "h-8 px-3 text-[13px] rounded-md",
  lg: "h-10 px-4 text-sm rounded-lg",
};

export function button(variant: Variant = "secondary", size: Size = "md", extra = ""): string {
  return `${BASE} ${VARIANTS[variant]} ${SIZES[size]} ${extra}`;
}
