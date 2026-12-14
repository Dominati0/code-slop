import { ArrowRight, Check, CircleAlert, RotateCcw, Wrench } from "lucide-react";
import { formatScore } from "../../lib/format";
import type { Finding, FixPlan } from "../../lib/types";
import { DiffView } from "../DiffView";
import { button } from "../ui/button";
import { Spark } from "../ui/Spark";
import { EmptyNote } from "./IssuesTab";

interface Props {
  findings: Finding[];
  fixable: boolean;
  languageLabel: string;
  plan: FixPlan | null;
  planStale: boolean;
  busy: boolean;
  error: string | null;
  onPlan: () => void;
  onApply: () => void;
  onDiscard: () => void;
  onReveal: (line: number) => void;
}

/** Suggested improvements: verified automatic fixes where the engine has them, written suggestions for the rest. */
export function FixesTab(props: Props) {
  const { findings, fixable, languageLabel, plan, planStale, busy, error, onPlan, onApply, onDiscard, onReveal } = props;
  return (
    <div className="divide-y divide-line">
      <section className="px-4 py-4">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-md border border-line bg-surface">
            <Wrench size={13} className="text-soft" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[13px] font-medium">Automatic fixes</p>
            <p className="mt-0.5 text-xs leading-relaxed text-muted">
              {fixable
                ? "Only mechanical repairs whose every dependency is visible in the file. The fixed code is re-analysed: a fix counts as verified only when its finding is gone, and nothing is kept if the result stops parsing."
                : `The engine has no automatic fixes for ${languageLabel} yet (Python, C and C++ only). The written suggestions below still apply.`}
            </p>
          </div>
          {fixable && !plan && (
            <button type="button" onClick={onPlan} disabled={busy} className={button("primary", "sm")}>
              {busy ? <Spark size={11} state="working" /> : <Wrench size={12} />}
              {busy ? "Planning…" : "Plan fixes"}
            </button>
          )}
        </div>

        {error && (
          <p role="alert" className="mt-3 rounded-md border border-slop/40 bg-slop-soft px-3 py-2 text-xs text-slop">
            {error}
          </p>
        )}

        {plan && <PlanView plan={plan} stale={planStale} busy={busy} onApply={onApply} onDiscard={onDiscard} onPlan={onPlan} onReveal={onReveal} />}
      </section>

      <Suggestions findings={findings} plan={plan} onReveal={onReveal} />
    </div>
  );
}

function PlanView({
  plan,
  stale,
  busy,
  onApply,
  onDiscard,
  onPlan,
  onReveal,
}: {
  plan: FixPlan;
  stale: boolean;
  busy: boolean;
  onApply: () => void;
  onDiscard: () => void;
  onPlan: () => void;
  onReveal: (line: number) => void;
}) {
  const fixes = plan.applied.filter((f) => !f.support);
  const verified = fixes.filter((f) => f.resolved === true).length;
  if (plan.rejected) {
    return (
      <p className="cs-rise mt-4 rounded-md border border-line bg-surface px-3 py-2 text-xs text-soft">
        <CircleAlert size={12} className="mr-1.5 inline text-slop" />
        No fix was kept: {plan.rejected}.
      </p>
    );
  }
  if (!plan.changed) {
    return (
      <p className="cs-rise mt-4 rounded-md border border-line bg-surface px-3 py-2 text-xs text-soft">
        None of the findings in this file has a safe automatic fix. Use the written suggestions below.
      </p>
    );
  }
  return (
    <div className="cs-rise mt-4 space-y-4">
      {stale && (
        <p className="rounded-md border border-line px-3 py-2 text-xs text-muted">
          The code changed since this plan.{" "}
          <button type="button" className="text-fg underline underline-offset-2" onClick={onPlan}>
            Plan again
          </button>
        </p>
      )}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-md border border-line bg-surface px-3 py-2.5">
        {plan.score_before !== null && plan.score_after !== null && (
          <span className="flex items-center gap-2 font-mono text-sm tabular-nums">
            <span className="text-muted">{formatScore(plan.score_before)}</span>
            <ArrowRight size={12} className="text-faint" />
            <span className={plan.score_after > plan.score_before ? "text-clean" : "text-fg"}>{formatScore(plan.score_after)}</span>
          </span>
        )}
        <span className="text-xs text-muted">
          {fixes.length} fix{fixes.length === 1 ? "" : "es"} · <span className="text-clean">{verified} verified</span> by re-analysis
          {plan.skipped > 0 && ` · ${plan.skipped} skipped (overlapping)`}
        </span>
      </div>
      <ul className="space-y-2">
        {plan.applied.map((f, i) => (
          <li key={i} className="flex gap-2.5 text-[13px]">
            {f.support ? (
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-faint" />
            ) : f.resolved ? (
              <Check size={14} className="mt-0.5 shrink-0 text-clean" aria-label="verified" />
            ) : (
              <CircleAlert size={14} className="mt-0.5 shrink-0 text-slop" aria-label="not verified" />
            )}
            <div className="min-w-0">
              <button type="button" onClick={() => onReveal(f.line)} className="text-left text-fg hover:underline">
                {f.title}
              </button>
              <span className="ml-2 font-mono text-[11px] text-faint">
                {f.rule_id} · L{f.line}
                {f.support ? " · supporting change" : f.resolved ? " · finding gone" : " · finding still reported"}
              </span>
              {f.note && <p className="mt-0.5 text-xs text-muted">{f.note}</p>}
            </div>
          </li>
        ))}
      </ul>
      {plan.comparison && <DiffView diff={plan.comparison.diff} context={2} labels={["current", "with fixes"]} />}
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={onApply} disabled={busy || stale} className={button("primary", "md")}>
          <Check size={13} /> Apply and re-analyse
        </button>
        <button type="button" onClick={onDiscard} className={button("ghost", "md")}>
          <RotateCcw size={13} /> Discard
        </button>
      </div>
      <p className="text-[11px] leading-relaxed text-faint">
        Behaviour is not executed or proven here. For a measured speedup, run <span className="font-mono">codeslop analyze --fix --prove</span>.
      </p>
    </div>
  );
}

function Suggestions({ findings, plan, onReveal }: { findings: Finding[]; plan: FixPlan | null; onReveal: (line: number) => void }) {
  const fixed = new Set((plan?.applied ?? []).filter((f) => f.resolved).map((f) => `${f.rule_id}:${f.line}`));
  const groups = new Map<string, { finding: Finding; lines: number[] }>();
  for (const f of findings) {
    if (fixed.has(`${f.rule_id}:${f.location.line}`)) continue;
    const key = `${f.rule_id}|${f.suggestion}`;
    const g = groups.get(key) ?? { finding: f, lines: [] };
    g.lines.push(f.location.line);
    groups.set(key, g);
  }
  if (groups.size === 0) {
    return findings.length === 0 ? <EmptyNote title="Nothing to improve">No findings, so no suggestions.</EmptyNote> : null;
  }
  return (
    <section className="px-4 py-4">
      <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Written suggestions · {groups.size}</p>
      <ul className="mt-3 space-y-3">
        {[...groups.values()].map(({ finding, lines }) => (
          <li key={`${finding.rule_id}-${lines[0]}`} className="text-[13px]">
            <p className="text-fg">{finding.suggestion}</p>
            <p className="mt-0.5 font-mono text-[11px] text-faint">
              {finding.rule_id} {finding.name} ·{" "}
              {lines.slice(0, 8).map((l) => (
                <button key={l} type="button" onClick={() => onReveal(l)} className="mr-1.5 hover:text-fg">
                  L{l}
                </button>
              ))}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
