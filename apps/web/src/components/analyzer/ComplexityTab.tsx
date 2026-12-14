import { useState } from "react";
import { formatNotation, growthName, GROWTH_SCALE, isSuperlinear, parseOrder, scalePosition } from "../../lib/bigo";
import type { ComplexityEstimate, FileMetrics, FunctionMetrics } from "../../lib/types";
import { EmptyNote } from "./IssuesTab";

/** Big-O per function on a shared growth scale, plus the file's structural metrics. */
export function ComplexityTab({ metrics, onReveal }: { metrics: FileMetrics; onReveal: (line: number) => void }) {
  const fns = [...metrics.functions].sort((a, b) => rank(b.time_complexity) - rank(a.time_complexity));
  return (
    <div>
      <dl className="grid grid-cols-3 border-b border-line">
        <Metric label="Cyclomatic avg / max" value={`${metrics.average_cyclomatic_complexity.toFixed(1)} / ${metrics.max_cyclomatic_complexity}`} />
        <Metric label="Max nesting" value={String(metrics.max_nesting_depth)} />
        <Metric label="Maintainability" value={metrics.maintainability_index.toFixed(0)} note="est." />
      </dl>
      {fns.length === 0 ? (
        <EmptyNote title="No functions">Big-O is estimated per function; this file defines none.</EmptyNote>
      ) : (
        <>
          <div className="flex items-center justify-between px-4 pb-1 pt-4">
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Time complexity by function</p>
            <p className="hidden font-mono text-[10.5px] text-faint sm:block">{GROWTH_SCALE.map(formatNotation).join("  ")}</p>
          </div>
          <ul className="divide-y divide-line">
            {fns.map((fn) => (
              <FunctionRow key={`${fn.qualified_name}-${fn.location.line}`} fn={fn} onReveal={onReveal} />
            ))}
          </ul>
        </>
      )}
      <p className="border-t border-line px-4 py-3 text-xs leading-relaxed text-muted">
        Static estimates from reading the code, never from running it. <span className="font-mono">unknown</span> means
        the evidence was not there to claim a bound.
      </p>
    </div>
  );
}

function rank(est: ComplexityEstimate): number {
  const o = parseOrder(est.notation);
  return o ? scalePosition(o) : -1;
}

function FunctionRow({ fn, onReveal }: { fn: FunctionMetrics; onReveal: (line: number) => void }) {
  const [open, setOpen] = useState(false);
  const time = parseOrder(fn.time_complexity.kind === "unknown" ? null : fn.time_complexity.notation);
  const hot = time !== null && isSuperlinear(time);
  const pos = time ? scalePosition(time) : null;
  return (
    <li className="px-4 py-3">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 sm:grid-cols-[minmax(0,10rem)_minmax(0,1fr)_5.5rem]">
        <button type="button" onClick={() => onReveal(fn.location.line)} className="truncate text-left font-mono text-[12.5px] text-fg hover:underline" title={`Go to line ${fn.location.line}`}>
          {fn.qualified_name}
        </button>
        <div className="col-span-2 row-start-2 sm:col-span-1 sm:row-start-auto" aria-hidden>
          <div className="relative h-5">
            <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
            {GROWTH_SCALE.map((_, i) => (
              <span key={i} className="absolute top-1/2 h-1.5 w-px -translate-y-1/2 bg-line-strong" style={{ left: `${(i / 5) * 100}%` }} />
            ))}
            {pos !== null ? (
              <>
                <div className={`absolute left-0 top-1/2 h-[3px] -translate-y-1/2 rounded-full ${hot ? "bg-slop" : "bg-fg"}`} style={{ width: `${(pos / 5) * 100}%` }} />
                <span
                  className={`absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-bg ${hot ? "bg-slop" : "bg-fg"}`}
                  style={{ left: `${(pos / 5) * 100}%` }}
                />
              </>
            ) : (
              <span className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 border-t border-dashed border-faint" />
            )}
          </div>
        </div>
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className="text-right">
          <span className={`font-mono text-[12.5px] ${time ? (hot ? "text-slop" : "text-fg") : "text-faint"}`}>
            {time ? formatNotation(fn.time_complexity.notation!) : "unknown"}
          </span>
          <span className="block text-[10.5px] text-faint">{time ? growthName(time) : "why?"}</span>
        </button>
      </div>
      {open && (
        <div className="cs-rise mt-3 grid gap-3 rounded-md border border-line bg-surface p-3 text-xs sm:grid-cols-2">
          {(["time", "space"] as const).map((kind) => {
            const est = kind === "time" ? fn.time_complexity : fn.space_complexity;
            return (
              <div key={kind}>
                <p className="font-mono text-[11px] text-fg">
                  {kind} {est.kind === "unknown" || !est.notation ? "unknown" : formatNotation(est.notation)}
                  <span className="text-faint"> · {est.kind}</span>
                </p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 leading-relaxed text-muted">
                  {est.reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
            );
          })}
          <p className="font-mono text-[11px] text-faint sm:col-span-2">
            CC {fn.cyclomatic_complexity} · nesting {fn.max_nesting_depth} · {fn.parameters} params · {fn.lines} lines
          </p>
        </div>
      )}
    </li>
  );
}

function Metric({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="border-r border-line px-4 py-3 last:border-r-0">
      <dt className="text-[11px] text-faint">{label}</dt>
      <dd className="mt-0.5 font-mono text-[15px] tabular-nums">
        {value}
        {note && <span className="ml-1 text-[10.5px] text-faint">{note}</span>}
      </dd>
    </div>
  );
}
