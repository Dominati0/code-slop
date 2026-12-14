// Slop vs clean, side by side. Issue lines light up in coral, then the rewrite's changed lines in green.
// The rewrite is by hand; the numbers and marks come from the engine's live comparison of the two.
import { ArrowRight } from "lucide-react";
import { useRef, useState } from "react";
import { formatNotation } from "../../lib/bigo";
import { formatScore } from "../../lib/format";
import { CLEAN_SOURCE, SLOP_SOURCE, type Live } from "../../lib/showcase";
import type { Comparison as ComparisonData } from "../../lib/types";
import { Reveal, useInView } from "../ui/Reveal";
import { Spark } from "../ui/Spark";
import { CodeBlock, type Mark } from "./CodeBlock";

export function Comparison({ live }: { live: Live<ComparisonData> }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, "0px 0px -25% 0px");
  const [side, setSide] = useState<"slop" | "clean">("slop");
  const data = live.kind === "ok" ? live.data : null;
  const show = seen && data !== null;

  const slopMarks = new Map<number, Mark>();
  const slopNotes = new Map<number, string>();
  for (const f of data?.original.findings ?? []) {
    slopMarks.set(f.location.line, "slop");
    if (!slopNotes.has(f.location.line)) slopNotes.set(f.location.line, f.name);
  }
  const cleanMarks = new Map<number, Mark>();
  const cleanNotes = new Map<number, string>();
  for (const line of data?.diff ?? []) if (line.kind === "added" && line.proposed_line) cleanMarks.set(line.proposed_line, "clean");
  for (const f of data?.proposed.findings ?? []) {
    cleanMarks.set(f.location.line, "slop");
    cleanNotes.set(f.location.line, f.name);
  }
  const process = data?.functions.find((f) => f.qualified_name === "process");
  const before = data?.original;
  const after = data?.proposed;

  return (
    <section className="relative border-t border-line bg-surface" aria-labelledby="compare-heading">
      <div className="mx-auto max-w-6xl px-5 py-24">
        <Reveal>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">Slop vs clean</p>
          <h2 id="compare-heading" className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-[34px] sm:leading-[1.15]">
            Same job. Less code. A better complexity class.
          </h2>
          <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-muted">
            The clean version is a rewrite by hand. The marks and numbers are the engine's live comparison of the two files.
          </p>
        </Reveal>

        <div ref={ref} className="mt-12">
          {/* metrics strip */}
          <div className="grid grid-cols-2 overflow-hidden rounded-t-xl border border-line bg-raised sm:grid-cols-4">
            <Delta label="Quality score" from={before?.score ? formatScore(before.score.overall) : null} to={after?.score ? formatScore(after.score.overall) : null} show={show} />
            <Delta label="Issues" from={before ? String(before.findings.length) : null} to={after ? String(after.findings.length) : null} show={show} />
            <Delta label="process() time" from={process?.time_before ? formatNotation(process.time_before) : null} to={process?.time_after ? formatNotation(process.time_after) : null} show={show} />
            <Delta label="Code lines" from={before?.metrics ? String(before.metrics.code_lines) : null} to={after?.metrics ? String(after.metrics.code_lines) : null} show={show} />
          </div>

          {/* mobile switch */}
          <div className="flex border-x border-line bg-raised md:hidden" role="tablist">
            {(["slop", "clean"] as const).map((s) => (
              <button
                key={s}
                type="button"
                role="tab"
                aria-selected={side === s}
                onClick={() => setSide(s)}
                className={`flex-1 border-t border-line py-2 text-[13px] ${side === s ? (s === "slop" ? "text-slop" : "text-clean") : "text-muted"}`}
              >
                {s === "slop" ? "Slop code" : "Clean code"}
              </button>
            ))}
          </div>

          <div className="grid overflow-hidden rounded-b-xl border border-t-0 border-line bg-raised md:grid-cols-2">
            <div className={`border-line md:block md:border-r ${side === "slop" ? "block" : "hidden"}`}>
              <PaneHeader tone="slop" title="Slop code" sub={before ? `${before.findings.length} issues` : ""} />
              <CodeBlock source={SLOP_SOURCE} marks={slopMarks} notes={slopNotes} show={show} stagger={110} />
            </div>
            <div className={`relative md:block ${side === "clean" ? "block" : "hidden"}`}>
              <PaneHeader tone="clean" title="Clean code" sub={after ? `${after.findings.length} issue${after.findings.length === 1 ? "" : "s"} left` : ""} />
              <div className={`transition-[opacity,filter] duration-700 ${show ? "opacity-100 blur-0" : "opacity-40 blur-[1px]"}`} style={{ transitionDelay: show ? "900ms" : "0ms" }}>
                <CodeBlock source={CLEAN_SOURCE} marks={cleanMarks} notes={cleanNotes} show={show} stagger={70} />
              </div>
            </div>
          </div>
          {live.kind === "loading" && (
            <p className="mt-3 flex items-center gap-2 font-mono text-xs text-muted">
              <Spark size={11} state="working" /> Comparing both versions…
            </p>
          )}
          {data && (
            <p className="mt-3 font-mono text-[11px] text-faint">
              validation: parses ✓ · {data.validation.interface_preserved ? "interface preserved" : data.validation.interface_changes.join("; ")} · behaviour not executed
            </p>
          )}
        </div>
      </div>
    </section>
  );
}

function PaneHeader({ tone, title, sub }: { tone: "slop" | "clean"; title: string; sub: string }) {
  return (
    <div className="flex items-center gap-2.5 border-b border-line px-4 py-2.5">
      <span className={`h-2 w-2 rounded-full ${tone === "slop" ? "bg-slop" : "bg-clean"}`} />
      <span className="text-[13px] font-medium">{title}</span>
      <span className={`ml-auto font-mono text-[11px] ${tone === "slop" ? "text-slop" : "text-clean"}`}>{sub}</span>
    </div>
  );
}

function Delta({ label, from, to, show }: { label: string; from: string | null; to: string | null; show: boolean }) {
  return (
    <div className="border-b border-r border-line px-4 py-3.5 last:border-r-0 sm:border-b-0 [&:nth-child(2)]:border-r-0 sm:[&:nth-child(2)]:border-r">
      <p className="text-[11px] text-faint">{label}</p>
      <p className="mt-1 flex items-center gap-2 font-mono text-[15px] tabular-nums">
        <span className="text-slop">{from ?? "…"}</span>
        <ArrowRight size={12} className="text-faint" />
        <span className={`text-clean transition-opacity duration-500 ${show ? "opacity-100" : "opacity-0"}`} style={{ transitionDelay: "1100ms" }}>
          {to ?? "…"}
        </span>
      </p>
    </div>
  );
}
