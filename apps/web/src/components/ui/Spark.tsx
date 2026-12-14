// The Code Slop spark: the mark for analysis and code transformation. Used sparingly, in violet.
interface Props {
  size?: number;
  state?: "static" | "idle" | "working";
  className?: string;
  title?: string;
}

export function Spark({ size = 14, state = "static", className = "", title }: Props) {
  const motion = state === "working" ? "cs-spark-working" : state === "idle" ? "cs-spark-idle" : "";
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      className={`inline-block shrink-0 text-spark ${motion} ${className}`}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      <path d="M12 1.5c0 5.8 4.7 10.5 10.5 10.5C16.7 12 12 16.7 12 22.5 12 16.7 7.3 12 1.5 12 7.3 12 12 7.3 12 1.5Z" fill="currentColor" />
    </svg>
  );
}
