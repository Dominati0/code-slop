import type { ComplexityEstimate, Severity } from "./types";

export const SEVERITY_ORDER: Severity[] = ["high", "medium", "low", "info"];

/** Severity drawn in monochrome: filled squares, never colour alone. */
export function severityGlyph(severity: Severity): string {
  return { high: "■■■", medium: "■■□", low: "■□□", info: "□□□" }[severity];
}

export function estimateLabel(estimate: ComplexityEstimate): string {
  return estimate.kind === "unknown" || !estimate.notation ? "unknown" : estimate.notation;
}

export function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatScore(score: number): string {
  return score.toFixed(1);
}

/** "python" → "py", "javascript" → "js", "typescript" → "ts", "cpp" → "c++". */
export function shortLanguage(language: string): string {
  return ({ python: "py", javascript: "js", typescript: "ts", cpp: "c++" } as Record<string, string>)[language] ?? language;
}
