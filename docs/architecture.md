# Architecture

```
code-slop/
├── packages/engine/        codeslop_engine: parsing, rules, metrics, scoring, compare (no core dependencies;
│                            treesitter/ holds what the Tree-sitter languages share; js/, cfamily/, java/ and
│                            golang/ hold the JavaScript/TypeScript, C/C++, Java and Go support, each behind an
│                            optional Tree-sitter extra)
├── packages/ai/            codeslop_ai: optional AI providers, prompts, output validation
├── services/api/           codeslop_api: FastAPI service that calls the engine
├── apps/cli/               codeslop CLI (Typer + Rich) that imports the engine directly
├── apps/web/               React + TypeScript + Tailwind + Monaco, talks only to the API
├── tests/{unit,integration,fixtures}
├── packages/bench/          codeslop_bench: sandboxed benchmark runner (stdlib only)
├── docs/  examples/  .github/workflows/
```

```
           ┌──────────┐     ┌──────────────┐
  user ──▶ │ CLI      │     │ Web (React)  │
           └────┬─────┘     └──────┬───────┘
                │ import           │ HTTP /api/v1
                │            ┌─────▼───────┐
                │            │ API FastAPI │──▶ codeslop_ai ──▶ Claude / OpenAI-compatible, codeslop_bench ──▶ sandbox process
                │            └─────┬───────┘
                ▼                  ▼ import
           ┌─────────────────────────────┐
           │ codeslop_engine             │
           │ parser → rules → metrics →  │
           │ scoring → AnalysisReport    │
           └─────────────────────────────┘
```

## Engine pipeline

1. **`parser`**: detects the language (extension, then shebang) and parses
   Python with the standard-library `ast`, and JavaScript, TypeScript, C and
   C++ with Tree-sitter (`js/parser.py`, `cfamily/parser.py`). Syntax errors
   become a structured `SyntaxErrorInfo` in the report, not an exception.
2. **`rules`**: each rule is defined once with `@rule(...)` (id, name,
   dimension, rationale and its Python check, which receives a `RuleContext`).
   Other languages register their own check for the same rule with
   `@implements(rule_id, *languages)`; the JS/TS checks in `js/rules.py` and
   the C/C++ checks in `cfamily/rules.py` receive a `TreeRuleContext`.
   `rules_for(language)` is what the analyzer runs.
3. **`metrics`** and **`complexity`**: size, McCabe complexity, nesting,
   Halstead volume, maintainability index and conservative Big-O estimates.
4. **`scoring`**: turns findings and metrics into seven dimension scores and a
   weighted overall score, recording every deduction.
5. **`analyzer.analyze()`** is the single public entry point. It returns an
   `AnalysisReport`; `report.to_dict()` is the JSON shape every interface emits.

## Decisions

**ADR-1: The engine has zero runtime dependencies.** It uses dataclasses rather
than Pydantic so it can be embedded anywhere (CLI, API, editor plugins, CI)
without dependency conflicts. The API defines its own Pydantic schemas at the
HTTP boundary.

**ADR-2: One serialisation path.** `AnalysisReport.to_dict()` is the only way a
report becomes JSON. The CLI's `--format json` and the API's `/analyze` will both
use it, so the shapes cannot drift. Reports carry `schema_version`.

**ADR-3: Unknown beats invented.** Complexity estimates return `unknown` with a
reason whenever static evidence is insufficient, and every metric is labelled
measured, estimated or unknown.

**ADR-4: Python first, via `ast`.** Python's own parser is exact and free.
Unsupported languages raise `UnsupportedLanguageError` instead of returning a
partial analysis.

**ADR-9: JavaScript and TypeScript via Tree-sitter, as an optional extra.**
Tree-sitter sits behind the same `parse()` interface, so the CLI, API and web
app only pass a language name. To keep ADR-1 for the core, the grammars are
the `codeslop-engine[javascript]` extra (the CLI and API depend on it); without
it, JS/TS are simply not in `SUPPORTED_LANGUAGES`. A rule keeps one id, name
and rationale across languages, and each language implements only the rules
whose premise holds for it. Tree-sitter recovers from errors, but the engine
treats any ERROR or MISSING node as a syntax error rather than analysing a
guessed tree. Big-O estimation (`js/complexity.py`) follows the Python
estimator's contract and order representation, modelling JavaScript's
built-in costs; anything it cannot read is `unknown` with a reason.

**ADR-10: C and C++ via Tree-sitter, sharing the JavaScript plumbing.** C and
C++ follow ADR-9: the grammars are the `codeslop-engine[cpp]` extra (the CLI
and API depend on it), and a rule keeps its id and rationale and is implemented
only where its premise holds. What every Tree-sitter language needs (node
helpers, the rule context, the metrics with their Python formulas, and the
counted-loop analysis behind Big-O) lives once in `treesitter/`; each language
package supplies only its node types and costs, so JavaScript and C/C++ cannot
drift apart. Clang tooling was considered and not chosen: it needs a compiler
toolchain and the project's build flags to be useful, while Tree-sitter reads a
single pasted file. The price is that files are read without the preprocessor.
Because real C/C++ is full of macros the grammar cannot read, ERROR nodes do not
reject the file as they do for JavaScript: a file is analysed when its
unreadable spots cover at most a quarter of it, the spots are listed as a
limitation, rules skip them and any function containing one gets an `unknown`
estimate. Clang-based analysis could later be added for projects that provide a
compilation database.

**ADR-11: Java and Go via Tree-sitter, with a shared estimator.** Java and Go follow ADR-9 and ADR-10: the
grammars are the `codeslop-engine[java]` and `codeslop-engine[go]` extras (the CLI and API depend on them), a rule
keeps its id and rationale, and a rule the compiler already enforces (unreachable code in Java, unused variables
and imports in Go) is not ported. Neither language has a preprocessor, so as for JavaScript any ERROR node makes
the file a syntax error. Their Big-O estimates share one estimator (`treesitter/estimate.py`): each language
supplies where its loops keep their parts, the collection kinds its declarations reveal (`List<T>`, `[]T`,
`map[K]V`) and the costs of the library calls it knows; anything else is `unknown`. The counted-loop and pattern
code in `treesitter/` grew a few fields (`init_field`, `clause_type`, `update_types`) so Java's `init` and Go's
`for_clause` / `i++` statements reuse it unchanged.

**ADR-5: uv workspace for Python, npm for the web app.** The engine, API and
CLI are workspace members with a single lockfile.

**ADR-7: The CLI renders, it does not analyse.** `codeslop_cli` contains path
handling, terminal rendering and exit codes only. Everything it shows, including
the rule rationale in `--explain` and each finding's score impact, comes from the
engine. Its JSON output for one file is exactly `AnalysisReport.to_dict()`.

**ADR-8: The web app has no analysis logic and almost no dependencies.** It
renders the API's report JSON and the `/methodology` endpoint (rules, weights,
limitations), so the docs page cannot drift from the engine. Routing is a
40-line history-API router; Monaco is bundled locally and lazy-loaded only on
the analyzer page, with only the Python, JavaScript, TypeScript and C/C++ grammars
registered (syntax colouring only, no TypeScript language service). Web test fixtures are
real API responses regenerated with `npm run fixtures`.

**ADR-6: Untrusted code is never executed by the engine or the API.** Static
analysis only reads source. Benchmarking (Phase 6) will run in an isolated
sandbox process with resource limits, never inside the API process.

**ADR-9: AI explains and proposes; the engine decides.** `codeslop_ai` is a
separate, optional package with a two-method provider protocol, so the engine,
CLI and score never depend on it. The model gets the engine report as evidence
and must answer in a strict JSON schema; the service then drops references to
findings, lines or functions that do not exist, flags Big-O claims the engine
did not make, and passes proposed code through `codeslop_engine.compare`. The
comparison is the only thing the UI presents as checked. Provider SDK calls are
the only code that differs between providers, and tests exercise them with fake
clients so no test touches the network.

**ADR-10: Benchmarks measure in a throwaway process, and the API keeps them off
by default.** `codeslop_bench` sends a JSON job to `python -I -S` running
`_child.py`. The child sets its own resource limits and installs an audit hook
before compiling submitted code, then generates inputs itself from a seed, so
large inputs never cross the pipe. Only timings, memory and an output digest
come back. Setting the limits inside the child avoids `preexec_fn`, which is
unsafe in a threaded server. Network isolation uses an unprivileged network
namespace where Linux allows it. The result reports whether that worked, and
never claims isolation it did not get. Measured growth is reported as an
exponent with its sizes and is never turned into a Big-O claim.
