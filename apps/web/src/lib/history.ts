// Analysis history for the dashboard. Every entry is a real analysis run in this browser; nothing is
// invented or synced anywhere. Stored in localStorage, newest first, capped so it stays small.
import { useSyncExternalStore } from "react";
import type { AnalysisReport, Severity } from "./types";

const STORAGE_KEY = "codeslop.history.v1";
const CHANGE_EVENT = "codeslop:history";
const MAX_ENTRIES = 60;
const MAX_STORED_SOURCE = 24_000; // characters; larger files are listed but cannot be reopened

export interface HistoryEntry {
  id: string;
  at: number; // epoch ms
  filename: string | null;
  language: string;
  parsed: boolean;
  score: number | null;
  findings: number;
  severities: Record<Severity, number>;
  codeLines: number | null;
  source: string | null;
}

let cachedRaw: string | null = null;
let cached: HistoryEntry[] = [];

function read(): HistoryEntry[] {
  let raw: string | null = null;
  try {
    raw = localStorage.getItem(STORAGE_KEY);
  } catch {
    return cached;
  }
  if (raw === cachedRaw) return cached;
  cachedRaw = raw;
  try {
    const parsed = raw ? (JSON.parse(raw) as HistoryEntry[]) : [];
    cached = Array.isArray(parsed) ? parsed : [];
  } catch {
    cached = [];
  }
  return cached;
}

function write(entries: HistoryEntry[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
  } catch {
    // storage full or disabled: the dashboard simply has less to show
  }
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

export function recordAnalysis(report: AnalysisReport, source: string): void {
  const severities: Record<Severity, number> = { high: 0, medium: 0, low: 0, info: 0 };
  for (const f of report.findings) severities[f.severity] += 1;
  const entry: HistoryEntry = {
    id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    at: Date.now(),
    filename: report.filename,
    language: report.language,
    parsed: report.parsed,
    score: report.score?.overall ?? null,
    findings: report.findings.length,
    severities,
    codeLines: report.metrics?.code_lines ?? null,
    source: source.length <= MAX_STORED_SOURCE ? source : null,
  };
  write([entry, ...read()].slice(0, MAX_ENTRIES));
}

export function clearHistory(): void {
  write([]);
}

function subscribe(onChange: () => void): () => void {
  const onStorage = (event: StorageEvent) => event.key === STORAGE_KEY && onChange();
  window.addEventListener(CHANGE_EVENT, onChange);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, onChange);
    window.removeEventListener("storage", onStorage);
  };
}

export function useHistory(): HistoryEntry[] {
  return useSyncExternalStore(subscribe, read, () => []);
}

/** "just now", "5 min ago", "3 h ago", "2 d ago", then the date. */
export function timeAgo(at: number, now = Date.now()): string {
  const s = Math.max(0, Math.round((now - at) / 1000));
  if (s < 45) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 7 * 86400) return `${Math.round(s / 86400)} d ago`;
  return new Date(at).toLocaleDateString();
}
