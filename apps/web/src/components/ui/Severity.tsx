import type { Severity } from "../../lib/types";

// Severity in colour *and* shape: coral only for the two levels that cost points that matter.
const DOT: Record<Severity, string> = {
  high: "bg-slop",
  medium: "border-[1.5px] border-slop",
  low: "bg-faint",
  info: "border-[1.5px] border-faint",
};

export function SeverityDot({ severity }: { severity: Severity }) {
  return <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${DOT[severity]}`} aria-hidden />;
}

export function SeverityTag({ severity }: { severity: Severity }) {
  const tone = severity === "high" || severity === "medium" ? "text-slop" : "text-muted";
  return (
    <span className={`inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider ${tone}`}>
      <SeverityDot severity={severity} />
      {severity}
    </span>
  );
}
