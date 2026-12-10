// The current analysis session: editor contents and the latest report.
// Kept in sessionStorage so the report page survives navigation and reloads;
// source code never leaves the browser except in the analyse request itself.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { analyzeSource } from "./api";
import type { AnalysisReport } from "./types";

const STORAGE_KEY = "codeslop.session.v1";

export interface AnalysisState {
  source: string;
  filename: string | null;
  report: AnalysisReport | null;
  analyzedSource: string | null; // the exact source the report describes
  status: "idle" | "loading" | "error";
  error: string | null;
}

interface AnalysisContextValue extends AnalysisState {
  setSource: (source: string, filename?: string | null) => void;
  run: () => Promise<void>;
}

const AnalysisContext = createContext<AnalysisContextValue | null>(null);

function load(initialSource: string): AnalysisState {
  const empty: AnalysisState = {
    source: initialSource,
    filename: null,
    report: null,
    analyzedSource: null,
    status: "idle",
    error: null,
  };
  try {
    const saved = sessionStorage.getItem(STORAGE_KEY);
    if (!saved) return empty;
    const parsed = JSON.parse(saved) as Partial<AnalysisState>;
    return { ...empty, ...parsed, status: "idle", error: null };
  } catch {
    return empty;
  }
}

export function AnalysisProvider({ children, initialSource = "" }: { children: ReactNode; initialSource?: string }) {
  const [state, setState] = useState<AnalysisState>(() => load(initialSource));

  useEffect(() => {
    const { source, filename, report, analyzedSource } = state;
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ source, filename, report, analyzedSource }));
    } catch {
      // storage full or disabled: the session simply is not persisted
    }
  }, [state]);

  const setSource = useCallback((source: string, filename?: string | null) => {
    setState((s) => ({ ...s, source, filename: filename === undefined ? s.filename : filename }));
  }, []);

  const latest = useRef(state);
  latest.current = state;

  const run = useCallback(async () => {
    const { source, filename } = latest.current;
    setState((s) => ({ ...s, status: "loading", error: null }));
    try {
      const report = await analyzeSource(source, filename);
      setState((s) => ({ ...s, report, analyzedSource: source, status: "idle" }));
    } catch (err) {
      setState((s) => ({ ...s, status: "error", error: (err as Error).message }));
    }
  }, []);

  const value = useMemo(() => ({ ...state, setSource, run }), [state, setSource, run]);
  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>;
}

export function useAnalysis(): AnalysisContextValue {
  const value = useContext(AnalysisContext);
  if (!value) throw new Error("useAnalysis must be used inside <AnalysisProvider>");
  return value;
}
