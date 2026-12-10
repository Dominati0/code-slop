import { AIExplanationPanel } from "../components/AIExplanation";
import { MetricsPanel } from "../components/MetricsPanel";
import { ScoreSummary } from "../components/ScoreSummary";
import { useAnalysis } from "../lib/analysis";
import { capitalize, estimateLabel, SEVERITY_ORDER, severityGlyph } from "../lib/format";
import { languageInfo } from "../lib/languages";
import { deductionsByFinding, downloadJson } from "../lib/report";
import { Link } from "../lib/router";
import type { AnalysisReport, Finding, Language, RuleInfo } from "../lib/types";
import { useMethodology } from "../lib/useMethodology";

export default function Report() {
  const { report, analyzedSource } = useAnalysis();
  const methodology = useMethodology();
  const rules = new Map<string, RuleInfo>(
    methodology.kind === "ok" ? methodology.data.rules.map((r) => [r.rule_id, r]) : [],
  );

  if (!report) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-20">
        <h1 className="text-2xl font-semibold">No analysis yet</h1>
        <p className="mt-2 text-neutral-600">Run an analysis first; its full report will appear here.</p>
        <Link href="/analyze" className="mt-6 inline-block border border-black bg-black px-4 py-2 text-sm text-white">
          Open the analyzer
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-12">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-neutral-200 pb-6">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-neutral-500">Analysis report</p>
          <h1 className="mt-2 font-mono text-2xl font-semibold">{report.filename ?? `untitled${languageInfo(report.language as Language).extension}`}</h1>
          <p className="mt-1 font-mono text-xs text-neutral-500">
            {report.language} · engine {report.engine_version} · schema {report.schema_version}
          </p>
        </div>
        <div className="flex gap-2 text-sm">
          <Link href="/analyze" className="border border-neutral-300 px-3 py-1.5 hover:border-black">
            ← Analyzer
          </Link>
          {report.language === "python" && (
            <Link href="/lab" className="border border-neutral-300 px-3 py-1.5 hover:border-black">
              Optimization Lab
            </Link>
          )}
          <button type="button" onClick={() => downloadJson(report)} className="border border-black bg-black px-3 py-1.5 text-white hover:bg-neutral-800">
            Download JSON
          </button>
        </div>
      </header>

      {!report.parsed || !report.score || !report.metrics ? (
        <p role="alert" className="mt-8 border border-black px-3 py-2 text-sm">
          This file has a syntax error on line {report.syntax_error?.line ?? "?"} ({report.syntax_error?.message}), so
          it could not be analysed.
        </p>
      ) : (
        <div className="mt-10 space-y-16">
          <section className="grid gap-10 md:grid-cols-2">
            <ScoreSummary score={report.score} />
            <ScoreBreakdown report={report} />
          </section>

          <section aria-labelledby="findings-heading">
            <h2 id="findings-heading" className="text-xl font-semibold">
              Findings <span className="font-mono text-base font-normal text-neutral-500">{report.findings.length}</span>
            </h2>
            {methodology.kind === "error" && (
              <p className="mt-2 text-xs text-neutral-500">Rule rationale unavailable: {methodology.message}</p>
            )}
            {report.findings.length === 0 ? (
              <p className="mt-4 text-sm text-neutral-600">No findings. The static rules found nothing to object to.</p>
            ) : (
              <FindingGroups report={report} rules={rules} />
            )}
          </section>

          <section aria-labelledby="complexity-heading">
            <h2 id="complexity-heading" className="text-xl font-semibold">
              Complexity
            </h2>
            <div className="mt-4">
              <MetricsPanel metrics={report.metrics} />
            </div>
            <ComplexityReasoning report={report} />
          </section>

          {/* AI explanations are Python only for now (the API refuses other languages). */}
          {analyzedSource !== null && report.language === "python" && (
            <AIExplanationPanel report={report} source={analyzedSource} />
          )}

          <section aria-labelledby="limits-heading" className="border-t border-neutral-200 pt-6">
            <h2 id="limits-heading" className="text-sm font-semibold">
              How to read this score
            </h2>
            <p className="mt-2 font-mono text-xs text-neutral-600">{report.score.formula}</p>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-neutral-600">
              {report.score.limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}

function ScoreBreakdown({ report }: { report: AnalysisReport }) {
  const dimensions = report.score!.dimensions.filter((d) => d.deductions.length > 0);
  return (
    <div>
      <h2 className="text-sm font-semibold">Where points were deducted</h2>
      {dimensions.length === 0 ? (
        <p className="mt-2 text-sm text-neutral-600">Nothing was deducted.</p>
      ) : (
        <dl className="mt-3 space-y-4 text-sm">
          {dimensions.map((d) => (
            <div key={d.dimension}>
              <dt className="font-medium">{capitalize(d.dimension)}</dt>
              {d.deductions.map((x, i) => (
                <dd key={i} className="mt-1 grid grid-cols-[3.5rem_1fr] gap-2 text-neutral-600">
                  <span className="text-right font-mono text-xs leading-5 tabular-nums">−{x.points.toFixed(1)}</span>
                  <span className="leading-5">{x.reason}</span>
                </dd>
              ))}
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

function FindingGroups({ report, rules }: { report: AnalysisReport; rules: Map<string, RuleInfo> }) {
  const deductions = deductionsByFinding(report);
  return (
    <div className="mt-6 space-y-10">
      {SEVERITY_ORDER.map((severity) => {
        const group = report.findings.filter((f) => f.severity === severity);
        if (group.length === 0) return null;
        return (
          <div key={severity}>
            <h3 className="font-mono text-xs uppercase tracking-widest text-neutral-500">
              {severityGlyph(severity)} {severity} · {group.length}
            </h3>
            <ol className="mt-3 space-y-4">
              {group.map((f, i) => (
                <FindingCard key={i} finding={f} rule={rules.get(f.rule_id)} points={deductions.get(f)?.points} />
              ))}
            </ol>
          </div>
        );
      })}
    </div>
  );
}

function FindingCard({ finding: f, rule, points }: { finding: Finding; rule?: RuleInfo; points?: number }) {
  return (
    <li className="border border-neutral-200">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-neutral-200 bg-neutral-50 px-4 py-2 font-mono text-xs">
        <span className="font-semibold">{f.rule_id}</span>
        <span>{f.name}</span>
        <span className="text-neutral-500">
          line {f.location.line}:{f.location.column}
          {f.symbol ? ` · ${f.symbol}` : ""}
        </span>
        <span className="ml-auto text-neutral-500">
          confidence {Math.round(f.confidence * 100)}%{points !== undefined && ` · −${points.toFixed(1)} ${f.dimension}`}
        </span>
      </div>
      <div className="space-y-3 px-4 py-3 text-sm">
        <p className="font-medium">{f.message}</p>
        <pre className="overflow-x-auto bg-neutral-50 px-3 py-2 font-mono text-xs leading-5">{f.evidence}</pre>
        {rule?.rationale && (
          <p className="text-neutral-700">
            <span className="font-semibold">Why it matters. </span>
            {rule.rationale}
          </p>
        )}
        <p className="text-neutral-700">
          <span className="font-semibold">Suggestion. </span>
          {f.suggestion}
        </p>
      </div>
    </li>
  );
}

function ComplexityReasoning({ report }: { report: AnalysisReport }) {
  const functions = report.metrics!.functions;
  if (functions.length === 0) return null;
  return (
    <div className="mt-8 space-y-4">
      <h3 className="text-sm font-semibold">Reasoning behind each estimate</h3>
      {functions.map((fn) => (
        <details key={`${fn.qualified_name}-${fn.location.line}`} className="border border-neutral-200 px-4 py-2 text-sm">
          <summary className="cursor-pointer font-mono text-xs">
            {fn.qualified_name} · time {estimateLabel(fn.time_complexity)} · space {estimateLabel(fn.space_complexity)} ·
            CC {fn.cyclomatic_complexity} · MI {fn.maintainability_index.toFixed(0)}
          </summary>
          {(["time", "space"] as const).map((kind) => {
            const est = kind === "time" ? fn.time_complexity : fn.space_complexity;
            return (
              <div key={kind} className="mt-2">
                <p className="font-mono text-xs">
                  {kind}: {estimateLabel(est)} <span className="text-neutral-500">({est.kind})</span>
                </p>
                <ul className="mt-1 list-disc pl-5 text-xs text-neutral-600">
                  {est.reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
            );
          })}
        </details>
      ))}
    </div>
  );
}
