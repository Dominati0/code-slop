import { Link } from "../../lib/router";
import { Spark } from "./Spark";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="group inline-flex items-center gap-2 font-mono text-[13px] font-semibold tracking-tight" aria-label="Code Slop home">
      <span className="grid h-6 w-6 place-items-center rounded-[6px] bg-fg transition-transform duration-300 group-hover:rotate-45">
        <Spark size={13} className="dark:text-spark" />
      </span>
      {!compact && (
        <span>
          code<span className="text-muted">/</span>slop
        </span>
      )}
    </Link>
  );
}
