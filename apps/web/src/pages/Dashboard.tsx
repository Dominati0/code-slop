// Overview of the analyses run in this browser. Every number comes from the local history
// (lib/history.ts); with no history the page says so instead of showing placeholders.
import { ArrowRight, FileCode2, HardDrive, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { button } from "../components/ui/button";
import { Spark } from "../components/ui/Spark";
import { useAnalysis } from "../lib/analysis";
import { formatScore, shortLanguage } from "../lib/format";
import { clearHistory, timeAgo, useHistory, type HistoryEntry } from "../lib/history";
import { languageInfo } from "../lib/languages";
import { Link, navigate } from "../lib/router";
import type { Language } from "../lib/types";

export default function Dashboard() {
  const history = useHistory();
  const { setSource } = useAnalysis();
  const [confirming, setConfirming] = useState(false);

  const files = useMemo(() => {
    const byFile = new Map<string, HistoryEntry[]>();
    for (const e of history) {
      const key = `${e.language}|${e.filename ?? `untitled${languageInfo(e.language as Language).extension}`}`;
      byFile.set(key, [...(byFile.get(key) ?? []), e]);
    }
    return [...byFile.entries()].map(([key, runs]) => ({ key, name: key.split("|")[1], runs }));
  }, [history]);

  const reopen = (e: HistoryEntry) => {
    if (e.source === null) return;
    setSource(e.source, e.filename);
    navigate("/analyze");
  };

  const totalFindings = history.reduce((n, e) => n + e.findings, 0);
  const languages = new Set(history.map((e) => e.language)).size;

  return (
    <div className="mx-auto max-w-5xl px-5 py-8 md:px-8 md:py-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Dashboard</h1>
          <p className="mt-1 flex items-center gap-1.5 text-[13px] text-muted">
            <HardDrive size={12} /> Your analysis history, stored only in this browser.
          </p>
        </div>
        <div className="flex gap-2">
          {history.length > 0 &&
            (confirming ? (
              <>
                <button
                  type="button"
                  onClick={() => {
                    clearHistory();
                    setConfirming(false);
                  }}
                  className={button("secondary", "md", "text-slop hover:border-slop")}
                >
                  Clear {history.length} runs
                </button>
                <button type="button" onClick={() => setConfirming(false)} className={button("ghost", "md")}>
                  Cancel
                </button>
              </>
            ) : (
              <button type="button" onClick={() => setConfirming(true)} className={button("ghost", "md")}>
                <Trash2 size={13} /> Clear history
              </button>
            ))}
          <Link href="/analyze" className={button("primary", "md")}>
            Open analyzer <ArrowRight size={13} />
          </Link>
        </div>
      </header>

      {history.length === 0 ? (
        <div className="mt-10 rounded-xl border border-dashed border-line-strong px-6 py-16 text-center">
          <Spark size={18} state="idle" />
          <p className="mt-4 text-sm font-medium">No analyses yet</p>
          <p className="mx-auto mt-1.5 max-w-sm text-[13px] leading-relaxed text-muted">
            Each analysis you run in the analyzer is listed here, with its score and issues, so you can follow a file as you
            improve it. Nothing is uploaded.
          </p>
          <Link href="/analyze" className={button("primary", "md", "mt-6")}>
            Analyze your first file
          </Link>
        </div>
      ) : (
        <>
          <dl className="mt-8 grid grid-cols-2 overflow-hidden rounded-xl border border-line sm:grid-cols-4">
            <Stat label="Analyses" value={history.length} />
            <Stat label="Files" value={files.length} />
            <Stat label="Issues detected" value={totalFindings} />
            <Stat label="Languages" value={languages} />
          </dl>

          <section className="mt-10" aria-labelledby="files-heading">
            <h2 id="files-heading" className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">
              Files
            </h2>
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {files.slice(0, 6).map(({ key, name, runs }) => {
                const latest = runs[0];
                const scores = runs.map((r) => r.score).filter((s): s is number => s !== null).reverse();
                const first = scores[0];
                const last = scores[scores.length - 1];
                return (
                  <li key={key} className="rounded-xl border border-line bg-raised p-4 transition-colors hover:border-line-strong">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 truncate font-mono text-[13px]">
                          <FileCode2 size={13} className="shrink-0 text-muted" />
                          {name}
                        </p>
                        <p className="mt-1 text-xs text-faint">
                          {runs.length} run{runs.length === 1 ? "" : "s"} · last {timeAgo(latest.at)}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-mono text-lg tabular-nums">{latest.score === null ? "—" : formatScore(latest.score)}</p>
                        {scores.length > 1 && last !== undefined && first !== undefined && Math.abs(last - first) >= 0.05 && (
                          <p className={`font-mono text-[11px] ${last > first ? "text-clean" : "text-slop"}`}>
                            {last > first ? "+" : "−"}
                            {Math.abs(last - first).toFixed(1)}
                          </p>
                        )}
                      </div>
                    </div>
                    {scores.length > 1 && <Sparkline values={scores} />}
                    <div className="mt-3 flex items-center justify-between">
                      <span className="font-mono text-[11px] text-muted">
                        {latest.findings} issue{latest.findings === 1 ? "" : "s"} in latest run
                      </span>
                      {latest.source !== null && (
                        <button type="button" onClick={() => reopen(latest)} className="text-xs text-muted underline-offset-2 hover:text-fg hover:underline">
                          Reopen
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>

          <section className="mt-10" aria-labelledby="recent-heading">
            <h2 id="recent-heading" className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">
              Recent analyses
            </h2>
            <div className="cs-scroll mt-3 overflow-x-auto rounded-xl border border-line">
              <table className="w-full min-w-[34rem] border-collapse text-[13px]">
                <thead>
                  <tr className="border-b border-line bg-surface text-left font-mono text-[11px] text-faint">
                    <th className="px-4 py-2 font-normal">File</th>
                    <th className="px-4 py-2 font-normal">Lang</th>
                    <th className="px-4 py-2 text-right font-normal">Score</th>
                    <th className="px-4 py-2 font-normal">Issues</th>
                    <th className="px-4 py-2 text-right font-normal">When</th>
                  </tr>
                </thead>
                <tbody>
                  {history.slice(0, 15).map((e) => (
                    <tr key={e.id} className="group border-b border-line last:border-0 hover:bg-surface/60">
                      <td className="px-4 py-2.5 font-mono text-xs">
                        {e.source !== null ? (
                          <button type="button" onClick={() => reopen(e)} className="hover:underline" title="Reopen in the analyzer">
                            {e.filename ?? "untitled"}
                          </button>
                        ) : (
                          (e.filename ?? "untitled")
                        )}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-xs text-muted">{shortLanguage(e.language)}</td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs tabular-nums">
                        {e.parsed && e.score !== null ? formatScore(e.score) : <span className="text-slop">syntax error</span>}
                      </td>
                      <td className="px-4 py-2.5">
                        <SeverityStrip severities={e.severities} total={e.findings} />
                      </td>
                      <td className="px-4 py-2.5 text-right text-xs text-faint">{timeAgo(e.at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {history.length > 15 && <p className="mt-2 text-xs text-faint">Showing the 15 most recent of {history.length}.</p>}
          </section>
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="border-b border-r border-line px-5 py-4 last:border-r-0 sm:border-b-0 [&:nth-child(2)]:border-r-0 sm:[&:nth-child(2)]:border-r">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 font-mono text-2xl tabular-nums tracking-tight">{value.toLocaleString()}</dd>
    </div>
  );
}

function SeverityStrip({ severities, total }: { severities: HistoryEntry["severities"]; total: number }) {
  if (total === 0) return <span className="font-mono text-xs text-clean">0</span>;
  const serious = severities.high + severities.medium;
  return (
    <span className="flex items-center gap-2 font-mono text-xs">
      <span className="tabular-nums">{total}</span>
      <span className="flex h-1.5 w-20 overflow-hidden rounded-full bg-line" title={`${severities.high} high, ${severities.medium} medium, ${severities.low} low, ${severities.info} info`}>
        <span className="bg-slop" style={{ width: `${(serious / total) * 100}%` }} />
        <span className="bg-faint" style={{ width: `${((total - serious) / total) * 100}%` }} />
      </span>
    </span>
  );
}

/** Score over the runs of one file, oldest to newest, on a fixed 0–100 scale. */
function Sparkline({ values }: { values: number[] }) {
  const w = 240;
  const h = 32;
  const points = values.map((v, i) => [(i / Math.max(1, values.length - 1)) * w, h - (v / 100) * h] as const);
  const up = values[values.length - 1] >= values[0];
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="mt-3 h-8 w-full" preserveAspectRatio="none" aria-label={`Score history: ${values.map((v) => v.toFixed(1)).join(", ")}`}>
      <polyline points={points.map((p) => p.join(",")).join(" ")} fill="none" stroke="currentColor" strokeWidth={1.5} vectorEffect="non-scaling-stroke" className={up ? "text-clean" : "text-slop"} />
    </svg>
  );
}
