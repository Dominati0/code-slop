// Optimization Lab: put a proposed version next to the current one and let the
// engine judge it. The proposal can be written by hand (no AI needed) or
// requested from the configured AI provider. Nothing is executed or saved to disk.
import { lazy, Suspense, useEffect, useState } from "react";
import { AIGate } from "../components/AIGate";
import { BenchmarkPanel } from "../components/BenchmarkPanel";
import { UnverifiedClaims } from "../components/AIExplanation";
import { ComparisonView } from "../components/ComparisonView";
import { ErrorMessage, Loading } from "../components/StatusMessage";
import { useAnalysis } from "../lib/analysis";
import { compareSources, optimizeSource } from "../lib/api";
import { Link, navigate } from "../lib/router";
import type { AIOptimization, Comparison } from "../lib/types";

const CodeEditor = lazy(() => import("../components/CodeEditor"));
const STORAGE_KEY = "codeslop.lab.v1";

type AINotes = Omit<AIOptimization, "comparison" | "proposed_code">;

interface LabState {
  original: string;
  proposed: string;
  comparison: Comparison | null;
  compared: [string, string] | null; // the exact pair the comparison describes
  ai: AINotes | null;
}

function load(fallback: string): LabState {
  const empty: LabState = { original: fallback, proposed: "", comparison: null, compared: null, ai: null };
  try {
    const saved = sessionStorage.getItem(STORAGE_KEY);
    return saved ? { ...empty, ...(JSON.parse(saved) as Partial<LabState>) } : empty;
  } catch {
    return empty;
  }
}

export default function Lab() {
  const analysis = useAnalysis();
  const [state, setState] = useState<LabState>(() => load(analysis.source));
  const [busy, setBusy] = useState<"compare" | "ai" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // not persisted
    }
  }, [state]);

  const { original, proposed, comparison, compared, ai } = state;
  const stale = comparison !== null && (compared?.[0] !== original || compared?.[1] !== proposed);
  const update = (patch: Partial<LabState>) => setState((s) => ({ ...s, ...patch }));

  const runCompare = async () => {
    setBusy("compare");
    setError(null);
    try {
      const result = await compareSources(original, proposed, analysis.filename);
      update({ comparison: result, compared: [original, proposed] });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const askAI = async () => {
    setBusy("ai");
    setError(null);
    try {
      const { comparison: result, proposed_code: next, ...notes } = await optimizeSource(original, analysis.filename);
      update({ proposed: next, comparison: result, compared: [original, next], ai: notes });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const accept = () => {
    analysis.setSource(proposed);
    setState((s) => ({ ...s, original: proposed, proposed: "", comparison: null, compared: null, ai: null }));
    navigate("/analyze");
  };

  const reject = () => update({ proposed: "", comparison: null, compared: null, ai: null });

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(proposed);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setError("The browser blocked clipboard access. Select the code and copy it manually.");
    }
  };

  const python = analysis.language === "python";
  const canCompare = python && original.trim() !== "" && proposed.trim() !== "" && busy === null;
  const canAccept = comparison !== null && !stale && comparison.validation.parses;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Optimization Lab</h1>
          <p className="mt-1 max-w-2xl text-sm text-neutral-600">
            Write or request a simpler version, then let the engine compare them: syntax, public interface, score,
            findings and complexity. Accepting replaces the code in your analyzer session only, never a file.
          </p>
        </div>
        {analysis.source && analysis.source !== original && (
          <button type="button" onClick={() => update({ original: analysis.source })} className="text-sm underline underline-offset-4">
            Load code from the analyzer
          </button>
        )}
      </header>

      {analysis.language !== "python" && (
        <p className="mt-4 border border-neutral-300 px-3 py-2 text-sm text-neutral-700" role="note">
          The Optimization Lab supports Python only for now. Your analyzer session is set to {analysis.language}, so
          comparison and AI proposals are turned off. Switch the analyzer back to Python to use them.
        </p>
      )}

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <EditorPane label="Original code" value={original} onChange={(v) => update({ original: v })} />
        <EditorPane label="Proposed code" value={proposed} onChange={(v) => update({ proposed: v })} />
      </div>

      <div className="mt-4 flex flex-wrap items-start gap-6">
        <button
          type="button"
          onClick={runCompare}
          disabled={!canCompare}
          className="border border-black bg-black px-4 py-1.5 text-sm text-white hover:bg-neutral-800 disabled:cursor-not-allowed disabled:border-neutral-300 disabled:bg-neutral-300"
        >
          {busy === "compare" ? "Comparing…" : "Compare"}
        </button>
        <div className="max-w-xl flex-1">
          <AIGate>
            {(status) => (
              <button
                type="button"
                onClick={askAI}
                disabled={!python || original.trim() === "" || busy !== null}
                className="border border-black px-4 py-1.5 text-sm hover:bg-neutral-100 disabled:cursor-not-allowed disabled:border-neutral-300 disabled:text-neutral-400"
              >
                {busy === "ai" ? `Waiting for ${status.model}…` : "Ask AI for a proposal"}
              </button>
            )}
          </AIGate>
        </div>
      </div>

      <div className="mt-6 space-y-4" aria-busy={busy !== null}>
        {error && <ErrorMessage message={error} />}
        {busy === "ai" && <Loading label="The AI is writing a proposal. This can take a minute." />}
        {!comparison && !error && busy === null && (
          <p className="text-sm text-neutral-600">
            {original.trim() === "" ? (
              <>
                Start with code in the left editor, or <Link href="/analyze" className="underline underline-offset-4">analyse something first</Link>.
              </>
            ) : (
              "Write a proposed version on the right and press Compare."
            )}
          </p>
        )}
        {comparison && (
          <section aria-label="Comparison" className={`space-y-6 border-t border-neutral-200 pt-6 ${stale ? "opacity-60" : ""}`}>
            {stale && (
              <p className="border border-neutral-300 px-3 py-2 text-xs text-neutral-600">
                The code changed since this comparison. Press Compare to refresh.
              </p>
            )}
            {ai && <AINotesView notes={ai} />}
            <div className="flex flex-wrap gap-2 text-sm">
              <button type="button" onClick={accept} disabled={!canAccept} className="border border-black bg-black px-3 py-1.5 text-white hover:bg-neutral-800 disabled:cursor-not-allowed disabled:border-neutral-300 disabled:bg-neutral-300">
                Accept into analyzer
              </button>
              <button type="button" onClick={copy} disabled={!proposed} className="border border-neutral-300 px-3 py-1.5 hover:border-black disabled:text-neutral-400">
                {copied ? "Copied" : "Copy proposed code"}
              </button>
              <button type="button" onClick={reject} className="border border-neutral-300 px-3 py-1.5 hover:border-black">
                Reject
              </button>
            </div>
            <ComparisonView comparison={comparison} />
            {!stale && comparison.validation.parses && (
              <section aria-labelledby="bench-heading" className="space-y-3 border-t border-neutral-200 pt-6">
                <h3 id="bench-heading" className="text-sm font-semibold">
                  Measure it
                </h3>
                <BenchmarkPanel original={original} proposed={proposed} functions={sharedFunctions(comparison)} />
              </section>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

function EditorPane({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <section className="flex h-[26rem] flex-col border border-neutral-200">
      <h2 className="border-b border-neutral-200 px-3 py-1.5 font-mono text-xs text-neutral-500">{label}</h2>
      <div className="relative flex-1">
        <Suspense fallback={<Loading label="Loading editor…" />}>
          <CodeEditor value={value} onChange={onChange} ariaLabel={label} />
        </Suspense>
      </div>
    </section>
  );
}

function AINotesView({ notes }: { notes: AINotes }) {
  return (
    <div className="border border-neutral-200 p-4 text-sm">
      <p className="font-mono text-xs uppercase tracking-widest text-neutral-500">
        AI proposal · {notes.provider} · {notes.model}
      </p>
      <p className="mt-2">{notes.summary}</p>
      {notes.changes.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-neutral-700">
          {notes.changes.map((c, i) => (
            <li key={i}>
              {c.description}
              {c.finding_ids.length > 0 && <span className="font-mono text-xs text-neutral-500"> · findings {c.finding_ids.join(", ")}</span>}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-neutral-700">
        <span className="font-semibold">Claimed effect. </span>
        {notes.expected_effects}
      </p>
      <UnverifiedClaims claims={notes.unverified_claims} />
      <p className="mt-2 text-xs text-neutral-500">
        These are the model’s claims. The engine’s comparison below is what Code Slop actually checked.
      </p>
    </div>
  );
}

/** Top-level functions (no methods) present in both versions. */
function sharedFunctions(c: Comparison): string[] {
  const names = (r: Comparison["original"]) =>
    new Set((r.metrics?.functions ?? []).map((f) => f.qualified_name).filter((n) => !n.includes(".")));
  const after = names(c.proposed);
  return [...names(c.original)].filter((n) => after.has(n));
}
