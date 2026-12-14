// The hero's product preview: the real analyzer layout, filled with the engine's live answer for the
// sloppy example. While the engine boots it says so; it never shows made-up results.
import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { BROWSER_ENGINE } from "../../lib/api";
import { formatScore } from "../../lib/format";
import { SHOWCASE_FILENAME, SLOP_SOURCE, type Live } from "../../lib/showcase";
import type { Comparison } from "../../lib/types";
import { SeverityDot } from "../ui/Severity";
import { Spark } from "../ui/Spark";
import { CodeBlock, type Mark } from "./CodeBlock";

export function ProductPreview({ live }: { live: Live<Comparison> }) {
  const report = live.kind === "ok" ? live.data.original : null;
  const [elapsed, setElapsed] = useState<number | null>(null);
  const [start] = useState(() => performance.now());
  useEffect(() => {
    if (live.kind === "ok") setElapsed(performance.now() - start);
  }, [live.kind, start]);

  const marks = new Map<number, Mark>((report?.findings ?? []).map((f) => [f.location.line, "slop"]));
  const findings = [...(report?.findings ?? [])].sort((a, b) => rank(a.severity) - rank(b.severity)).slice(0, 6);

  return (
    <div className="shadow-panel overflow-hidden rounded-xl border border-line bg-raised">
      {/* window bar */}
      <div className="flex h-10 items-center gap-3 border-b border-line bg-surface px-3">
        <div className="flex gap-1.5" aria-hidden>
          <span className="h-2.5 w-2.5 rounded-full border border-line-strong" />
          <span className="h-2.5 w-2.5 rounded-full border border-line-strong" />
          <span className="h-2.5 w-2.5 rounded-full border border-line-strong" />
        </div>
        <span className="rounded-md border border-line bg-raised px-2 py-0.5 font-mono text-[11px] text-soft">{SHOWCASE_FILENAME}</span>
        <span className="font-mono text-[11px] text-faint">python</span>
        <span className="ml-auto inline-flex h-6 items-center gap-1.5 rounded-md bg-fg px-2 text-[11px] font-medium text-bg">
          {live.kind === "loading" ? <Spark size={10} state="working" className="!text-bg dark:!text-spark" /> : <Play size={9} fill="currentColor" />}
          Analyze
        </span>
      </div>
      <div className="grid md:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <div className="relative min-w-0 border-b border-line md:border-b-0 md:border-r">
          <CodeBlock source={SLOP_SOURCE} marks={marks} show={report !== null} stagger={90} dense className="max-h-[440px]" />
          {live.kind === "loading" && <div className="cs-scan pointer-events-none absolute inset-x-0 top-0 h-20" aria-hidden />}
        </div>
        <div className="flex min-h-[300px] min-w-0 flex-col">
          {live.kind === "loading" && (
            <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
              <Spark size={18} state="working" />
              <p className="text-[13px] text-soft">{BROWSER_ENGINE ? "Starting the engine in your browser" : "Analysing"}</p>
              <p className="max-w-[16rem] text-xs leading-relaxed text-faint">
                {BROWSER_ENGINE ? "Python and the parsers load as WebAssembly the first time. The analysis itself takes milliseconds." : "Asking the Code Slop API."}
              </p>
            </div>
          )}
          {live.kind === "error" && (
            <div role="alert" className="flex flex-1 items-center justify-center px-6 text-center text-xs text-slop">The engine could not start here: {live.message}</div>
          )}
          {report?.score && (
            <>
              <div className="border-b border-line px-4 py-3.5">
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">Quality score</p>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="cs-rise font-mono text-[34px] font-medium leading-none tabular-nums">{formatScore(report.score.overall)}</span>
                  <span className="font-mono text-[11px] text-faint">/ 100</span>
                  <span className="ml-auto font-mono text-[11px] text-slop">{report.findings.length} issues</span>
                </div>
                <div className="mt-2.5 h-1 overflow-hidden rounded-full bg-line">
                  <div className="h-full rounded-full bg-slop transition-[width] duration-1000 ease-out" style={{ width: `${Math.max(2, report.score.overall)}%` }} />
                </div>
              </div>
              <ul className="flex-1 divide-y divide-line">
                {findings.map((f, i) => (
                  <li key={i} className="cs-rise flex items-start gap-2.5 px-4 py-2" style={{ animationDelay: `${150 + i * 70}ms` }}>
                    <span className="pt-[5px]">
                      <SeverityDot severity={f.severity} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[12px] text-fg">{f.name}</span>
                      <span className="block truncate text-[11px] text-muted">{f.message}</span>
                    </span>
                    <span className="font-mono text-[10.5px] text-faint">L{f.location.line}</span>
                  </li>
                ))}
              </ul>
              <div className="flex items-center gap-2 border-t border-line bg-surface px-4 py-1.5 font-mono text-[10.5px] text-faint">
                <span className="h-1.5 w-1.5 rounded-full bg-clean" />
                <span className="truncate">live result{elapsed !== null ? ` · ${elapsed < 1000 ? `${Math.round(elapsed)} ms` : `${(elapsed / 1000).toFixed(1)} s incl. engine start`}` : ""}
                {BROWSER_ENGINE && " · computed in this tab"}</span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function rank(s: string): number {
  return ["high", "medium", "low", "info"].indexOf(s);
}
