// Web Worker that runs the Code Slop engine in the browser: Python via Pyodide, parsing for JavaScript,
// TypeScript, C and C++ via web-tree-sitter. Used by the static build (GitHub Pages), which has no API
// server. Everything stays on the visitor's machine; no code is sent anywhere.
import { Language, Parser } from "web-tree-sitter";
import { flatten } from "./flatten";

type Method = "health" | "methodology" | "analyze" | "compare" | "fix" | "lessons" | "downloads";
export interface EngineRequest {
  id: number;
  method: Method;
  args: (string | null)[];
}
export type EngineResponse =
  | { id: number; ok: true; body: unknown }
  | { id: number; ok: false; status?: number; detail: string };

interface PyodideAPI {
  runPython(code: string): unknown;
  unpackArchive(buffer: ArrayBuffer, format: string, options?: { extractDir?: string }): void;
  globals: { get(name: string): unknown };
  registerJsModule(name: string, module: object): void;
}

const ASSETS = `${import.meta.env.BASE_URL}browser-engine/`;
const assetUrl = (path: string) => new URL(ASSETS + path, self.location.origin).href;

const grammars = new Map<string, Language>();
let parser: Parser | null = null;
let ready: Promise<PyodideAPI> | null = null;

async function loadGrammar(name: string): Promise<void> {
  if (grammars.has(name)) return;
  grammars.set(name, await Language.load(assetUrl(`grammars/${name}.wasm`)));
}

/** Called synchronously from Python (codeslop_browser.Parser.parse). */
function parse(grammar: string, source: string) {
  const language = grammars.get(grammar);
  if (!language || !parser) throw new Error(`The ${grammar} parser is not loaded.`);
  parser.setLanguage(language);
  const tree = parser.parse(source);
  if (!tree) throw new Error("Parsing failed.");
  try {
    const flat = flatten(tree);
    return [flat.types, flat.fields, flat.ints, true];
  } finally {
    tree.delete();
  }
}

async function boot(): Promise<PyodideAPI> {
  const [{ loadPyodide }, engineZip] = await Promise.all([
    import(/* @vite-ignore */ assetUrl("pyodide/pyodide.mjs")) as Promise<{
      loadPyodide(options: { indexURL: string }): Promise<PyodideAPI>;
    }>,
    fetch(assetUrl("engine.zip")).then((r) => {
      if (!r.ok) throw new Error(`Could not download the engine (HTTP ${r.status}).`);
      return r.arrayBuffer();
    }),
    Parser.init({ locateFile: () => assetUrl("tree-sitter.wasm") }),
  ]);
  parser = new Parser();
  const pyodide = await loadPyodide({ indexURL: assetUrl("pyodide/") });
  pyodide.unpackArchive(engineZip, "zip", { extractDir: "/home/pyodide/engine" });
  pyodide.registerJsModule("codeslop_js", { parse });
  pyodide.runPython(`
import sys
sys.path.insert(0, "/home/pyodide/engine")
import codeslop_browser, codeslop_js

def _backend(grammar, source):
    types, fields, ints, utf16 = codeslop_js.parse(grammar, source).to_py()
    return list(types), list(fields), list(ints), bool(utf16)

codeslop_browser.install(_backend)
import codeslop_engine  # import once now, so the first analysis is not slower than the rest
`);
  return pyodide;
}

/** The files this worker fetched (Pyodide, the engine, grammars), for the landing page's offline panel. */
function downloads(): string {
  const entries = (self.performance?.getEntriesByType?.("resource") ?? []) as PerformanceResourceTiming[];
  const body = entries.map((e) => ({ name: e.name, bytes: e.encodedBodySize || e.transferSize || 0 }));
  return JSON.stringify({ ok: true, body });
}

async function call(method: Method, rawArgs: (string | null)[]): Promise<string> {
  if (method === "downloads") return downloads();
  const args = rawArgs.map((a) => a ?? undefined); // JS undefined becomes Python None (null would not)
  ready ??= boot().catch((err: unknown) => {
    ready = null; // let the next request try again
    throw err;
  });
  const pyodide = await ready;
  const browser = pyodide.globals.get("codeslop_browser") as Record<string, (...a: unknown[]) => unknown>;
  if (method === "analyze" || method === "compare" || method === "fix") {
    const [source, filename, language] =
      method === "compare" ? [args[0], args[2], null] : [args[0], args[1], args[2]];
    const needed = browser.grammars_for(source, filename, language) as { toJs(): string[]; destroy(): void };
    const names = needed.toJs();
    needed.destroy();
    await Promise.all(names.map(loadGrammar));
  }
  return browser[method](...args) as string;
}

self.onmessage = async (event: MessageEvent<EngineRequest>) => {
  const { id, method, args } = event.data;
  let reply: EngineResponse;
  try {
    const result = JSON.parse(await call(method, args)) as
      | { ok: true; body: unknown }
      | { ok: false; status: number; detail: string };
    reply = { id, ...result };
  } catch (err) {
    reply = { id, ok: false, detail: `The in-browser engine failed: ${(err as Error).message}` };
  }
  self.postMessage(reply);
};
