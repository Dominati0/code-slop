// The current analysis session: editor contents and the latest report.
// Kept in sessionStorage so the report page survives navigation and reloads;
// source code never leaves the browser except in the analyse request itself.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { analyzeSource } from "./api";
import { languageFromFilename } from "./languages";
import type { AnalysisReport, Language } from "./types";

const STORAGE_KEY = "codeslop.session.v1";
const LANGUAGES: Language[] = ["python", "javascript", "typescript", "c", "cpp", "java", "go"];

export interface AnalysisState {
  source: string;
  filename: string | null;
  language: Language;
  report: AnalysisReport | null;
  analyzedSource: string | null; // the exact source the report describes
  status: "idle" | "loading" | "error";
  error: string | null;
}

interface AnalysisContextValue extends AnalysisState {
  /** A filename with a known extension also sets the language. */
  setSource: (source: string, filename?: string | null) => void;
  /** Choosing a language by hand drops a filename whose extension says otherwise. */
  setLanguage: (language: Language) => void;
  run: () => Promise<void>;
}

const AnalysisContext = createContext<AnalysisContextValue | null>(null);

function load(initialSource: string): AnalysisState {
  const empty: AnalysisState = {
    source: initialSource,
    filename: null,
    language: "python",
    report: null,
    analyzedSource: null,
    status: "idle",
    error: null,
  };
  try {
    const saved = sessionStorage.getItem(STORAGE_KEY);
    if (!saved) return empty;
    const parsed = JSON.parse(saved) as Partial<AnalysisState>;
    const language = parsed.language && LANGUAGES.includes(parsed.language) ? parsed.language : "python";
    return { ...empty, ...parsed, language, status: "idle", error: null };
  } catch {
    return empty;
  }
}

export function AnalysisProvider({ children, initialSource = "" }: { children: ReactNode; initialSource?: string }) {
  const [state, setState] = useState<AnalysisState>(() => load(initialSource));

  useEffect(() => {
    const { source, filename, language, report, analyzedSource } = state;
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ source, filename, language, report, analyzedSource }));
    } catch {
      // storage full or disabled: the session simply is not persisted
    }
  }, [state]);

  const setSource = useCallback((source: string, filename?: string | null) => {
    setState((s) => {
      if (filename === undefined) return { ...s, source };
      return { ...s, source, filename, language: (filename && languageFromFilename(filename)) || s.language };
    });
  }, []);

  const setLanguage = useCallback((language: Language) => {
    setState((s) => {
      const keep = s.filename !== null && languageFromFilename(s.filename) === language;
      return { ...s, language, filename: keep ? s.filename : null };
    });
  }, []);

  const latest = useRef(state);
  latest.current = state;

  const run = useCallback(async () => {
    const { source, filename, language } = latest.current;
    setState((s) => ({ ...s, status: "loading", error: null }));
    try {
      const report = await analyzeSource(source, filename, language);
      setState((s) => ({ ...s, report, analyzedSource: source, status: "idle" }));
    } catch (err) {
      setState((s) => ({ ...s, status: "error", error: (err as Error).message }));
    }
  }, []);

  const value = useMemo(() => ({ ...state, setSource, setLanguage, run }), [state, setSource, setLanguage, run]);
  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>;
}

export function useAnalysis(): AnalysisContextValue {
  const value = useContext(AnalysisContext);
  if (!value) throw new Error("useAnalysis must be used inside <AnalysisProvider>");
  return value;
}
