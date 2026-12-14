import { Check } from "lucide-react";
import { capitalize, formatScore } from "../../lib/format";
import type { AnalysisReport } from "../../lib/types";
import { Spark } from "../ui/Spark";
import { Field } from "./IssuesTab";

const STYLE_LABEL = {
  insufficient_evidence: "Not enough code to say",
  few_signals: "Few signals",
  some_signals: "Some signals",
  many_signals: "Many signals",
} as const;

/** The seven quality dimensions, where points went, verified strengths and AI-style signals. */
export function QualityTab({ report, onReveal }: { report: AnalysisReport; onReveal: (line: number) => void }) {
  const score = report.score!;
  return (
    <div className="divide-y divide-line">
      <section className="px-4 py-4">
        <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Dimensions</p>
        <dl className="mt-3 space-y-2.5">
          {score.dimensions.map((d) => {
            const lost = d.deductions.reduce((n, x) => n + x.points, 0);
            return (
              <div key={d.dimension} className="grid grid-cols-[7.5rem_1fr_2.25rem] items-center gap-3 text-[13px]">
                <dt className="text-soft">
                  {capitalize(d.dimension)}
                  <span className="ml-1 font-mono text-[10.5px] text-faint">×{d.weight.toFixed(2)}</span>
                </dt>
                <dd className="h-1.5 overflow-hidden rounded-full bg-line" title={lost ? `−${lost.toFixed(1)} points` : "nothing deducted"}>
                  <div
                    className={`h-full rounded-full transition-[width] duration-700 ease-out ${d.score < 60 ? "bg-slop" : d.score >= 90 ? "bg-clean" : "bg-fg"}`}
                    style={{ width: `${Math.max(2, d.score)}%` }}
                  />
                </dd>
                <dd className="text-right font-mono text-xs tabular-nums">{Math.round(d.score)}</dd>
              </div>
            );
          })}
        </dl>
        <p className="mt-4 text-xs leading-relaxed text-muted">
          The score is the lower of the dimension average ({formatScore(score.dimension_average)}) and the issue bound (
          {formatScore(Math.max(0, 100 - score.issue_density))}: 100 minus {score.issue_density.toFixed(1)} finding points
          per 100 lines). Every deducted point is traced to a finding or a metric.
        </p>
      </section>

      {report.strengths && report.strengths.length > 0 && (
        <section className="px-4 py-4">
          <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Done right · {report.strengths.length}</p>
          <ul className="mt-2 space-y-2">
            {report.strengths.map((s, i) => (
              <li key={i} className="flex gap-2.5 text-[13px]">
                <Check size={14} className="mt-0.5 shrink-0 text-clean" />
                <button type="button" className="text-left text-soft hover:text-fg" onClick={() => onReveal(s.location.line)}>
                  {s.message} <span className="font-mono text-[11px] text-faint">L{s.location.line}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {report.ai_style && (
        <section className="px-4 py-4">
          <div className="flex items-center gap-2">
            <Spark size={12} />
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">AI-style signals</p>
            <span className="ml-auto font-mono text-[11px] text-spark">{STYLE_LABEL[report.ai_style.assessment]}</span>
          </div>
          {report.ai_style.signals.length > 0 && (
            <ul className="mt-3 space-y-2 text-[13px]">
              {report.ai_style.signals.map((s) => (
                <li key={s.signal_id} className="border-l-2 border-spark/40 pl-3">
                  <span className="text-fg">{s.name}</span>
                  <span className="block text-muted">{s.message}</span>
                  {s.lines.length > 0 && (
                    <span className="mt-0.5 block font-mono text-[11px] text-faint">
                      {s.lines.slice(0, 8).map((l) => (
                        <button key={l} type="button" className="mr-2 hover:text-fg" onClick={() => onReveal(l)}>
                          L{l}
                        </button>
                      ))}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-xs leading-relaxed text-muted">{report.ai_style.disclaimer}</p>
        </section>
      )}

      <section className="px-4 py-4">
        <Field label="Limits of this score">
          <span className="block space-y-1 text-xs text-muted">
            {score.limitations.map((l) => (
              <span key={l} className="block">
                {l}
              </span>
            ))}
          </span>
        </Field>
      </section>
    </div>
  );
}
