import { useEffect, useState, type ReactNode } from "react";
import { ErrorMessage, Loading } from "../components/StatusMessage";
import { getHealth } from "../lib/api";
import { capitalize } from "../lib/format";
import { GITHUB_URL } from "../lib/links";
import type { Health } from "../lib/types";
import { useMethodology } from "../lib/useMethodology";

const SECTIONS = [
  ["how-it-works", "How it works"],
  ["rules", "Analysis rules"],
  ["scoring", "Scoring"],
  ["cli", "CLI"],
  ["api", "API"],
  ["languages", "Languages"],
  ["privacy", "Privacy"],
];

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-16 border-t border-neutral-200 pt-8">
      <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
      <div className="mt-4 space-y-4 text-sm leading-6 text-neutral-700">{children}</div>
    </section>
  );
}

function Code({ children }: { children: string }) {
  return <pre className="overflow-x-auto bg-neutral-50 px-4 py-3 font-mono text-xs leading-5 text-black">{children}</pre>;
}

export default function Docs() {
  const methodology = useMethodology();
  const [health, setHealth] = useState<Health | null>(null);
  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 md:grid-cols-[11rem_1fr]">
      <nav aria-label="Documentation" className="md:sticky md:top-6 md:self-start">
        <ul className="space-y-1.5 text-sm">
          {SECTIONS.map(([id, label]) => (
            <li key={id}>
              <a href={`#${id}`} className="text-neutral-600 hover:text-black">
                {label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <div className="space-y-12">
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">Documentation</h1>
          <p className="mt-2 text-neutral-600">How Code Slop analyses code, and how to use it from the web, the terminal and HTTP.</p>
        </header>

        <Section id="how-it-works" title="How it works">
          <p>
            One analysis engine powers every interface. It parses the source with Python’s own parser, runs deterministic
            rules over the syntax tree, measures complexity metrics, and computes a transparent quality score. The web
            app calls it through the API; the CLI imports it directly. Results are identical.
          </p>
          <ol className="list-decimal space-y-1 pl-5">
            <li><b>Parse.</b> Syntax errors are reported with their location instead of failing.</li>
            <li><b>Rules.</b> Each finding has a rule ID, severity, location, evidence, confidence and a suggested fix.</li>
            <li><b>Metrics.</b> Lines, cyclomatic complexity, nesting, Halstead volume, maintainability index, and Big-O estimates.</li>
            <li><b>Score.</b> Seven dimensions, weighted into 0–100. Every deducted point names its cause.</li>
          </ol>
          <p>
            Values are labelled <i>measured</i> (counted from the code), <i>estimated</i> (derived under stated
            assumptions) or <i>unknown</i> (the evidence is insufficient). Code Slop prefers “unknown” to an invented
            Big-O.
          </p>
        </Section>

        <Section id="rules" title="Analysis rules">
          {methodology.kind === "loading" && <Loading label="Loading rules…" />}
          {methodology.kind === "error" && <ErrorMessage message={methodology.message} />}
          {methodology.kind === "ok" && (
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-neutral-300 text-xs text-neutral-500">
                  <th className="py-1.5 pr-3 font-normal">Rule</th>
                  <th className="py-1.5 pr-3 font-normal">Dimension</th>
                  <th className="py-1.5 font-normal">Detects</th>
                </tr>
              </thead>
              <tbody>
                {methodology.data.rules.map((r) => (
                  <tr key={r.rule_id} className="border-b border-neutral-100 align-top">
                    <td className="py-2 pr-3 font-mono text-xs">
                      {r.rule_id}
                      <br />
                      <span className="text-neutral-500">{r.name}</span>
                    </td>
                    <td className="py-2 pr-3 text-xs">{r.dimension}</td>
                    <td className="py-2">
                      {r.description}
                      <span className="mt-1 block text-xs text-neutral-500">{r.rationale}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>

        <Section id="scoring" title="Scoring">
          {methodology.kind === "ok" && (
            <>
              <Code>{methodology.data.formula.replaceAll("; ", "\n")}</Code>
              <div className="grid gap-8 sm:grid-cols-2">
                <table className="text-sm">
                  <caption className="mb-2 text-left text-xs text-neutral-500">Dimension weights</caption>
                  <tbody>
                    {Object.entries(methodology.data.weights).map(([dim, w]) => (
                      <tr key={dim}>
                        <td className="pr-6">{capitalize(dim)}</td>
                        <td className="text-right font-mono tabular-nums">{w.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <table className="text-sm">
                  <caption className="mb-2 text-left text-xs text-neutral-500">Severity points</caption>
                  <tbody>
                    {Object.entries(methodology.data.severity_points).map(([sev, p]) => (
                      <tr key={sev}>
                        <td className="pr-6">{sev}</td>
                        <td className="text-right font-mono tabular-nums">{p}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="font-medium text-black">Limitations</p>
              <ul className="list-disc pl-5">
                {methodology.data.limitations.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
              <p className="font-medium text-black">Complexity estimates assume</p>
              <ul className="list-disc pl-5">
                {methodology.data.complexity_assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </>
          )}
          <p>
            The full methodology, including metric deductions, is in{" "}
            <a className="underline underline-offset-4" href={`${GITHUB_URL}/blob/main/docs/scoring.md`}>
              docs/scoring.md
            </a>
            .
          </p>
        </Section>

        <Section id="cli" title="CLI">
          <p>Install from the repository with uv (Python 3.11+). No AI key or network access is needed.</p>
          <Code>{`git clone ${GITHUB_URL}.git && cd code-slop
uv sync
uv run codeslop analyze main.py              # terminal report
uv run codeslop analyze main.py --explain    # evidence, rationale, fixes
uv run codeslop analyze src/ --format json   # JSON for tooling
uv run codeslop analyze src/ --fail-under 80 # CI quality gate`}</Code>
          <p>
            Exit codes: <code>0</code> ok, <code>1</code> quality gate failed, <code>2</code> input error, <code>3</code>{" "}
            syntax error.
          </p>
        </Section>

        <Section id="api" title="API">
          <table className="w-full text-left text-sm">
            <tbody className="font-mono text-xs">
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">POST /api/v1/analyze</td>
                <td className="py-1.5 font-sans text-sm">{"{source, filename?, language?}"} → analysis report</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">GET /api/v1/methodology</td>
                <td className="py-1.5 font-sans text-sm">Scoring formula, weights and rule catalogue</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">GET /api/v1/health</td>
                <td className="py-1.5 font-sans text-sm">Service and engine versions</td>
              </tr>
            </tbody>
          </table>
          <Code>{`curl -s localhost:8000/api/v1/analyze \\
  -H 'content-type: application/json' \\
  -d '{"source": "def f(a=[]):\\n    return a\\n"}'`}</Code>
          <p>
            Interactive reference: <a className="underline underline-offset-4" href="/api/docs">/api/docs</a>. Requests are
            rate limited per client (60 analyses per minute by default) and sources above 200 KB are rejected.
          </p>
        </Section>

        <Section id="languages" title="Supported languages">
          <p>
            {health ? (
              <>Supported now: <b>{health.supported_languages.join(", ")}</b> (engine {health.engine_version}).</>
            ) : (
              <>Supported now: <b>Python</b>.</>
            )}{" "}
            JavaScript, TypeScript, C and C++ are planned, using Tree-sitter and Clang tooling.
          </p>
        </Section>

        <Section id="privacy" title="Privacy">
          <p>
            Code you analyse in the web app is sent to the Code Slop API, analysed in memory, and discarded when the
            request ends. It is never executed and never stored on the server. The browser keeps your current session in
            sessionStorage, which is cleared when you close the tab. Static analysis involves no third-party AI service.
          </p>
        </Section>
      </div>
    </div>
  );
}
