import { vi } from "vitest";
import methodology from "./fixtures/methodology.json";
import sloppyReport from "./fixtures/sloppy.report.json";
import sloppyCppReport from "./fixtures/sloppy-cpp.report.json";
import sloppyJsReport from "./fixtures/sloppy-js.report.json";
import syntaxErrorReport from "./fixtures/syntax-error.report.json";
import benchmarkFixture from "./fixtures/benchmark.json";
import compareFixture from "./fixtures/compare.json";
import dedupe from "./fixtures/dedupe.json";
import dedupeReport from "./fixtures/dedupe.report.json";
import explainFixture from "./fixtures/explain.json";
import health from "./fixtures/health.json";
import healthAI from "./fixtures/health-ai.json";
import optimizeFixture from "./fixtures/optimize.json";
import type {
  AIExplanation,
  AIOptimization,
  AnalysisReport,
  BenchmarkComparison,
  Comparison,
  Health,
  Methodology,
} from "../lib/types";

// Fixtures are real API responses, regenerated with `npm run fixtures` (see package.json).
export const SLOPPY = sloppyReport as unknown as AnalysisReport;
export const SLOPPY_JS = sloppyJsReport as unknown as AnalysisReport;
export const SLOPPY_CPP = sloppyCppReport as unknown as AnalysisReport;
export const SYNTAX_ERROR = syntaxErrorReport as unknown as AnalysisReport;
export const METHODOLOGY = methodology as unknown as Methodology;
export const HEALTH = health as unknown as Health;
export const HEALTH_AI = healthAI as unknown as Health;
export const DEDUPE = dedupe;
export const DEDUPE_REPORT = dedupeReport as unknown as AnalysisReport;
export const COMPARISON = compareFixture as unknown as Comparison;
// AI fixtures: real API and validation layer, canned model answer (see scripts/make_fixtures.py).
export const EXPLANATION = explainFixture as unknown as AIExplanation;
export const OPTIMIZATION = optimizeFixture as unknown as AIOptimization;
// Real sandbox measurements from the fixture script.
export const BENCHMARK = benchmarkFixture as unknown as BenchmarkComparison;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Handler = (body: Record<string, unknown>) => Response;

/** Stub fetch with a fake API. `analyze` decides the /analyze response; `routes` overrides other POST endpoints. */
export function stubApi(
  analyze: (body: { source: string }) => Response = () => json(SLOPPY),
  { ai = false, routes = {} }: { ai?: boolean; routes?: Record<string, Handler> } = {},
) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    const route = Object.keys(routes).find((r) => url.endsWith(r));
    if (route) return routes[route](body);
    if (url.endsWith("/api/v1/analyze")) return analyze(body);
    if (url.endsWith("/api/v1/methodology")) return json(METHODOLOGY);
    if (url.endsWith("/api/v1/health")) return json(ai ? HEALTH_AI : HEALTH);
    if (url.endsWith("/api/v1/compare")) return json(COMPARISON);
    if (url.endsWith("/api/v1/benchmark")) return ai ? json(BENCHMARK) : json({ detail: "Benchmarking is disabled" }, 503);
    if (url.endsWith("/api/v1/explain") || url.endsWith("/api/v1/optimize"))
      return ai ? json(url.endsWith("/explain") ? EXPLANATION : OPTIMIZATION) : json({ detail: "AI off" }, 503);
    return json({ detail: "Not Found" }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export { json };
