import { severityGlyph } from "../lib/format";
import type { Finding } from "../lib/types";

interface Props {
  findings: Finding[];
  onSelect?: (finding: Finding) => void;
  selected?: Finding | null;
}

export function FindingsList({ findings, onSelect, selected }: Props) {
  if (findings.length === 0) {
    return <p className="text-sm text-neutral-600">No findings. The static rules found nothing to object to.</p>;
  }
  return (
    <ol className="divide-y divide-neutral-200 border-y border-neutral-200">
      {findings.map((f, i) => {
        const isSelected = selected === f;
        return (
          <li key={`${f.rule_id}-${f.location.line}-${f.location.column}-${i}`}>
            <button
              type="button"
              onClick={() => onSelect?.(f)}
              className={`grid w-full grid-cols-[3rem_3.5rem_1fr] gap-3 px-2 py-2.5 text-left text-sm hover:bg-neutral-50 ${
                isSelected ? "bg-neutral-100" : ""
              }`}
              aria-pressed={isSelected}
            >
              <span className="font-mono text-xs leading-5" title={f.severity} aria-label={`severity ${f.severity}`}>
                {severityGlyph(f.severity)}
              </span>
              <span className="font-mono text-xs leading-5 text-neutral-500">L{f.location.line}</span>
              <span>
                <span className="font-mono text-xs text-neutral-500">{f.rule_id}</span>{" "}
                <span className="text-neutral-900">{f.message}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
