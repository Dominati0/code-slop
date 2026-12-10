import { estimateLabel } from "../lib/format";
import type { FileMetrics } from "../lib/types";

function Stat({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <div className="border-l border-neutral-200 pl-3">
      <dt className="text-xs text-neutral-500">{label}</dt>
      <dd className="font-mono text-lg tabular-nums">
        {value}
        {note && <span className="ml-1 text-xs text-neutral-400">{note}</span>}
      </dd>
    </div>
  );
}

export function MetricsPanel({ metrics }: { metrics: FileMetrics }) {
  return (
    <section aria-label="Metrics" className="space-y-6">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Stat label="Code lines" value={metrics.code_lines} />
        <Stat label="Functions" value={metrics.function_count} />
        <Stat label="Classes" value={metrics.class_count} />
        <Stat label="Cyclomatic avg / max" value={`${metrics.average_cyclomatic_complexity.toFixed(1)} / ${metrics.max_cyclomatic_complexity}`} />
        <Stat label="Max nesting" value={metrics.max_nesting_depth} />
        <Stat label="Maintainability" value={metrics.maintainability_index.toFixed(0)} note="est." />
      </dl>
      {metrics.functions.length > 0 && <FunctionTable metrics={metrics} />}
    </section>
  );
}

export function FunctionTable({ metrics }: { metrics: FileMetrics }) {
  return (
    <div>
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-neutral-300 text-left text-xs text-neutral-500">
            <th className="py-1.5 pr-3 font-normal">Function</th>
            <th className="py-1.5 pr-3 text-right font-normal">CC</th>
            <th className="py-1.5 pr-3 text-right font-normal">Nesting</th>
            <th className="py-1.5 pr-3 font-normal">Time</th>
            <th className="py-1.5 font-normal">Space</th>
          </tr>
        </thead>
        <tbody className="font-mono text-xs">
          {metrics.functions.map((fn) => (
            <tr key={`${fn.qualified_name}-${fn.location.line}`} className="border-b border-neutral-100">
              <td className="py-1.5 pr-3">{fn.qualified_name}</td>
              <td className="py-1.5 pr-3 text-right tabular-nums">{fn.cyclomatic_complexity}</td>
              <td className="py-1.5 pr-3 text-right tabular-nums">{fn.max_nesting_depth}</td>
              <td className={`py-1.5 pr-3 ${fn.time_complexity.kind === "unknown" ? "text-neutral-400" : ""}`}>
                {estimateLabel(fn.time_complexity)}
              </td>
              <td className={`py-1.5 ${fn.space_complexity.kind === "unknown" ? "text-neutral-400" : ""}`}>
                {estimateLabel(fn.space_complexity)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-neutral-500">
        Time and space are static estimates. “unknown” means the evidence was insufficient to claim a bound.
      </p>
    </div>
  );
}
