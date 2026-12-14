import { severityGlyph } from "../lib/format";
import type { Finding } from "../lib/types";

interface Props {
  findings: Finding[];
  onSelect?: (finding: Finding) => void;
  selected?: Finding | null;
}

export function FindingsList({ findings, onSelect, selected }: Props) {
  if (findings.length === 0) {
    return <p className="text-sm text-soft">No findings. The static rules found nothing to object to.</p>;
  }
  return (
    <ol className="divide-y divide-line border-y border-line">
      {findings.map((f, i) => {
        const isSelected = selected === f;
        return (
          <li key={`${f.rule_id}-${f.location.line}-${f.location.column}-${i}`}>
            <button
              type="button"
              onClick={() => onSelect?.(f)}
              className={`grid w-full grid-cols-[3rem_3.5rem_1fr] gap-3 px-2 py-2.5 text-left text-sm hover:bg-surface ${
                isSelected ? "bg-surface" : ""
              }`}
              aria-pressed={isSelected}
            >
              <span className="font-mono text-xs leading-5" title={f.severity} aria-label={`severity ${f.severity}`}>
                {severityGlyph(f.severity)}
              </span>
              <span className="font-mono text-xs leading-5 text-muted">L{f.location.line}</span>
              <span>
                <span className="font-mono text-xs text-muted">{f.rule_id}</span>{" "}
                <span className="text-fg">{f.message}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
