import type { ReactNode } from "react";
import { ErrorMessage, Loading } from "../components/StatusMessage";
import { BROWSER_ENGINE } from "../lib/api";
import { capitalize, shortLanguage } from "../lib/format";
import { GITHUB_URL } from "../lib/links";
import { useHealth } from "../lib/useHealth";
import { useMethodology } from "../lib/useMethodology";

const SECTIONS = [
  ["how-it-works", "How it works"],
  ["rules", "Analysis rules"],
  ["scoring", "Scoring"],
  ["lab", "Optimization Lab"],
  ["ai", "AI features"],
  ["benchmarks", "Benchmarks"],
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
  const healthState = useHealth();
  const health = healthState.kind === "ok" ? healthState.data : null;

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
                  <th className="py-1.5 pr-3 font-normal">Languages</th>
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
                    <td className="py-2 pr-3 font-mono text-xs" data-testid={`languages-${r.rule_id}`}>
                      {r.languages.map(shortLanguage).join(" ")}
                    </td>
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

        <Section id="lab" title="Optimization Lab">
          <p>
            The Lab compares the current code with a proposed version, written by you or by the AI. The engine parses
            the proposal, checks that public functions, classes and signatures are unchanged, re-analyses it, and
            reports the score change, resolved and introduced findings, and the complexity of each function before and
            after. It works without AI.
          </p>
          <p>
            Static checks cannot prove the behaviour is the same, so every comparison says so. Nothing is executed and
            no file is overwritten: accepting a proposal only replaces the code in your analyzer session.
          </p>
        </Section>

        <Section id="ai" title="AI features">
          <p>
            AI is optional and off unless the server operator configures a provider: Claude through the Anthropic API,
            or any OpenAI-compatible API (OpenAI, or a local server such as Ollama or LM Studio). Keys stay on the
            server. {health && (health.ai.enabled ? (
              <>This server uses <b>{health.ai.destination}</b> with model <span className="font-mono">{health.ai.model}</span>.</>
            ) : BROWSER_ENGINE ? (
              <>This in-browser version has <b>no AI</b>: your code never leaves your computer.</>
            ) : (
              <>AI features are <b>off</b> on this server.</>
            ))}
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li><b>Explain</b> (report page): explanations of each finding, possible over-engineering, trade-offs, and an AI-style pattern assessment.</li>
            <li><b>Propose</b> (Lab): a rewrite that the engine then compares and validates.</li>
          </ul>
          <p>
            The model receives the code and the engine report and is told to stay within that evidence. Its answer is
            checked: references to findings, lines or functions that do not exist are removed, and any Big-O claim the
            engine did not report is marked as unverified. AI output never changes the quality score.
          </p>
          <p>
            The AI-style assessment only lists stylistic signals. It cannot tell who or what wrote the code and never
            claims to.
          </p>
          <Code>{`# on the API server
CODESLOP_AI_PROVIDER=anthropic       # default model: claude-opus-5-5
ant auth login                       # or set ANTHROPIC_API_KEY

CODESLOP_AI_PROVIDER=openai          # any OpenAI-compatible API
CODESLOP_AI_MODEL=llama3.1
CODESLOP_AI_BASE_URL=http://localhost:11434/v1`}</Code>
        </Section>

        <Section id="benchmarks" title="Benchmarks">
          <p>
            Benchmarks run a top-level function on generated inputs (lists, strings or integers of increasing size) and
            report the median time, peak memory, whether two versions return the same output, and the observed growth
            rate. They measure; they do not prove. Matching outputs on generated inputs are evidence, not a guarantee.
          </p>
          <p>
            Code runs in a separate Python process with memory, CPU and time limits, no file writes, no third-party
            packages and, where the server supports it, no network.{" "}
            {health &&
              (health.benchmarks.enabled ? (
                <>Benchmarks are <b>on</b> for this server.</>
              ) : (
                <>Benchmarks are <b>off</b> {BROWSER_ENGINE ? "in this in-browser version" : "on this server"}; run them locally with the CLI.</>
              ))}
          </p>
          <Code>{`uv run codeslop bench slow.py -F dedupe --sizes 100,1000,10000 --against fast.py`}</Code>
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
            syntax error, <code>4</code> benchmark failed or outputs differ.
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
                <td className="py-1.5 pr-4">POST /api/v1/compare</td>
                <td className="py-1.5 font-sans text-sm">{"{original, proposed, filename?}"} → diff, deltas, validation</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">POST /api/v1/explain</td>
                <td className="py-1.5 font-sans text-sm">{"{source, third_party_consent: true}"} → AI explanation (if configured)</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">POST /api/v1/optimize</td>
                <td className="py-1.5 font-sans text-sm">{"{source, third_party_consent: true}"} → AI proposal + comparison</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">POST /api/v1/benchmark</td>
                <td className="py-1.5 font-sans text-sm">{"{original, proposed?, function, input_kind, sizes}"} → measurements (if enabled)</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">GET /api/v1/methodology</td>
                <td className="py-1.5 font-sans text-sm">Scoring formula, weights and rule catalogue</td>
              </tr>
              <tr className="border-b border-neutral-100">
                <td className="py-1.5 pr-4">GET /api/v1/health</td>
                <td className="py-1.5 font-sans text-sm">Versions, and whether AI is enabled and where it sends code</td>
              </tr>
            </tbody>
          </table>
          <Code>{`curl -s localhost:8000/api/v1/analyze \\
  -H 'content-type: application/json' \\
  -d '{"source": "def f(a=[]):\\n    return a\\n"}'`}</Code>
          {BROWSER_ENGINE ? (
            <p>
              This in-browser version has no API server: the engine runs inside this page. Run the API yourself (see
              the README) to use these endpoints. Sources above 200 KB are rejected here too.
            </p>
          ) : (
            <p>
              Interactive reference: <a className="underline underline-offset-4" href="/api/docs">/api/docs</a>. Requests are
              rate limited per client (60 requests per minute by default, 10 for AI endpoints) and sources above 200 KB are rejected.
            </p>
          )}
        </Section>

        <Section id="languages" title="Supported languages">
          <p>
            {health ? (
              <>Supported now: <b>{health.supported_languages.join(", ")}</b> (engine {health.engine_version}).</>
            ) : (
              <>Supported now: <b>python, javascript, typescript, c, cpp, java, go</b>.</>
            )}
          </p>
          <p>
            Python is parsed with its own <code>ast</code> module. JavaScript and TypeScript (including JSX and TSX)
            are parsed with Tree-sitter, and the analyzer reports a syntax error instead of guessing when the parser
            finds one. The rules whose premise holds in JavaScript are implemented for it (see the Languages column
            above); the others are skipped, for example mutable default arguments, which JavaScript re-evaluates on
            every call. Big-O estimates follow the same rules as for Python, with the usual costs of arrays, strings,
            Set and Map (for example, <code>includes</code> on an array is O(n), <code>has</code> on a Set is O(1)),
            and say unknown when a loop bound, a call or a value&apos;s type cannot be read from the code.
          </p>
          <p>
            C and C++ are parsed with Tree-sitter too, one file at a time and without the preprocessor, so macros are
            not expanded. Real C and C++ code uses macros the grammar cannot read, so a file with a few unreadable
            spots is still analysed: the report lists them, rules skip them, and every function containing one gets
            an unknown estimate. Big-O estimates use the specified costs of the C library and the C++ standard library
            (for example, <code>strlen</code> is O(n), <code>push_back</code> on a <code>std::vector</code> is O(1),{" "}
            <code>std::set</code> lookups are O(log n) and <code>std::sort</code> is O(n log n)); a call to a macro or
            to a function in another file is unknown.
          </p>
          <p>
            Java and Go are parsed with Tree-sitter as well; like JavaScript, a file the grammar cannot read is a
            syntax error rather than a guess. Rules the compiler already enforces are not ported (unreachable code in
            Java, unused variables and imports in Go), and each language has rules of its own: comparing strings with{" "}
            <code>==</code> and handlers that only print the stack trace in Java, <code>defer</code> inside a loop and{" "}
            <code>errors.New(fmt.Sprintf(…))</code> in Go. Big-O estimates use the documented costs of the JDK
            collections (<code>ArrayList.contains</code> is O(n), <code>HashMap.get</code> is O(1),{" "}
            <code>TreeMap</code> is O(log n)) and of Go&apos;s built-ins and standard library (<code>append</code> is
            amortised O(1), <code>sort.Ints</code> is O(n log n)); a call to a method or package outside the file is
            unknown.
          </p>
          <p>The Optimization Lab, AI features and benchmarks are Python only for now.</p>
        </Section>

        <Section id="privacy" title="Privacy">
          <p>
            Code you analyse in the web app is sent to the Code Slop API, analysed in memory, and discarded when the
            request ends. It is never executed and never stored on the server. The browser keeps your current session in
            sessionStorage, which is cleared when you close the tab. Static analysis and the Lab comparison involve no
            third-party service. AI features, when the server enables them, send the code and its report to the
            provider named above, and only after you agree to it for that provider.
          </p>
        </Section>
      </div>
    </div>
  );
}
