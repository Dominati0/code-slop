import { ChevronRight, Wrench } from "lucide-react";
import { SEVERITY_ORDER } from "../../lib/format";
import type { Finding, FixPlan, RuleInfo } from "../../lib/types";
import { SeverityDot, SeverityTag } from "../ui/Severity";

interface Props {
  findings: Finding[];
  rules: Map<string, RuleInfo>;
  selected: Finding | null;
  onSelect: (finding: Finding) => void;
  plan: FixPlan | null;
}

/** Detected issues, most severe first. Selecting one reveals its line and expands the explanation. */
export function IssuesTab({ findings, rules, selected, onSelect, plan }: Props) {
  if (findings.length === 0) {
    return (
      <EmptyNote title="No issues detected">
        None of the static rules for this language found anything to object to. Check Complexity and Quality for the
        rest of the picture.
      </EmptyNote>
    );
  }
  const sorted = [...findings].sort(
    (a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) || a.location.line - b.location.line,
  );
  const fixedAt = new Set((plan?.applied ?? []).filter((f) => f.resolved).map((f) => `${f.rule_id}:${f.line}`));
  return (
    <ol className="divide-y divide-line">
      {sorted.map((f, i) => {
        const open = selected === f;
        const rule = rules.get(f.rule_id);
        const autoFix = fixedAt.has(`${f.rule_id}:${f.location.line}`);
        return (
          <li key={`${f.rule_id}-${f.location.line}-${f.location.column}-${i}`} className="cs-rise" style={{ animationDelay: `${Math.min(i, 12) * 22}ms` }}>
            <button
              type="button"
              onClick={() => onSelect(f)}
              aria-expanded={open}
              className={`group grid w-full grid-cols-[auto_1fr_auto] items-start gap-3 px-4 py-3 text-left transition-colors ${
                open ? "bg-surface" : "hover:bg-surface/60"
              }`}
            >
              <span className="pt-[5px]">
                <SeverityDot severity={f.severity} />
              </span>
              <span className="min-w-0">
                <span className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-[13px] font-medium text-fg">{f.name}</span>
                  <span className="font-mono text-[11px] text-faint">{f.rule_id}</span>
                  {autoFix && (
                    <span className="inline-flex items-center gap-1 font-mono text-[11px] text-clean">
                      <Wrench size={10} /> fixed in plan
                    </span>
                  )}
                </span>
                <span className="mt-0.5 block text-[13px] leading-5 text-muted">{f.message}</span>
              </span>
              <span className="flex items-center gap-1 font-mono text-[11px] text-faint">
                L{f.location.line}
                <ChevronRight size={12} className={`transition-transform ${open ? "rotate-90 text-fg" : "group-hover:text-fg"}`} />
              </span>
            </button>
            {open && (
              <div className="cs-rise space-y-3 bg-surface px-4 pb-4 pl-9 text-[13px] leading-relaxed">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                  <SeverityTag severity={f.severity} />
                  <span className="font-mono text-[11px] text-faint">
                    line {f.location.line}:{f.location.column}
                    {f.symbol ? ` · ${f.symbol}` : ""} · {f.dimension} · confidence {Math.round(f.confidence * 100)}%
                  </span>
                </div>
                <pre className="cs-scroll overflow-x-auto rounded-md border border-line bg-raised px-3 py-2 font-mono text-xs leading-5 text-soft">
                  <span className="mr-3 select-none text-slop">{f.location.line}</span>
                  {f.evidence}
                </pre>
                {rule?.rationale && (
                  <Field label="Why it matters">
                    <span className="text-soft">{rule.rationale}</span>
                  </Field>
                )}
                <Field label="Suggested improvement">
                  <span className="text-fg">{f.suggestion}</span>
                </Field>
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">{label}</p>
      <p className="mt-1">{children}</p>
    </div>
  );
}

export function EmptyNote({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="px-5 py-10">
      <p className="text-sm font-medium">{title}</p>
      <p className="mt-1.5 max-w-md text-[13px] leading-relaxed text-muted">{children}</p>
    </div>
  );
}
