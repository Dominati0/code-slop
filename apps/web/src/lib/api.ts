// Typed client for the Code Slop API. The web app talks only to /api; the Vite
// dev server (and the production reverse proxy) forwards it to FastAPI. No keys
// or secrets ever live in frontend code.
import type {
  AIExplanation,
  AIOptimization,
  AnalysisReport,
  BenchmarkComparison,
  Comparison,
  Health,
  Language,
  Methodology,
} from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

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
  return request<Health>("/api/v1/health", undefined, fetchImpl);
}

export function getMethodology(fetchImpl: typeof fetch = fetch): Promise<Methodology> {
  return request<Methodology>("/api/v1/methodology", undefined, fetchImpl);
}

export function analyzeSource(
  source: string,
  filename: string | null,
  language: Language = "python",
  fetchImpl: typeof fetch = fetch,
): Promise<AnalysisReport> {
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
