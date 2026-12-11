// Runs both Lab versions in the server's sandbox on identical generated inputs.
// Every number shown is measured; nothing is extrapolated.
import { useState } from "react";
import { benchmarkSources, BROWSER_ENGINE } from "../lib/api";
import type { BenchmarkComparison, BenchRun } from "../lib/types";
import { useHealth } from "../lib/useHealth";
import { ErrorMessage, Loading } from "./StatusMessage";

const SIZE_PRESETS: Record<string, number[]> = {
  small: [100, 300, 1000],
  medium: [100, 1000, 10000],
  large: [1000, 10000, 100000],
};

export function formatDuration(ns: number): string {
  for (const [unit, scale] of [["s", 1e9], ["ms", 1e6], ["µs", 1e3]] as const) {
    if (ns >= scale) return `${(ns / scale).toPrecision(3)} ${unit}`;
  }
  return `${ns.toPrecision(3)} ns`;
}

export function formatBytes(n: number): string {
  if (n >= 1 << 20) return `${(n / (1 << 20)).toPrecision(3)} MB`;
  if (n >= 1 << 10) return `${(n / (1 << 10)).toPrecision(3)} KB`;
  return `${n} B`;
}

interface Props {
  original: string;
  proposed: string;
  functions: string[]; // top-level functions present in both versions
}

export function BenchmarkPanel({ original, proposed, functions }: Props) {
  const health = useHealth();
  const status = health.kind === "ok" ? health.data.benchmarks : null;
  const [fn, setFn] = useState(functions[0] ?? "");
  const [inputKind, setInputKind] = useState("list[int]");
  const [preset, setPreset] = useState("medium");
  const [state, setState] = useState<
    { kind: "idle" } | { kind: "loading" } | { kind: "error"; message: string } | { kind: "ok"; data: BenchmarkComparison; key: string }
  >({ kind: "idle" });

  if (health.kind !== "ok" || !status) return null;
  if (!status.enabled && BROWSER_ENGINE) {
    return (
      <p className="text-xs text-neutral-500">
        Benchmarking runs code, so this in-browser version leaves it out. Run it locally with{" "}
        <code className="font-mono">codeslop bench file.py -F name --against proposed.py</code>.
      </p>
    );
  }
  if (!status.enabled) {
    return (
      <p className="text-xs text-neutral-500">
        Benchmarking is off on this server, because it runs submitted code. Run it locally with{" "}
        <code className="font-mono">codeslop bench file.py -F name --against proposed.py</code>, or set{" "}
        <code className="font-mono">CODESLOP_BENCHMARKS_ENABLED=true</code> on a server you control.
      </p>
    );
  }
  if (functions.length === 0) {
    return <p className="text-sm text-neutral-600">No top-level function exists in both versions, so there is nothing to benchmark.</p>;
  }

  const selected = functions.includes(fn) ? fn : functions[0];
  const sizes = SIZE_PRESETS[preset].filter((n) => n <= status.max_n);
  const key = JSON.stringify([original, proposed, selected, inputKind, sizes]);
  const run = async () => {
    setState({ kind: "loading" });
    try {
      const data = await benchmarkSources({ original, proposed, function: selected, input_kind: inputKind, sizes });
      setState({ kind: "ok", data, key });
    } catch (err) {
      setState({ kind: "error", message: (err as Error).message });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3 text-sm">
        <Field label="Function">
          <select value={selected} onChange={(e) => setFn(e.target.value)} className="border border-neutral-300 bg-white px-2 py-1 font-mono text-xs">
            {functions.map((f) => (
              <option key={f}>{f}</option>
            ))}
          </select>
        </Field>
        <Field label="Called with">
          <select value={inputKind} onChange={(e) => setInputKind(e.target.value)} className="border border-neutral-300 bg-white px-2 py-1 font-mono text-xs">
            {status.input_kinds.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </Field>
        <Field label="Sizes">
          <select value={preset} onChange={(e) => setPreset(e.target.value)} className="border border-neutral-300 bg-white px-2 py-1 font-mono text-xs">
            {Object.entries(SIZE_PRESETS).map(([name, values]) => (
              <option key={name} value={name}>
                {values.filter((n) => n <= status.max_n).map((n) => n.toLocaleString()).join(", ")}
              </option>
            ))}
          </select>
        </Field>
        <button
          type="button"
          onClick={run}
          disabled={state.kind === "loading" || sizes.length === 0}
          className="border border-black px-4 py-1 hover:bg-neutral-100 disabled:cursor-not-allowed disabled:text-neutral-400"
        >
          {state.kind === "loading" ? "Running…" : "Run benchmark"}
        </button>
      </div>
      <p className="text-xs text-neutral-500">
        Both versions run on the server in a separate process with CPU, memory and time limits
        {status.network_isolated ? " and no network access" : ""}. Only the standard library is available. Nothing is
        stored.
      </p>
      {state.kind === "loading" && <Loading label="Measuring both versions…" />}
      {state.kind === "error" && <ErrorMessage message={state.message} />}
      {state.kind === "ok" && <BenchmarkResult data={state.data} stale={state.key !== key} />}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-neutral-500">
      {label}
      {children}
    </label>
  );
}

function RunError({ label, run }: { label: string; run: BenchRun }) {
  if (run.ok || !run.error) return null;
  const e = run.error;
  return (
    <ErrorMessage
      message={`${label}: ${e.error}${e.line ? ` on line ${e.line}` : ""}${e.n !== null && e.n !== undefined ? ` at n=${e.n}` : ""}: ${e.message}`}
    />
  );
}

export function BenchmarkResult({ data, stale }: { data: BenchmarkComparison; stale?: boolean }) {
  const byN = new Map(data.sizes.map((s) => [s.n, s]));
  return (
    <div className={`space-y-4 ${stale ? "opacity-60" : ""}`} data-testid="benchmark-result">
      {stale && <p className="text-xs text-neutral-600">The code or settings changed since this run.</p>}
      <RunError label="Original" run={data.original} />
      <RunError label="Proposed" run={data.proposed} />
      {data.all_outputs_match !== null && (
        <p role="status" className={`border px-3 py-2 text-sm ${data.all_outputs_match ? "border-neutral-300" : "border-black font-semibold"}`}>
          {data.all_outputs_match
            ? "Same output for every generated input."
            : "Outputs differ: the proposal does not behave like the original on these inputs."}
        </p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-left font-mono text-xs">
          <thead className="text-neutral-500">
            <tr className="border-b border-neutral-200">
              <th className="py-1 pr-4 font-normal">n</th>
              <th className="py-1 pr-4 font-normal">original</th>
              <th className="py-1 pr-4 font-normal">proposed</th>
              <th className="py-1 pr-4 font-normal">speedup</th>
              <th className="py-1 pr-4 font-normal">peak memory</th>
              <th className="py-1 font-normal">same output</th>
            </tr>
          </thead>
          <tbody>
            {data.original.results.map((a, i) => {
              const b = data.proposed.results[i];
              const c = byN.get(a.n);
              return (
                <tr key={a.n} className="border-b border-neutral-100">
                  <td className="py-1 pr-4 tabular-nums">{a.n.toLocaleString()}</td>
                  <td className="py-1 pr-4 tabular-nums">{formatDuration(a.median_ns)}</td>
                  <td className="py-1 pr-4 tabular-nums">{b ? formatDuration(b.median_ns) : "–"}</td>
                  <td className="py-1 pr-4 tabular-nums font-semibold">{c?.speedup ? `${c.speedup}×` : "–"}</td>
                  <td className="py-1 pr-4 tabular-nums">
                    {formatBytes(a.peak_memory_bytes)} → {b ? formatBytes(b.peak_memory_bytes) : "–"}
                  </td>
                  <td className="py-1">{c ? (c.outputs_match ? "yes" : "NO") : "–"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <ul className="font-mono text-xs">
        {(["original", "proposed"] as const).map((side) => {
          const g = data[side].growth;
          return g && g.exponent !== null ? (
            <li key={side}>
              observed growth · {side}: time ∝ n<sup>{g.exponent}</sup>
            </li>
          ) : null;
        })}
      </ul>
      <ul className="list-disc space-y-1 pl-5 text-xs text-neutral-500">
        {data.notes.map((n) => (
          <li key={n}>{n}</li>
        ))}
        <li>
          Speedup is original time ÷ proposed time. Medians of {data.original.results[0]?.samples ?? "?"}+ samples per size;
          limits: {formatBytes(data.limits.memory_bytes)} memory, {data.limits.cpu_seconds} s CPU.
          {!data.network_isolated && " Network isolation was not available on this server."}
        </li>
      </ul>
    </div>
  );
}
