import { useEffect, useState } from "react";
import { FindingsList } from "../components/FindingsList";
import { ScoreSummary } from "../components/ScoreSummary";
import { ErrorMessage, Loading } from "../components/StatusMessage";
import { useAnalysis } from "../lib/analysis";
import { analyzeSource } from "../lib/api";
import { EXAMPLE_FILENAME, EXAMPLE_SOURCE } from "../lib/example";
import { GITHUB_URL } from "../lib/links";
import { Link, navigate } from "../lib/router";
import type { AnalysisReport } from "../lib/types";

const CAPABILITIES = [
  ["Static analysis", "64 deterministic rules for dead code, duplicated work, deep nesting, loop inefficiencies, needless abstractions and risky error handling, in Python, JavaScript, TypeScript, C, C++, Java and Go."],
  ["Complexity metrics", "Cyclomatic complexity, nesting, Halstead volume and maintainability, plus Big-O estimates that say “unknown” when the evidence is not there."],
  ["Transparent score", "Seven quality dimensions and a 0–100 score where every deducted point is traced to a finding or a metric. No model invents it."],
  ["CLI and API", "The same engine runs in your terminal, your CI pipeline and this web app, with identical results."],
];

type Preview = { kind: "loading" } | { kind: "ok"; report: AnalysisReport } | { kind: "error"; message: string };

export default function Landing() {
  const [preview, setPreview] = useState<Preview>({ kind: "loading" });
  const { setSource } = useAnalysis();

  useEffect(() => {
    let cancelled = false;
    analyzeSource(EXAMPLE_SOURCE, EXAMPLE_FILENAME)
      .then((report) => !cancelled && setPreview({ kind: "ok", report }))
      .catch((err: Error) => !cancelled && setPreview({ kind: "error", message: err.message }));
    return () => {
      cancelled = true;
    };
  }, []);

  const openInAnalyzer = () => {
    setSource(EXAMPLE_SOURCE, EXAMPLE_FILENAME);
    navigate("/analyze");
  };

  return (
    <div className="mx-auto max-w-7xl px-4">
      <section className="py-20 sm:py-28">
        <p className="font-mono text-xs uppercase tracking-[0.2em] text-neutral-500">Open-source code intelligence</p>
        <h1 className="mt-5 max-w-3xl text-4xl font-semibold tracking-tight sm:text-6xl">
          Your code works. But is it good?
        </h1>
        <p className="mt-6 max-w-2xl text-lg text-neutral-600">
          Detect unnecessary complexity. Find inefficiencies. Build better software.
        </p>
        <div className="mt-10 flex flex-wrap gap-3 text-sm">
          <Link href="/analyze" className="border border-black bg-black px-4 py-2 text-white hover:bg-neutral-800">
            Analyze code
          </Link>
          <Link href="/docs" className="border border-neutral-300 px-4 py-2 hover:border-black">
            Documentation
          </Link>
          <a href={GITHUB_URL} className="border border-neutral-300 px-4 py-2 hover:border-black" target="_blank" rel="noreferrer">
            GitHub
          </a>
        </div>
      </section>

      <section className="grid gap-px border border-neutral-200 bg-neutral-200 sm:grid-cols-2 lg:grid-cols-4" aria-label="Capabilities">
        {CAPABILITIES.map(([title, body]) => (
          <div key={title} className="bg-white p-5">
            <h2 className="font-mono text-sm font-semibold">{title}</h2>
            <p className="mt-2 text-sm text-neutral-600">{body}</p>
          </div>
        ))}
      </section>

      <section className="py-20" aria-labelledby="example-heading">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 id="example-heading" className="text-2xl font-semibold tracking-tight">
              Example analysis
            </h2>
            <p className="mt-2 text-sm text-neutral-600">
              This file is analysed live by the engine each time the page loads. Nothing below is precomputed.
            </p>
          </div>
          <button type="button" onClick={openInAnalyzer} className="border border-neutral-300 px-3 py-1.5 text-sm hover:border-black">
            Open in analyzer →
          </button>
        </div>
        <div className="mt-8 grid border border-neutral-200 lg:grid-cols-2">
          <pre className="max-h-[34rem] overflow-auto border-b border-neutral-200 bg-neutral-50 p-4 font-mono text-xs leading-5 lg:border-b-0 lg:border-r">
            <code>
              {EXAMPLE_SOURCE.split("\n").map((line, i) => (
                <span key={i} className="block">
                  <span className="mr-4 inline-block w-6 select-none text-right text-neutral-400">{i + 1}</span>
                  {line}
                </span>
              ))}
            </code>
          </pre>
          <div className="max-h-[34rem] overflow-auto p-5">
            {preview.kind === "loading" && <Loading label="Analysing…" />}
            {preview.kind === "error" && <ErrorMessage message={preview.message} />}
            {preview.kind === "ok" && preview.report.score && (
              <div className="space-y-8">
                <ScoreSummary score={preview.report.score} />
                <FindingsList findings={preview.report.findings.slice(0, 6)} />
                {preview.report.findings.length > 6 && (
                  <p className="text-sm text-neutral-500">
                    and {preview.report.findings.length - 6} more in the analyzer.
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
