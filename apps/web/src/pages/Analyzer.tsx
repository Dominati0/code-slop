import { FileCode2, FolderOpen, Play, RotateCcw, Sparkles, Wrench } from "lucide-react";
import { lazy, Suspense, useMemo, useRef, useState, type ChangeEvent } from "react";
import { ComplexityTab } from "../components/analyzer/ComplexityTab";
import { FixesTab } from "../components/analyzer/FixesTab";
import { IssuesTab } from "../components/analyzer/IssuesTab";
import { defaultLessonLanguage, LearnTab } from "../components/analyzer/LearnTab";
import { QualityTab } from "../components/analyzer/QualityTab";
import type { Reveal } from "../components/CodeEditor";
import { button } from "../components/ui/button";
import { Spark } from "../components/ui/Spark";
import { useAnalysis } from "../lib/analysis";
import { BROWSER_ENGINE, fixSource } from "../lib/api";
import { EXAMPLES } from "../lib/example";
import { FIXABLE_LANGUAGES } from "../lib/fixable";
import { formatScore } from "../lib/format";
import { useHistory } from "../lib/history";
import { LANGUAGES, languageFromFilename, languageInfo, UPLOAD_EXTENSIONS } from "../lib/languages";
import { Link } from "../lib/router";
import type { AnalysisReport, Finding, FixPlan, Language, LessonLanguage, RuleInfo } from "../lib/types";
import { useHealth } from "../lib/useHealth";
import { useMethodology } from "../lib/useMethodology";

const CodeEditor = lazy(() => import("../components/CodeEditor"));

export const MAX_UPLOAD_BYTES = 200_000; // matches the API's default CODESLOP_MAX_SOURCE_BYTES

type Tab = "issues" | "complexity" | "quality" | "improve" | "learn";
const TABS: { id: Tab; label: string }[] = [
  { id: "issues", label: "Issues" },
  { id: "complexity", label: "Complexity" },
  { id: "quality", label: "Quality" },
  { id: "improve", label: "Improvements" },
  { id: "learn", label: "Explain" },
];

export default function Analyzer() {
  const { source, filename, language, report, analyzedSource, status, error, setSource, setLanguage, run, reset } = useAnalysis();
  const health = useHealth();
  const methodology = useMethodology();
  const history = useHistory();
  // Until /health answers, every language is offered; a server without a Tree-sitter parser explains itself on Analyze.
  const supported = health.kind === "ok" ? health.data.supported_languages : LANGUAGES.map((l) => l.id);
  const info = languageInfo(language);
  const [tab, setTab] = useState<Tab>("issues");
  const [selected, setSelected] = useState<Finding | null>(null);
  const [reveal, setReveal] = useState<Reveal | null>(null);
  const [cursor, setCursor] = useState<[number, number]>([1, 1]);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [fix, setFix] = useState<{ plan: FixPlan | null; for: string | null; busy: boolean; error: string | null }>({
    plan: null,
    for: null,
    busy: false,
    error: null,
  });
  const [lessonLang, setLessonLang] = useState<LessonLanguage>(defaultLessonLanguage);
  const fileInput = useRef<HTMLInputElement>(null);

  const rules = useMemo(
    () => new Map<string, RuleInfo>(methodology.kind === "ok" ? methodology.data.rules.map((r) => [r.rule_id, r]) : []),
    [methodology],
  );
  const current = report && analyzedSource === source;
  const markedLines = useMemo(() => (report && current ? report.findings.map((f) => f.location.line) : []), [report, current]);
  const stale = report !== null && !current;
  const canRun = source.trim().length > 0 && status !== "loading";
  const fixable = FIXABLE_LANGUAGES.includes(language);
  const loading = status === "loading";

  const goTo = (line: number) => setReveal({ line, nonce: Date.now() });
  const select = (finding: Finding) => {
    setSelected((s) => (s === finding ? null : finding));
    goTo(finding.location.line);
  };

  const analyze = () => {
    if (!canRun) return;
    setSelected(null);
    void run();
  };

  const planFixes = async () => {
    setTab("improve");
    setFix({ plan: null, for: source, busy: true, error: null });
    try {
      const plan = await fixSource(source, filename, language);
      setFix({ plan, for: source, busy: false, error: null });
    } catch (err) {
      setFix({ plan: null, for: null, busy: false, error: (err as Error).message });
    }
  };

  const applyFixes = () => {
    if (!fix.plan) return;
    const next = fix.plan.fixed;
    setFix({ plan: null, for: null, busy: false, error: null });
    setSelected(null);
    void run(next);
  };

  const onReset = () => {
    reset();
    setSelected(null);
    setFix({ plan: null, for: null, busy: false, error: null });
    setUploadError(null);
  };

  const loadExample = (lang: Language) => {
    setSource(EXAMPLES[lang].source, EXAMPLES[lang].filename);
    setFix({ plan: null, for: null, busy: false, error: null });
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

  const previous = useMemo(() => {
    if (!report?.filename || !report.score) return null;
    const [, ...older] = history;
    return older.find((e) => e.filename === report.filename && e.language === report.language && e.score !== null) ?? null;
  }, [history, report]);

  const lineCount = source.length === 0 ? 0 : source.split("\n").length;

  return (
    <div className="flex min-h-[calc(100vh-5.5rem)] flex-col md:h-screen md:min-h-0">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-bg px-3 py-2">
        <div className="flex min-w-0 items-center gap-2 rounded-md border border-line bg-surface py-1 pl-2 pr-1">
          <FileCode2 size={14} className="shrink-0 text-muted" />
          <span className="max-w-[11rem] truncate font-mono text-xs" title={filename ?? undefined}>
            {filename ?? `untitled${info.extension}`}
          </span>
          <label className="sr-only" htmlFor="language">
            Language
          </label>
          <select
            id="language"
            className="cursor-pointer rounded border-0 bg-raised py-0.5 pl-1.5 pr-1 font-mono text-[11px] text-soft shadow-[inset_0_0_0_1px_var(--cs-line)] focus:outline-none"
            value={language}
            onChange={(e) => setLanguage(e.target.value as Language)}
          >
            {LANGUAGES.map((lang) => (
              <option key={lang.id} value={lang.id} disabled={!supported.includes(lang.id)}>
                {lang.label}
                {supported.includes(lang.id) ? "" : " (not on this server)"}
              </option>
            ))}
          </select>
        </div>
        <button type="button" onClick={() => loadExample(language)} className={button("ghost", "sm")}>
          <Sparkles size={12} /> Example
        </button>
        <button type="button" onClick={() => fileInput.current?.click()} className={button("ghost", "sm")}>
          <FolderOpen size={12} /> Open file
        </button>
        <input ref={fileInput} type="file" accept={UPLOAD_EXTENSIONS.join(",")} className="hidden" onChange={onUpload} data-testid="file-input" />
        <div className="ml-auto flex items-center gap-1.5">
          <button type="button" onClick={onReset} disabled={!source && !report} className={button("ghost", "sm")} title="Clear the editor and the results">
            <RotateCcw size={12} /> Reset
          </button>
          {fixable && (
            <button type="button" onClick={planFixes} disabled={!source.trim() || fix.busy} className={button("secondary", "sm")} title="Plan the safe automatic fixes (--fix)">
              <Wrench size={12} /> Fix
            </button>
          )}
          <button type="button" onClick={analyze} disabled={!canRun} className={button("primary", "sm", "pl-2.5")} title="Analyze (Ctrl/⌘ + Enter)">
            {loading ? <Spark size={11} state="working" /> : <Play size={11} fill="currentColor" />}
            {loading ? "Analyzing…" : "Analyze"}
            <kbd aria-hidden className="ml-1 hidden rounded border border-bg/25 px-1 font-mono text-[10px] opacity-70 lg:inline">⌘↵</kbd>
          </button>
        </div>
      </div>

      {uploadError && (
        <p role="alert" className="border-b border-line bg-slop-soft px-4 py-2 text-xs text-slop">
          {uploadError}
        </p>
      )}

      {/* Workspace */}
      <div className="grid min-h-0 flex-1 lg:grid-cols-[minmax(0,1fr)_minmax(400px,42%)]">
        <section className="relative flex h-[58vh] min-h-[22rem] flex-col border-b border-line lg:h-auto lg:border-b-0 lg:border-r" aria-label="Editor">
          <div className="relative min-h-0 flex-1 overflow-hidden">
            <Suspense fallback={<EditorFallback />}>
              <CodeEditor
                value={source}
                onChange={(value) => setSource(value)}
                language={language}
                markedLines={markedLines}
                reveal={reveal}
                onRun={analyze}
                onCursor={(l, c) => setCursor([l, c])}
              />
            </Suspense>
            {loading && <div className="cs-scan pointer-events-none absolute inset-x-0 top-0 h-24" aria-hidden />}
          </div>
        </section>

        <aside className="flex min-h-[24rem] flex-col bg-bg lg:min-h-0" aria-label="Results" aria-busy={loading}>
          <AnalysisHeader
            report={report}
            stale={stale}
            loading={loading}
            previous={previous?.score ?? null}
            languageLabel={info.label}
            onExample={loadExample}
          />
          {status === "error" && error && (
            <p role="alert" className="border-b border-line bg-slop-soft px-4 py-2.5 text-xs text-slop">
              {error}
            </p>
          )}
          {report && !report.parsed && report.syntax_error && (
            <div className="border-b border-line px-4 py-3 text-[13px]">
              <p role="alert" className="text-slop">
                Syntax error on line {report.syntax_error.line ?? "?"}: {report.syntax_error.message}. Fix it and analyse again.
              </p>
              {report.syntax_error.line && (
                <button type="button" className="mt-1 text-xs text-muted underline underline-offset-2 hover:text-fg" onClick={() => goTo(report.syntax_error!.line!)}>
                  Go to line {report.syntax_error.line}
                </button>
              )}
            </div>
          )}
          {report?.parsed && report.score && report.metrics && (
            <>
              <div className="flex gap-0.5 overflow-x-auto border-b border-line px-2" role="tablist" aria-label="Result categories">
                {TABS.map((t) => {
                  const count = t.id === "issues" ? report.findings.length : null;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      role="tab"
                      aria-selected={tab === t.id}
                      onClick={() => setTab(t.id)}
                      className={`relative shrink-0 px-2.5 py-2.5 text-[12.5px] transition-colors ${tab === t.id ? "text-fg" : "text-muted hover:text-fg"}`}
                    >
                      {t.label}
                      {count !== null && <span className="ml-1.5 font-mono text-[11px] text-faint">{count}</span>}
                      {t.id === "improve" && fix.plan?.changed && <span className="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-clean align-middle" />}
                      {tab === t.id && <span className="absolute inset-x-2 -bottom-px h-[1.5px] bg-fg" />}
                    </button>
                  );
                })}
              </div>
              <div key={tab} className={`cs-scroll min-h-0 flex-1 overflow-y-auto transition-opacity ${loading ? "opacity-50" : ""}`} role="tabpanel">
                {tab === "issues" && <IssuesTab findings={report.findings} rules={rules} selected={selected} onSelect={select} plan={fix.plan} />}
                {tab === "complexity" && <ComplexityTab metrics={report.metrics} onReveal={goTo} />}
                {tab === "quality" && <QualityTab report={report} onReveal={goTo} />}
                {tab === "improve" && (
                  <FixesTab
                    findings={report.findings}
                    fixable={fixable}
                    languageLabel={info.label}
                    plan={fix.plan}
                    planStale={fix.plan !== null && fix.for !== source}
                    busy={fix.busy}
                    error={fix.error}
                    onPlan={planFixes}
                    onApply={applyFixes}
                    onDiscard={() => setFix({ plan: null, for: null, busy: false, error: null })}
                    onReveal={goTo}
                  />
                )}
                {tab === "learn" && <LearnTab report={report} lang={lessonLang} onLang={setLessonLang} onReveal={goTo} />}
              </div>
            </>
          )}
          {!report && fix.error && (
            <p role="alert" className="px-4 py-3 text-xs text-slop">
              {fix.error}
            </p>
          )}
        </aside>
      </div>

      {/* Status bar */}
      <footer className="flex h-7 shrink-0 items-center gap-4 overflow-x-auto whitespace-nowrap border-t border-line bg-surface px-3 font-mono text-[11px] text-muted">
        <EngineStatus />
        <span className="hidden sm:inline">{info.label}</span>
        <span>
          Ln {cursor[0]}, Col {cursor[1]}
        </span>
        <span className="hidden sm:inline">{lineCount} lines</span>
        {report && current && report.parsed && (
          <span className={report.findings.length ? "text-slop" : "text-clean"}>
            {report.findings.length} issue{report.findings.length === 1 ? "" : "s"}
          </span>
        )}
        {stale && <span>modified since analysis</span>}
        <span className="ml-auto hidden md:inline">{BROWSER_ENGINE ? "local · your code never leaves this tab" : "static analysis · code is not stored"}</span>
      </footer>
    </div>
  );
}

function EditorFallback() {
  return (
    <div className="flex h-full items-center justify-center gap-2 font-mono text-xs text-muted">
      <Spark size={12} state="working" /> Loading editor…
    </div>
  );
}

function EngineStatus() {
  const health = useHealth();
  if (health.kind === "loading")
    return (
      <span className="flex items-center gap-1.5">
        <span className="cs-pulse h-1.5 w-1.5 rounded-full bg-spark" /> {BROWSER_ENGINE ? "starting engine in your browser…" : "connecting…"}
      </span>
    );
  if (health.kind === "error")
    return (
      <span className="flex items-center gap-1.5 text-slop" title={health.message}>
        <span className="h-1.5 w-1.5 rounded-full bg-slop" /> engine unavailable
      </span>
    );
  return (
    <span className="flex items-center gap-1.5">
      <span className="h-1.5 w-1.5 rounded-full bg-clean" /> engine {health.data.engine_version}
      {BROWSER_ENGINE ? " · wasm" : " · api"}
    </span>
  );
}

function quality(score: number): string {
  if (score >= 90) return "Clean";
  if (score >= 75) return "Good";
  if (score >= 50) return "Needs work";
  return "Sloppy";
}

function AnalysisHeader({
  report,
  stale,
  loading,
  previous,
  languageLabel,
  onExample,
}: {
  report: AnalysisReport | null;
  stale: boolean;
  loading: boolean;
  previous: number | null;
  languageLabel: string;
  onExample: (lang: Language) => void;
}) {
  if (!report) {
    return (
      <div className="flex-1 px-5 py-8">
        {loading ? (
          <div className="flex items-center gap-2.5 text-[13px] text-muted">
            <Spark size={14} state="working" />
            Analysing{BROWSER_ENGINE ? " in your browser. The first run downloads the engine (a few MB), later runs are instant." : "…"}
          </div>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <Spark size={13} state="idle" />
              <p className="text-sm font-medium">Ready when you are</p>
            </div>
            <p className="mt-2 max-w-sm text-[13px] leading-relaxed text-muted">
              Paste {languageLabel} code, open a file, or start from an example. Then press Analyze, or <span className="font-mono text-[12px] text-soft">⌘↵</span>.
            </p>
            {languageLabel !== "Python" && (
              <p className="mt-3 max-w-sm text-xs leading-relaxed text-faint">
                For {languageLabel}, rules that rest on Python semantics are skipped, and Big-O estimates say unknown whenever a
                call, loop bound or value type cannot be read from the code.
                {(languageLabel === "C" || languageLabel === "C++") && " Files are read without the preprocessor, so macros count as unknown calls."}
              </p>
            )}
            <p className="mt-6 font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">Examples</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {LANGUAGES.map((l) => (
                <button key={l.id} type="button" onClick={() => onExample(l.id)} className={button("secondary", "sm", "font-mono")}>
                  {EXAMPLES[l.id].filename}
                </button>
              ))}
            </div>
            <p className="mt-8 max-w-sm text-xs leading-relaxed text-faint">
              {BROWSER_ENGINE
                ? "The engine runs here, in your browser, through WebAssembly. Your code is never uploaded, executed or stored."
                : "Your code is sent to the Code Slop API for static analysis only. It is never executed or stored."}{" "}
              Past runs appear on your <Link href="/dashboard" className="underline underline-offset-2 hover:text-fg">dashboard</Link>.
            </p>
          </>
        )}
      </div>
    );
  }
  const score = report.score;
  const counts = { high: 0, medium: 0, low: 0, info: 0 };
  for (const f of report.findings) counts[f.severity] += 1;
  const delta = score && previous !== null ? score.overall - previous : null;
  return (
    <div className={`border-b border-line px-5 py-4 transition-opacity ${stale ? "opacity-60" : ""}`}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">{stale ? "Previous analysis · code changed" : "Quality score"}</p>
          {score ? (
            <div className="mt-1 flex items-baseline gap-2">
              <span className="font-mono text-[40px] font-medium leading-none tracking-tight tabular-nums" data-testid="overall-score">
                {formatScore(score.overall)}
              </span>
              <span className="font-mono text-xs text-faint">/ 100</span>
              <span className={`ml-1 text-[13px] ${score.overall < 50 ? "text-slop" : score.overall >= 90 ? "text-clean" : "text-soft"}`}>{quality(score.overall)}</span>
            </div>
          ) : (
            <p className="mt-1 text-[13px] text-slop">Not scored: the file does not parse.</p>
          )}
          {delta !== null && Math.abs(delta) >= 0.05 && (
            <p className={`mt-1 font-mono text-[11px] ${delta > 0 ? "text-clean" : "text-slop"}`}>
              {delta > 0 ? "+" : "−"}
              {Math.abs(delta).toFixed(1)} since your last run of this file
            </p>
          )}
        </div>
        <Link href="/report" className={button("ghost", "sm", "shrink-0")}>
          Full report
        </Link>
      </div>
      {score && (
        <>
          <div className="mt-3 h-1 overflow-hidden rounded-full bg-line">
            <div
              className={`h-full rounded-full transition-[width] duration-700 ease-out ${score.overall < 50 ? "bg-slop" : score.overall >= 90 ? "bg-clean" : "bg-fg"}`}
              style={{ width: `${Math.max(1.5, score.overall)}%` }}
            />
          </div>
          <dl className="mt-3 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px]">
            {(["high", "medium", "low", "info"] as const).map((s) => (
              <div key={s} className="flex items-center gap-1.5">
                <dt className={s === "high" || s === "medium" ? "text-slop" : "text-muted"}>{s}</dt>
                <dd className="text-fg tabular-nums">{counts[s]}</dd>
              </div>
            ))}
            {report.metrics && (
              <div className="ml-auto flex items-center gap-1.5 text-faint">
                {report.metrics.code_lines} loc · {report.metrics.function_count} fn
              </div>
            )}
          </dl>
        </>
      )}
    </div>
  );
}
