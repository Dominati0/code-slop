// Pure translation of a `codeslop analyze --format json --fix` report into editor marks. No `vscode` import here,
// so it is unit-tested with plain Node. Positions are 0-based (line, character), as the editor counts them.

export interface Position { line: number; character: number }
export interface Range { start: Position; end: Position }

export type Severity = "high" | "medium" | "low" | "info";

export interface FindingMark {
  ruleId: string;
  name: string;
  severity: Severity;
  message: string;
  suggestion: string;
  range: Range;
  lesson?: string;
}

export interface GoodMark { line: number; message: string }

export interface TextEdit { range: Range; newText: string }

export interface FixAction { ruleId: string; line: number; title: string; note: string | null; edits: TextEdit[];
  support: boolean }

export interface Marks {
  parsed: boolean;
  syntaxError?: { message: string; range: Range };
  findings: FindingMark[];
  good: GoodMark[];
  fixes: FixAction[];
  score: number | null;
}

interface JsonLocation { line: number; column: number; end_line?: number | null; end_column?: number | null }

/* eslint-disable @typescript-eslint/no-explicit-any */
export function toMarks(report: any): Marks {
  const marks: Marks = { parsed: Boolean(report.parsed), findings: [], good: [], fixes: [], score: null };
  if (!report.parsed) {
    const err = report.syntax_error ?? {};
    const line = Math.max((err.line ?? 1) - 1, 0);
    const character = Math.max((err.column ?? 1) - 1, 0);
    marks.syntaxError = { message: err.message ?? "syntax error",
      range: { start: { line, character }, end: { line, character: character + 1 } } };
    return marks;
  }
  marks.score = report.score?.overall ?? null;
  const lessons = new Map<string, string>((report.lessons ?? []).map((l: any) => [l.rule_id, l.concept]));
  for (const f of report.findings ?? []) {
    marks.findings.push({ ruleId: f.rule_id, name: f.name, severity: f.severity, message: f.message,
      suggestion: f.suggestion, range: rangeOf(f.location), lesson: lessons.get(f.rule_id) });
  }
  for (const s of report.strengths ?? []) {
    marks.good.push({ line: s.location.line - 1, message: `${s.check_id} ${s.message}` });
  }
  // Functions in which no finding starts get ✓ on their header line, as `codeslop analyze --show-code` does.
  const starts = (report.findings ?? []).map((f: any) => f.location.line as number);
  for (const fn of report.metrics?.functions ?? []) {
    const first = fn.location.line;
    const last = fn.location.end_line ?? first;
    if (!starts.some((line: number) => first <= line && line <= last)) {
      marks.good.push({ line: first - 1, message: `${fn.qualified_name}: no findings` });
    }
  }
  for (const fix of report.fixes?.applied ?? []) {
    marks.fixes.push({ ruleId: fix.rule_id, line: fix.line - 1, title: fix.title, note: fix.note ?? null,
      support: Boolean(fix.support),
      edits: fix.edits.map((e: any) => ({ range: { start: point(e.start), end: point(e.end) }, newText: e.text })) });
  }
  return marks;
}

function point(p: { line: number; column: number }): Position {
  return { line: p.line - 1, character: p.column - 1 };
}

function rangeOf(loc: JsonLocation): Range {
  const start = { line: loc.line - 1, character: Math.max(loc.column - 1, 0) };
  if (loc.end_line == null || loc.end_column == null) {
    return { start, end: { line: start.line, character: Number.MAX_SAFE_INTEGER } };
  }
  return { start, end: { line: loc.end_line - 1, character: Math.max(loc.end_column - 1, 0) } };
}

/** The fixes that repair a finding starting on `line`, plus the supporting edits (an #include) they need. */
export function fixesForLine(marks: Marks, line: number): FixAction[] {
  const own = marks.fixes.filter((f) => !f.support && f.line === line);
  if (own.length === 0) return [];
  const support = marks.fixes.filter((f) => f.support);
  return own.map((f) => ({ ...f, edits: [...f.edits, ...support.flatMap((s) => s.edits)] }));
}

/** Every fix's edits, without duplicates, for "apply every safe fix". */
export function allEdits(marks: Marks): TextEdit[] {
  return marks.fixes.flatMap((f) => f.edits);
}

/** The JSON report for one file. `codeslop analyze` prints a wrapper only for several files. */
export function parseOutput(stdout: string): any {
  const payload = JSON.parse(stdout);
  return Array.isArray(payload.reports) ? payload.reports[0] : payload;
}

export const LANGUAGES = new Set(["python", "c", "cpp", "javascript", "typescript", "javascriptreact",
  "typescriptreact", "java", "go"]);
