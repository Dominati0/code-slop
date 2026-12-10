import type { AnalysisReport, Deduction, Finding } from "./types";

/**
 * Pair each finding with the deduction the engine recorded for it.
 * Deductions keep the findings' order, so taking the first unused deduction with
 * the same rule and line is exact even when one line has several findings.
 */
export function deductionsByFinding(report: AnalysisReport): Map<Finding, Deduction> {
  const pool = (report.score?.dimensions ?? []).flatMap((d) => d.deductions).filter((d) => d.line !== null);
  const used = new Set<Deduction>();
  const out = new Map<Finding, Deduction>();
  for (const finding of report.findings) {
    const match = pool.find((d) => !used.has(d) && d.source === finding.rule_id && d.line === finding.location.line);
    if (match) {
      used.add(match);
      out.set(finding, match);
    }
  }
  return out;
}

export function downloadJson(report: AnalysisReport): void {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${(report.filename ?? "snippet").replace(/\.[^.]+$/, "")}.codeslop.json`;
  a.click();
  URL.revokeObjectURL(url);
}
