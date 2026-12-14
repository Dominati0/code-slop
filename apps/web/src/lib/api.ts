// Typed client for the Code Slop API. The web app talks only to /api; the Vite
// dev server (and the production reverse proxy) forwards it to FastAPI. No keys
// or secrets ever live in frontend code.
import type {
  AIExplanation,
  FixPlan,
  LessonLanguage,
  Lesson,
  AIOptimization,
  AnalysisReport,
  BenchmarkComparison,
  Comparison,
  Health,
  Language,
  Methodology,
} from "./types";

/** True in the static build (GitHub Pages): the engine runs in the browser and there is no API server. */
export const BROWSER_ENGINE = import.meta.env.VITE_ENGINE === "browser";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function inBrowser<T>(method: "health" | "methodology" | "analyze" | "compare" | "fix" | "lessons" | "downloads", ...args: (string | null)[]) {
  const { callEngine, EngineCallError } = await import("./engine/client");
  try {
    return await callEngine<T>(method, ...args);
  } catch (err) {
    throw err instanceof EngineCallError ? new ApiError(err.message, err.status) : err;
  }
}

const NOT_IN_BROWSER = "This feature needs the Code Slop server. The in-browser version does static analysis only.";

async function request<T>(path: string, init: RequestInit | undefined, fetchImpl: typeof fetch): Promise<T> {
  let response: Response;
  try {
    response = await fetchImpl(path, init);
  } catch {
    throw new ApiError("The Code Slop API is unreachable. Is it running?");
  }
  if (!response.ok) {
    throw new ApiError(await errorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

async function errorMessage(response: Response): Promise<string> {
  if (response.status === 429) return "Too many requests. Wait a moment and try again.";
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return "The request was invalid.";
  } catch {
    // fall through to the generic message
  }
  return `The API answered with HTTP ${response.status}.`;
}

export function getHealth(fetchImpl: typeof fetch = fetch): Promise<Health> {
  if (BROWSER_ENGINE) return inBrowser<Health>("health");
  return request<Health>("/api/v1/health", undefined, fetchImpl);
}

export function getMethodology(fetchImpl: typeof fetch = fetch): Promise<Methodology> {
  if (BROWSER_ENGINE) return inBrowser<Methodology>("methodology");
  return request<Methodology>("/api/v1/methodology", undefined, fetchImpl);
}

export function analyzeSource(
  source: string,
  filename: string | null,
  language: Language = "python",
  fetchImpl: typeof fetch = fetch,
): Promise<AnalysisReport> {
  if (BROWSER_ENGINE) return inBrowser<AnalysisReport>("analyze", source, filename, language);
  return request<AnalysisReport>(
    "/api/v1/analyze",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source, filename, language }),
    },
    fetchImpl,
  );
}

function postJson<T>(path: string, body: unknown, fetchImpl: typeof fetch): Promise<T> {
  if (BROWSER_ENGINE) return Promise.reject(new ApiError(NOT_IN_BROWSER, 503));
  return request<T>(
    path,
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
    fetchImpl,
  );
}

/** Static comparison of two versions. No AI involved. */
export function compareSources(
  original: string,
  proposed: string,
  filename: string | null,
  fetchImpl: typeof fetch = fetch,
): Promise<Comparison> {
  if (BROWSER_ENGINE) return inBrowser<Comparison>("compare", original, proposed, filename);
  return postJson<Comparison>("/api/v1/compare", { original, proposed, filename }, fetchImpl);
}

// The AI calls send code to a third party. Callers must have shown the disclosure
// and obtained consent; the API rejects requests without it.
export function explainSource(
  source: string,
  filename: string | null,
  fetchImpl: typeof fetch = fetch,
): Promise<AIExplanation> {
  return postJson<AIExplanation>("/api/v1/explain", { source, filename, third_party_consent: true }, fetchImpl);
}

export function optimizeSource(
  source: string,
  filename: string | null,
  fetchImpl: typeof fetch = fetch,
): Promise<AIOptimization> {
  return postJson<AIOptimization>("/api/v1/optimize", { source, filename, third_party_consent: true }, fetchImpl);
}

export interface BenchmarkRequest {
  original: string;
  proposed: string;
  function: string;
  input_kind: string;
  sizes: number[];
}

/** Runs both versions in the server's sandbox. Only available when the server enables benchmarks. */
export function benchmarkSources(body: BenchmarkRequest, fetchImpl: typeof fetch = fetch): Promise<BenchmarkComparison> {
  return postJson<BenchmarkComparison>("/api/v1/benchmark", body, fetchImpl);
}

/** Plans, applies and re-analyses the safe automatic fixes (the CLI's `--fix`). Nothing is written anywhere. */
export function fixSource(
  source: string,
  filename: string | null,
  language: Language,
  fetchImpl: typeof fetch = fetch,
): Promise<FixPlan> {
  if (BROWSER_ENGINE) return inBrowser<FixPlan>("fix", source, filename, language);
  return request<FixPlan>(
    "/api/v1/fix",
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ source, filename, language }) },
    fetchImpl,
  );
}

/** Learning-mode lessons (`--learn`) for these rules, in English or Indonesian. */
export function getLessons(
  ruleIds: string[],
  language: Language,
  lang: LessonLanguage,
  fetchImpl: typeof fetch = fetch,
): Promise<Lesson[]> {
  if (BROWSER_ENGINE) return inBrowser<Lesson[]>("lessons", ruleIds.join(","), language, lang);
  return request<Lesson[]>(
    "/api/v1/lessons",
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ rule_ids: ruleIds, language, lang }) },
    fetchImpl,
  );
}

/** Files the in-browser engine downloaded (static build only). */
export function engineDownloads(): Promise<{ name: string; bytes: number }[]> {
  if (!BROWSER_ENGINE) return Promise.resolve([]);
  return inBrowser<{ name: string; bytes: number }[]>("downloads");
}
