import { lazy, Suspense, useMemo, useRef, useState, type ChangeEvent } from "react";
import type { Reveal } from "../components/CodeEditor";
import { FindingsList } from "../components/FindingsList";
import { MetricsPanel } from "../components/MetricsPanel";
import { ScoreSummary } from "../components/ScoreSummary";
import { ErrorMessage, Loading } from "../components/StatusMessage";
import { useAnalysis } from "../lib/analysis";
import { EXAMPLES } from "../lib/example";
import { LANGUAGES, languageFromFilename, languageInfo, PLANNED_LANGUAGES, UPLOAD_EXTENSIONS } from "../lib/languages";
import { Link } from "../lib/router";
import type { Finding, Language } from "../lib/types";
import { useHealth } from "../lib/useHealth";

const CodeEditor = lazy(() => import("../components/CodeEditor"));

export const MAX_UPLOAD_BYTES = 200_000; // matches the API's default CODESLOP_MAX_SOURCE_BYTES

export default function Analyzer() {
  const { source, filename, language, report, analyzedSource, status, error, setSource, setLanguage, run } = useAnalysis();
  const health = useHealth();
  // Until /health answers, every language is offered; a server without the JS/TS parser explains itself on Analyze.
  const supported = health.kind === "ok" ? health.data.supported_languages : LANGUAGES.map((l) => l.id);
  const info = languageInfo(language);
  const [selected, setSelected] = useState<Finding | null>(null);
  const [reveal, setReveal] = useState<Reveal | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const markedLines = useMemo(
    () => (report && analyzedSource === source ? report.findings.map((f) => f.location.line) : []),
    [report, analyzedSource, source],
  );
  const stale = report !== null && analyzedSource !== source;
  const canRun = source.trim().length > 0 && status !== "loading";

  const select = (finding: Finding) => {
    setSelected(finding);
    setReveal({ line: finding.location.line, nonce: Date.now() });
  };

  const onUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    const detected = languageFromFilename(file.name);
    if (!detected || !supported.includes(detected)) {
      const names = LANGUAGES.filter((l) => supported.includes(l.id)).map((l) => l.label).join(", ");
      setUploadError(`${file.name}: only ${names} files are supported so far.`);
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setUploadError(`${file.name} is ${file.size.toLocaleString()} bytes; the limit is ${MAX_UPLOAD_BYTES.toLocaleString()}.`);
      return;
    }
    setUploadError(null);
    setSource(await file.text(), file.name);
  };

  return (
    <div className="grid lg:h-[calc(100vh-3rem-3.25rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="flex min-h-[28rem] flex-col border-b border-neutral-200 lg:border-b-0 lg:border-r" aria-label="Editor">
        <div className="flex flex-wrap items-center gap-2 border-b border-neutral-200 px-3 py-2 text-sm">
          <label className="sr-only" htmlFor="language">
            Language
          </label>
          <select
            id="language"
            className="w-auto border border-neutral-300 bg-white px-2 py-1 font-mono text-xs"
            value={language}
            onChange={(e) => setLanguage(e.target.value as Language)}
          >
            {LANGUAGES.map((lang) => (
              <option key={lang.id} value={lang.id} disabled={!supported.includes(lang.id)}>
                {lang.label}
                {supported.includes(lang.id) ? "" : " (not on this server)"}
              </option>
            ))}
            {PLANNED_LANGUAGES.map((lang) => (
              <option key={lang} disabled>
                {lang} (planned)
              </option>
            ))}
          </select>
          <span className="font-mono text-xs text-neutral-500">{filename ?? `untitled${info.extension}`}</span>
          <div className="ml-auto flex gap-2">
            <button type="button" onClick={() => setSource(EXAMPLES[language].source, EXAMPLES[language].filename)} className="px-2 py-1 text-neutral-600 hover:text-black">
              Example
            </button>
            <button type="button" onClick={() => fileInput.current?.click()} className="border border-neutral-300 px-3 py-1 hover:border-black">
              Upload file
            </button>
            <input
              ref={fileInput}
              type="file"
              accept={UPLOAD_EXTENSIONS.join(",")}
              className="hidden"
              onChange={onUpload}
              data-testid="file-input"
            />
            <button
              type="button"
              onClick={run}
              disabled={!canRun}
              className="border border-black bg-black px-3 py-1 text-white hover:bg-neutral-800 disabled:cursor-not-allowed disabled:border-neutral-300 disabled:bg-neutral-300"
              title="Analyze (Ctrl/⌘ + Enter)"
            >
              {status === "loading" ? "Analyzing…" : "Analyze"}
            </button>
          </div>
        </div>
        {uploadError && (
          <div className="px-3 pt-3">
            <ErrorMessage message={uploadError} />
          </div>
        )}
        <div className="relative flex-1">
          <Suspense fallback={<Loading label="Loading editor…" />}>
            <CodeEditor
              value={source}
              onChange={(value) => setSource(value)}
              language={language}
              markedLines={markedLines}
              reveal={reveal}
              onRun={() => canRun && run()}
            />
          </Suspense>
        </div>
      </section>

      <section className="overflow-y-auto p-5" aria-label="Results" aria-busy={status === "loading"}>
        {status === "error" && error && <ErrorMessage message={error} />}
        {status === "loading" && !report && <Loading label="Analysing…" />}
        {!report && status === "idle" && (
          <div className="text-sm text-neutral-600">
            <p>
              Paste {info.label} code, upload a file or load the example, then press Analyze.
            </p>
            {language !== "python" && (
              <p className="mt-2 text-neutral-500">
                For {info.label}, {""}
                time and space complexity are reported as unknown (Big-O estimation covers Python only so far), and
                rules that rest on Python semantics are skipped.
              </p>
            )}
            <p className="mt-2 text-neutral-500">
              Your code is sent to the Code Slop API for static analysis only. It is never executed or stored.
            </p>
          </div>
        )}
        {report && (
          <div className={`space-y-10 ${status === "loading" ? "opacity-50" : ""}`}>
            {stale && (
              <p className="border border-neutral-300 px-3 py-2 text-xs text-neutral-600">
                The code has changed since this analysis. Press Analyze to refresh.
              </p>
            )}
            {!report.parsed && report.syntax_error && (
              <div className="space-y-2">
                <ErrorMessage
                  message={`Syntax error on line ${report.syntax_error.line ?? "?"}: ${report.syntax_error.message}. Fix it and analyse again.`}
                />
                {report.syntax_error.line && (
                  <button
                    type="button"
                    className="text-sm underline underline-offset-4"
                    onClick={() => setReveal({ line: report.syntax_error!.line!, nonce: Date.now() })}
                  >
                    Go to line {report.syntax_error.line}
                  </button>
                )}
              </div>
            )}
            {report.parsed && report.score && report.metrics && (
              <>
                <div className="flex items-start justify-between gap-4">
                  <ScoreSummary score={report.score} />
                  <div className="flex shrink-0 flex-col items-end gap-2 text-sm">
                    <Link href="/report" className="border border-neutral-300 px-3 py-1.5 hover:border-black">
                      Full report →
                    </Link>
                    {report.language === "python" && (
                      <Link href="/lab" className="text-neutral-600 underline underline-offset-4 hover:text-black">
                        Optimize in Lab
                      </Link>
                    )}
                  </div>
                </div>
                <section aria-labelledby="findings-heading">
                  <h2 id="findings-heading" className="mb-3 text-sm font-semibold">
                    Findings <span className="font-mono font-normal text-neutral-500">{report.findings.length}</span>
                  </h2>
                  <FindingsList findings={report.findings} onSelect={select} selected={selected} />
                  {selected && (
                    <div className="mt-3 border border-neutral-200 p-3 text-sm">
                      <p className="font-semibold">{selected.message}</p>
                      <p className="mt-2 text-neutral-700">
                        <span className="font-mono text-xs text-neutral-500">fix </span>
                        {selected.suggestion}
                      </p>
                      <p className="mt-2 font-mono text-xs text-neutral-500">
                        confidence {Math.round(selected.confidence * 100)}% · {selected.dimension}
                      </p>
                    </div>
                  )}
                </section>
                <section aria-labelledby="metrics-heading">
                  <h2 id="metrics-heading" className="mb-3 text-sm font-semibold">
                    Complexity metrics
                  </h2>
                  <MetricsPanel metrics={report.metrics} />
                </section>
              </>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
