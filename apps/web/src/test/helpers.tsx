import { vi } from "vitest";
import methodology from "./fixtures/methodology.json";
import sloppyReport from "./fixtures/sloppy.report.json";
import syntaxErrorReport from "./fixtures/syntax-error.report.json";
import type { AnalysisReport, Methodology } from "../lib/types";

// Fixtures are real API responses, regenerated with `npm run fixtures` (see package.json).
export const SLOPPY = sloppyReport as unknown as AnalysisReport;
export const SYNTAX_ERROR = syntaxErrorReport as unknown as AnalysisReport;
export const METHODOLOGY = methodology as unknown as Methodology;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** Stub fetch with a fake API. `analyze` decides the /analyze response. */
export function stubApi(analyze: (body: { source: string }) => Response = () => json(SLOPPY)) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith("/api/v1/analyze")) return analyze(JSON.parse(String(init?.body)));
    if (url.endsWith("/api/v1/methodology")) return json(METHODOLOGY);
    if (url.endsWith("/api/v1/health"))
      return json({ status: "ok", api_version: "0.1", engine_version: SLOPPY.engine_version, supported_languages: ["python"] });
    return json({ detail: "Not Found" }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export { json };
