// The five feature sections. Each visual is driven by the engine's live output for the showcase file.
import { Check, CloudOff, HardDrive, Laptop } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BROWSER_ENGINE, engineDownloads } from "../../lib/api";
import { formatNotation, operations, parseOrder } from "../../lib/bigo";
import { formatScore } from "../../lib/format";
import { useShowcaseFix, useShowcaseLesson, type Live } from "../../lib/showcase";
import type { Comparison, LessonLanguage } from "../../lib/types";
import { useMethodology } from "../../lib/useMethodology";
import { DiffView } from "../DiffView";
import { Reveal, useInView } from "../ui/Reveal";
import { SeverityTag } from "../ui/Severity";
import { Spark } from "../ui/Spark";

export function Features({ live }: { live: Live<Comparison> }) {
  // The fix plan and lesson are asked for only after the comparison, so the hero is answered first.
  const ready = live.kind === "ok";
  return (
    <section id="features" className="scroll-mt-16 border-t border-line">
      <div className="mx-auto max-w-6xl px-5 pb-8 pt-24">
        <Reveal>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">Features</p>
          <h2 className="mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-[34px] sm:leading-[1.15]">Five things it does, each shown with its real output.</h2>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-muted">
            The panels below are not screenshots. They are computed by the engine, from the same <span className="font-mono text-[13px]">orders.py</span>, while you read.
          </p>
        </Reveal>
      </div>
      <FeatureRow
        index="01"
        title="Intelligent code analysis"
        body="64 deterministic rules across seven quality dimensions catch dead code, duplicated work, hidden quadratic loops, needless abstraction and risky error handling. Every finding points at a line and carries its evidence."
        facts={["Python, JavaScript, TypeScript, C, C++, Java, Go", "Confidence and severity on every finding", "A 0–100 score where each deducted point is traced"]}
        visual={<AnalysisVisual live={live} />}
      />
      <FeatureRow
        flip
        index="02"
        title="Big-O complexity analysis"
        body="Time and space complexity are estimated per function, from loops, calls and container operations. When the code does not prove a bound, the answer is unknown, with the reason, rather than a guess."
        facts={["Per-function time and space", "Reasons listed for every estimate", "Says unknown instead of guessing"]}
        visual={<BigOVisual live={live} />}
      />
      <FeatureRow
        index="03"
        title="Automated code fixing"
        body="The --fix command repairs only what is mechanical and safe, then re-analyses the result. A fix counts as done only when its finding is gone; if the fixed code stops parsing, nothing is changed."
        facts={["Python, C and C++", "Every fix verified by re-analysis", "--prove measures the speedup in the CLI"]}
        visual={<FixVisual enabled={ready} />}
      />
      <FeatureRow
        flip
        index="04"
        title="Offline-first processing"
        body={
          BROWSER_ENGINE
            ? "On this site the engine runs inside your browser as WebAssembly. Your code is analysed in this tab and never uploaded. In the terminal it needs no network, no account and no API key."
            : "The engine is a local Python package: it needs no network, no account and no API key. AI explanations are optional and off unless the server is configured for them."
        }
        facts={["No API key, no sign-up", "Static: your code is read, never executed", "Optional AI only when you configure it"]}
        visual={<OfflineVisual ready={ready} />}
      />
      <FeatureRow
        index="05"
        title="Educational explanations"
        body="Each finding explains why it matters and what to do instead. Learning mode adds the idea behind the rule and a small exercise with its answer, in English or Bahasa Indonesia."
        facts={["Why it matters, for every rule", "Exercises with answers (--learn)", "English and Bahasa Indonesia"]}
        visual={<LessonVisual enabled={ready} />}
      />
    </section>
  );
}

function FeatureRow({ index, title, body, facts, visual, flip = false }: { index: string; title: string; body: ReactNode; facts: string[]; visual: ReactNode; flip?: boolean }) {
  return (
    <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 md:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] md:gap-16 md:py-20">
      <Reveal className={flip ? "md:order-2" : ""}>
        <p className="font-mono text-xs text-faint">{index}</p>
        <h3 className="mt-3 text-2xl font-semibold tracking-tight">{title}</h3>
        <p className="mt-3 text-[15px] leading-relaxed text-muted">{body}</p>
        <ul className="mt-6 space-y-2 border-t border-line pt-5 text-[13px] text-soft">
          {facts.map((f) => (
            <li key={f} className="flex items-center gap-2.5">
              <span className="h-px w-3 bg-line-strong" />
              {f}
            </li>
          ))}
        </ul>
      </Reveal>
      <Reveal delay={120} className={flip ? "md:order-1" : ""}>
        {visual}
      </Reveal>
    </div>
  );
}

function Panel({ children, label, className = "" }: { children: ReactNode; label: string; className?: string }) {
  return (
    <div className={`shadow-panel overflow-hidden rounded-xl border border-line bg-raised ${className}`}>
      <div className="flex items-center gap-2 border-b border-line bg-surface px-4 py-2 font-mono text-[10.5px] text-faint">
        <span className="h-1.5 w-1.5 rounded-full bg-line-strong" />
        {label}
      </div>
      {children}
    </div>
  );
}

function Waiting({ label = "Waiting for the engine…" }: { label?: string }) {
  return (
    <div className="flex h-56 items-center justify-center gap-2 font-mono text-xs text-muted">
      <Spark size={12} state="working" /> {label}
    </div>
  );
}

function Failed({ message }: { message: string }) {
  return <div className="flex h-56 items-center justify-center px-6 text-center text-xs text-slop">{message}</div>;
}

// ── 01 ───────────────────────────────────────────────────────────────────────────────────────────

function AnalysisVisual({ live }: { live: Live<Comparison> }) {
  const methodology = useMethodology();
  if (live.kind === "loading") return <Panel label="finding">{<Waiting />}</Panel>;
  if (live.kind === "error") return <Panel label="finding">{<Failed message={live.message} />}</Panel>;
  const f = live.data.original.findings.find((x) => x.rule_id === "CS008") ?? live.data.original.findings[0];
  if (!f) return null;
  const rule = methodology.kind === "ok" ? methodology.data.rules.find((r) => r.rule_id === f.rule_id) : undefined;
  return (
    <Panel label={`orders.py · line ${f.location.line}`}>
      <div className="space-y-4 p-5 text-[13px] leading-relaxed">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <SeverityTag severity={f.severity} />
          <span className="font-mono text-[11px] text-faint">
            {f.rule_id} · {f.dimension} · confidence {Math.round(f.confidence * 100)}%
          </span>
        </div>
        <p className="text-[15px] font-medium text-fg">{f.message}</p>
        <pre className="cs-scroll overflow-x-auto rounded-md border border-line bg-surface px-3 py-2 font-mono text-xs">
          <span className="mr-3 text-slop">{f.location.line}</span>
          {f.evidence}
        </pre>
        {rule && (
          <p className="text-soft">
            <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Why it matters · </span>
            {rule.rationale}
          </p>
        )}
        <p className="text-fg">
          <span className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Suggestion · </span>
          {f.suggestion}
        </p>
      </div>
    </Panel>
  );
}

// ── 02 ───────────────────────────────────────────────────────────────────────────────────────────

const CURVES: { label: string; f: (n: number) => number }[] = [
  { label: "O(1)", f: () => 1 },
  { label: "O(log n)", f: (n) => Math.log2(n) },
  { label: "O(n)", f: (n) => n },
  { label: "O(n log n)", f: (n) => n * Math.log2(n) },
  { label: "O(n²)", f: (n) => n * n },
];

function BigOVisual({ live }: { live: Live<Comparison> }) {
  const ref = useRef<HTMLDivElement>(null);
  const drawn = useInView(ref);
  return <div ref={ref}>{live.kind === "loading" ? <Panel label="complexity">{<Waiting />}</Panel> : live.kind === "error" ? <Panel label="complexity">{<Failed message={live.message} />}</Panel> : <BigOChart data={live.data} drawn={drawn} />}</div>;
}

function BigOChart({ data, drawn }: { data: Comparison; drawn: boolean }) {
  const fn = data.functions.find((x) => x.qualified_name === "process") ?? data.functions[0];
  const before = parseOrder(fn?.time_before);
  const after = parseOrder(fn?.time_after);
  const W = 400;
  const H = 200;
  const N = 16;
  const maxY = N * Math.log2(N) * 1.25; // n² leaves the chart early, n log n stays inside
  const y = (v: number) => H - (Math.min(v, maxY) / maxY) * H;
  // each curve stops where it leaves the top of the chart
  const path = (f: (n: number) => number) => {
    const pts: string[] = [];
    for (let i = 0; i <= 240; i++) {
      const n = 1 + (i / 240) * (N - 1);
      pts.push(`${i === 0 ? "M" : "L"}${(((n - 1) / (N - 1)) * W).toFixed(1)},${y(f(n)).toFixed(1)}`);
      if (f(n) >= maxY) break;
    }
    return pts.join(" ");
  };
  const tone = (label: string) =>
    before && fn?.time_before && label === formatNotation(fn.time_before) ? "slop" : after && fn?.time_after && label === formatNotation(fn.time_after) ? "clean" : null;
  // label positions: where each curve leaves the chart (top) or ends (right), spaced so they never overlap
  const exitX = (f: (n: number) => number) => {
    for (let n = 1; n <= N; n += 0.05) if (f(n) >= maxY) return ((n - 1) / (N - 1)) * W;
    return null;
  };
  const labels = CURVES.map((c) => {
    const x = exitX(c.f);
    return { ...c, x: x === null ? W + 8 : x + 8, y: x === null ? Math.max(8, y(c.f(N)) + 4) : 8, top: x !== null };
  });
  const side = labels.filter((l) => !l.top);
  for (let i = side.length - 2; i >= 0; i--) side[i].y = Math.max(side[i].y, side[i + 1].y + 13);
  for (let i = 1; i < side.length; i++) side[i].y = Math.min(side[i].y, side[i - 1].y - 13);
  const n = 10_000;
  return (
    <Panel label="complexity · process()">
      <div className="p-5">
        <svg viewBox={`-4 -6 ${W + 84} ${H + 26}`} className="w-full" role="img" aria-label="Growth curves for common complexity classes">
          {[0.25, 0.5, 0.75].map((t) => (
            <line key={t} x1={0} y1={H * t} x2={W} y2={H * t} className="stroke-line" strokeWidth={1} strokeDasharray="2 4" />
          ))}
          <line x1={0} y1={H} x2={W} y2={H} className="stroke-line-strong" strokeWidth={1} />
          <line x1={0} y1={0} x2={0} y2={H} className="stroke-line-strong" strokeWidth={1} />
          {CURVES.map((c, i) => {
            const t = tone(c.label);
            return (
              <path
                key={c.label}
                d={path(c.f)}
                fill="none"
                pathLength={1}
                strokeWidth={t ? 2.25 : 1.25}
                strokeLinecap="round"
                className={t === "slop" ? "stroke-slop" : t === "clean" ? "stroke-clean" : "stroke-faint"}
                strokeOpacity={t ? 1 : 0.55}
                strokeDasharray={1}
                strokeDashoffset={drawn ? 0 : 1}
                style={{ transition: `stroke-dashoffset 1.4s cubic-bezier(.2,.7,.2,1) ${i * 140}ms` }}
              />
            );
          })}
          {labels.map((l) => {
            const t = tone(l.label);
            return (
              <text key={l.label} x={l.x} y={l.y} className={`font-mono text-[11px] ${t === "slop" ? "fill-slop" : t === "clean" ? "fill-clean" : "fill-faint"}`}>
                {l.label}
              </text>
            );
          })}
          <text x={W} y={H + 17} textAnchor="end" className="fill-faint font-mono text-[10px]">
            input size n →
          </text>
          <text x={6} y={10} className="fill-faint font-mono text-[10px]">
            steps
          </text>
        </svg>
        {fn && before && after && (
          <div className="mt-4 grid grid-cols-2 divide-x divide-line rounded-md border border-line font-mono text-xs">
            <div className="px-3 py-2.5">
              <p className="text-[10.5px] text-faint">sloppy version</p>
              <p className="mt-0.5 text-sm text-slop">{formatNotation(fn.time_before!)}</p>
              <p className="mt-1 text-[11px] text-muted">≈ {operations(before, n).toLocaleString()} steps</p>
            </div>
            <div className="px-3 py-2.5">
              <p className="text-[10.5px] text-faint">clean version</p>
              <p className="mt-0.5 text-sm text-clean">{formatNotation(fn.time_after!)}</p>
              <p className="mt-1 text-[11px] text-muted">≈ {operations(after, n).toLocaleString()} steps</p>
            </div>
          </div>
        )}
        <p className="mt-2 text-[11px] text-faint">Steps for n = 10,000 orders, from the estimated class. An order of magnitude, not a measurement.</p>
      </div>
    </Panel>
  );
}

// ── 03 ───────────────────────────────────────────────────────────────────────────────────────────

function FixVisual({ enabled }: { enabled: boolean }) {
  const live = useShowcaseFix(enabled);
  if (live.kind === "loading") return <Panel label="codeslop analyze orders.py --fix">{<Waiting />}</Panel>;
  if (live.kind === "error") return <Panel label="codeslop analyze orders.py --fix">{<Failed message={live.message} />}</Panel>;
  const plan = live.data;
  const fixes = plan.applied.filter((f) => !f.support);
  return (
    <Panel label="codeslop analyze orders.py --fix">
      <div className="space-y-4 p-5">
        {plan.comparison && <DiffView diff={plan.comparison.diff} context={1} labels={["before", "after --fix"]} />}
        <ul className="space-y-2 text-[13px]">
          {fixes.map((f, i) => (
            <li key={i} className="flex gap-2.5">
              <Check size={14} className={`mt-0.5 shrink-0 ${f.resolved ? "text-clean" : "text-faint"}`} />
              <span>
                <span className="text-fg">{f.title}</span>
                <span className="ml-2 font-mono text-[11px] text-faint">
                  {f.rule_id} · {f.resolved ? "finding gone after re-analysis" : "not confirmed"}
                </span>
                {f.note && <span className="mt-0.5 block text-xs text-muted">{f.note}</span>}
              </span>
            </li>
          ))}
        </ul>
        {plan.score_before !== null && plan.score_after !== null && (
          <p className="flex items-center gap-3 border-t border-line pt-3 font-mono text-xs text-muted">
            score <span className="text-soft">{formatScore(plan.score_before)}</span> → <span className="text-clean">{formatScore(plan.score_after)}</span>
            <span className="ml-auto text-faint">the rest keep a written suggestion</span>
          </p>
        )}
      </div>
    </Panel>
  );
}

// ── 04 ───────────────────────────────────────────────────────────────────────────────────────────

interface Loaded {
  name: string;
  bytes: number;
}

/** What the engine's worker downloaded, from its own resource timing (the main page cannot see a worker's). */
function useEngineDownloads(ready: boolean): Loaded[] | null {
  const [files, setFiles] = useState<Loaded[] | null>(null);
  useEffect(() => {
    if (!ready || !BROWSER_ENGINE) return;
    let cancelled = false;
    engineDownloads()
      .then((entries) =>
        !cancelled &&
        setFiles(
          entries
            .filter((e) => e.name.includes("/browser-engine/"))
            .map((e) => ({ name: e.name.split("/browser-engine/")[1], bytes: e.bytes }))
            .filter((e) => /\.(wasm|zip|mjs)$/.test(e.name)),
        ),
      )
      .catch(() => !cancelled && setFiles([]));
    return () => {
      cancelled = true;
    };
  }, [ready]);
  return files;
}

function OfflineVisual({ ready }: { ready: boolean }) {
  const files = useEngineDownloads(ready);
  const total = (files ?? []).reduce((n, f) => n + f.bytes, 0);
  return (
    <Panel label={BROWSER_ENGINE ? "what this page downloaded to analyse code" : "where your code goes"}>
      <div className="p-5">
        <div className="grid grid-cols-3 gap-px overflow-hidden rounded-md border border-line bg-line text-center">
          {[
            { icon: Laptop, label: BROWSER_ENGINE ? "This tab" : "Your machine", sub: "parse + analyse" },
            { icon: HardDrive, label: "No storage", sub: "nothing is kept" },
            { icon: CloudOff, label: "No upload", sub: "0 bytes of code sent" },
          ].map(({ icon: Icon, label, sub }) => (
            <div key={label} className="bg-raised px-2 py-4">
              <Icon size={16} strokeWidth={1.5} className="mx-auto text-soft" />
              <p className="mt-2 text-[12.5px] text-fg">{label}</p>
              <p className="text-[11px] text-faint">{sub}</p>
            </div>
          ))}
        </div>
        {BROWSER_ENGINE ? (
          <div className="mt-4 font-mono text-[11.5px]">
            {files === null || files.length === 0 ? (
              <p className="flex items-center gap-2 text-muted">
                {files === null ? <><Spark size={11} state="working" /> loading the engine…</> : "No download details available in this browser."}
              </p>
            ) : (
              <ul className="space-y-1">
                {files.slice(0, 7).map((f) => (
                  <li key={f.name} className="flex justify-between gap-4 text-muted">
                    <span className="truncate">
                      <span className="text-clean">GET</span> {f.name}
                    </span>
                    <span className="text-faint">{f.bytes ? `${(f.bytes / 1e6).toFixed(2)} MB` : "cached"}</span>
                  </li>
                ))}
                <li className="mt-2 flex justify-between border-t border-line pt-2 text-soft">
                  <span>engine total{total ? "" : " (from cache)"}</span>
                  <span>{total ? `${(total / 1e6).toFixed(1)} MB` : "—"}</span>
                </li>
              </ul>
            )}
            <p className="mt-3 text-[11px] leading-relaxed text-faint">Read live from the engine's resource timing in this tab. These are downloads of the engine itself; no request carries your code.</p>
          </div>
        ) : (
          <pre className="mt-4 overflow-x-auto rounded-md border border-line bg-surface px-3 py-2 font-mono text-[11.5px] text-soft">
            {"$ codeslop analyze src/ --watch\n  # no network, no key, re-checks on every save"}
          </pre>
        )}
      </div>
    </Panel>
  );
}

// ── 05 ───────────────────────────────────────────────────────────────────────────────────────────

function LessonVisual({ enabled }: { enabled: boolean }) {
  const [lang, setLang] = useState<LessonLanguage>("en");
  const [answer, setAnswer] = useState(false);
  const live = useShowcaseLesson(lang, enabled);
  const toggle = (
    <div className="ml-auto flex rounded border border-line p-0.5" role="group" aria-label="Lesson language">
      {(["en", "id"] as const).map((l) => (
        <button key={l} type="button" onClick={() => setLang(l)} aria-pressed={lang === l} className={`rounded-sm px-1.5 uppercase ${lang === l ? "bg-fg text-bg" : "hover:text-fg"}`}>
          {l}
        </button>
      ))}
    </div>
  );
  return (
    <div className="shadow-panel overflow-hidden rounded-xl border border-line bg-raised">
      <div className="flex items-center gap-2 border-b border-line bg-surface px-4 py-1.5 font-mono text-[10.5px] text-faint">
        <Spark size={10} />
        codeslop analyze orders.py --learn --lang {lang}
        {toggle}
      </div>
      {live.kind === "loading" && <Waiting label="Loading the lesson…" />}
      {live.kind === "error" && <Failed message={live.message} />}
      {live.kind === "ok" && live.data && (
        <div key={lang} className="cs-rise space-y-4 p-5 text-[13px] leading-relaxed">
          <div>
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">{lang === "id" ? "Konsep" : "The idea"} · {live.data.rule_id}</p>
            <p className="mt-1.5 text-soft">{live.data.concept.replace(/\*/g, "")}</p>
          </div>
          <div>
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">{lang === "id" ? "Latihan" : "Exercise"}</p>
            <p className="mt-1.5 text-soft">{live.data.task}</p>
            <pre className="cs-scroll mt-2 overflow-x-auto rounded-md border border-line bg-surface px-3 py-2 font-mono text-xs leading-5">{answer ? live.data.answer : live.data.exercise}</pre>
            <button type="button" onClick={() => setAnswer((a) => !a)} className="mt-2 text-xs text-muted underline-offset-2 hover:text-fg hover:underline">
              {answer ? (lang === "id" ? "Lihat soal" : "Show exercise") : lang === "id" ? "Lihat jawaban" : "Show answer"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
