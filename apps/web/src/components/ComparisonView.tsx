import { capitalize } from "../lib/format";
import type { Comparison } from "../lib/types";
import { DiffView } from "./DiffView";

const STATUS_TEXT = {
  invalid_syntax: "The proposed code does not parse. It cannot be used as is.",
  interface_changed: "The proposed code parses, but its public interface changed. Callers may break.",
  static_checks_passed: "Static checks passed: it parses and keeps the public interface.",
} as const;

function signed(n: number, digits = 1): string {
  return `${n > 0 ? "+" : n < 0 ? "−" : "±"}${Math.abs(n).toFixed(digits)}`;
}

export function ComparisonView({ comparison: c }: { comparison: Comparison }) {
  const v = c.validation;
  const before = c.original.score?.overall;
  const after = c.proposed.score?.overall;
  const dims = Object.entries(c.dimension_deltas).filter(([, d]) => d !== 0);
  return (
    <div className="space-y-8">
      <div role="status" className={`border px-3 py-2 text-sm ${v.status === "static_checks_passed" ? "border-neutral-300" : "border-black"}`}>
        <p className="font-mono text-xs font-semibold uppercase tracking-widest" data-testid="validation-status">
          {v.status.replaceAll("_", " ")}
        </p>
        <p className="mt-1">{STATUS_TEXT[v.status]}</p>
        {v.interface_changes.length > 0 && (
          <ul className="mt-1 list-disc pl-5 text-xs">
            {v.interface_changes.map((change) => (
              <li key={change}>{change}</li>
            ))}
          </ul>
        )}
        {v.notes.map((note) => (
          <p key={note} className="mt-1 text-xs text-neutral-600">{note}</p>
        ))}
      </div>

      <div className="grid gap-6 sm:grid-cols-3">
        <div>
          <p className="text-xs text-neutral-500">Quality score</p>
          <p className="mt-1 font-mono text-2xl tabular-nums" data-testid="score-change">
            {before?.toFixed(1) ?? "—"} → {after?.toFixed(1) ?? "—"}
          </p>
          {c.score_delta !== null && <p className="font-mono text-xs text-neutral-500">{signed(c.score_delta)} points</p>}
        </div>
        <div>
          <p className="text-xs text-neutral-500">Lines</p>
          <p className="mt-1 font-mono text-2xl tabular-nums">
            +{c.lines_added} −{c.lines_removed}
          </p>
          <p className="font-mono text-xs text-neutral-500">
            {c.original.metrics?.code_lines ?? "?"} → {c.proposed.metrics?.code_lines ?? "?"} code lines
          </p>
        </div>
        <div>
          <p className="text-xs text-neutral-500">Findings</p>
          <p className="mt-1 font-mono text-2xl tabular-nums">
            {c.original.findings.length} → {c.proposed.parsed ? c.proposed.findings.length : "—"}
          </p>
          <FindingCounts label="resolved" counts={c.findings_resolved} />
          <FindingCounts label="introduced" counts={c.findings_introduced} />
        </div>
      </div>

      {dims.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold">Dimension changes</h3>
          <ul className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1 font-mono text-xs sm:grid-cols-4">
            {dims.map(([d, delta]) => (
              <li key={d}>
                {capitalize(d)} {signed(delta!)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {c.functions.length > 0 && (
        <div className="overflow-x-auto">
          <h3 className="text-sm font-semibold">Complexity, function by function</h3>
          <table className="mt-2 w-full text-left font-mono text-xs">
            <thead className="text-neutral-500">
              <tr className="border-b border-neutral-200">
                <th className="py-1 pr-4 font-normal">function</th>
                <th className="py-1 pr-4 font-normal">cyclomatic</th>
                <th className="py-1 pr-4 font-normal">time (estimated)</th>
                <th className="py-1 font-normal">space (estimated)</th>
              </tr>
            </thead>
            <tbody>
              {c.functions.map((f) => (
                <tr key={f.qualified_name} className="border-b border-neutral-100">
                  <td className="py-1 pr-4">{f.qualified_name}</td>
                  <td className="py-1 pr-4">{arrow(f.cyclomatic_before, f.cyclomatic_after)}</td>
                  <td className="py-1 pr-4">{arrow(f.time_before, f.time_after)}</td>
                  <td className="py-1">{arrow(f.space_before, f.space_after)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-neutral-500">
            Estimates are static and conservative; “unknown” means the engine could not establish a bound, not that it got
            worse. Measure with a benchmark before relying on a speed-up.
          </p>
        </div>
      )}

      <div>
        <h3 className="mb-2 text-sm font-semibold">Diff</h3>
        <DiffView diff={c.diff} />
      </div>
    </div>
  );
}

function arrow(before: string | number | null, after: string | number | null): string {
  if (before === null) return `new · ${after}`;
  if (after === null) return `${before} · removed`;
  return before === after ? String(before) : `${before} → ${after}`;
}

function FindingCounts({ label, counts }: { label: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  if (entries.length === 0) return null;
  return (
    <p className="font-mono text-xs text-neutral-500">
      {label}: {entries.map(([rule, n]) => (n > 1 ? `${rule}×${n}` : rule)).join(", ")}
    </p>
  );
}
