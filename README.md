# Code Slop

> Your code works. But is it good?

An open-source code intelligence tool that detects code bloat, analyzes
algorithmic complexity, and helps developers write simpler, more efficient code.

Code Slop combines deterministic static analysis, AI reasoning grounded in
those findings, and measured benchmarks. Static analysis always works on its
own, without an AI API key.

**Status: v0.2.0.** Static analysis covers Python, JavaScript, TypeScript, C,
C++, Java and Go. The analysis engine, CLI, API, web app, optional AI features
(Python) and sandboxed benchmarking (Python) all work and are tested. See the [release notes](docs/releases/v0.2.0.md) and
[CHANGELOG.md](CHANGELOG.md).

## What it finds today (Python)

60 rules across seven quality dimensions (32 of them apply to Python), including
unused variables, unreachable code, duplicated expressions, excessive nesting,
high cyclomatic complexity, loop-invariant work, list membership tests and
`count` / `index` scans inside loops, lists used as queues, sorting to take a
minimum, single-method classes, trivial wrappers, bare `except:`, mutable default
arguments, loops that run once, values compared with themselves, nested `if`s
that are one condition, unused imports, redundant conversions, handlers that
only rethrow, HTTP calls without a timeout, placeholder code ("In a real application, you would…"),
elided code (`# ... existing code ...`), placeholder secrets (`"your_api_key_here"`) and length checks
around loops that already handle the empty case. See
[docs/rules.md](docs/rules.md).

## Teaching it what slop looks like

The [slop corpus](tests/fixtures/slop-corpus/README.md) is a set of annotated
examples of the code coding assistants tend to write, each with why it is slop,
a clean rewrite, and how Code Slop detects it. Patterns that can be told apart
from legitimate code became rules (CS031–CS043 and CS064–CS066, checked against about 25,000
real-world files, and CS064–CS066 against another 19,000 with
`benchmarks/real_world.py`); efficiency rewrites are backed by measurements
(`codeslop bench` and small C/C++/Node harnesses). The rest are
[AI-style signals](docs/ai-style.md): a heuristic reported with every analysis,
never a claim of authorship and never part of the score.

Every finding has a rule ID, severity, location, evidence, a confidence score
and a suggested fix. Every point deducted from the 0–100 quality score is
traced to a finding or a metric, and the overall score can never hide a file
full of findings behind dimensions that had none. See
[docs/scoring.md](docs/scoring.md).
For C and C++ the report also lists what is already done right (a `scanf`
width that fits its buffer, a checked `malloc`, …); these strengths are never
scored. See [docs/strengths.md](docs/strengths.md).

Time and space complexity are estimated only when static evidence supports it,
and reported as `unknown` with a reason otherwise.

## JavaScript and TypeScript

`.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.mts` and `.cts` files are parsed
with Tree-sitter. 24 of the 60 rules are implemented for them; the others rest
on Python or C semantics that JavaScript does not share and are skipped (see
[docs/rules.md](docs/rules.md#javascript-and-typescript)). Metrics and scoring
use the same definitions as for Python, and so do the conservative Big-O
estimates: they model the usual costs of arrays, strings, `Set` and `Map`, and
report `unknown` when a loop bound, a call or a value's type cannot be read
from the code (TypeScript annotations help). The Optimization Lab, AI features
and benchmarks remain Python only.

```bash
uv run codeslop analyze examples/sloppy.js
cat snippet.ts | uv run codeslop analyze - --language typescript
```

## C and C++

`.c`, `.h`, `.cpp`, `.cc`, `.cxx`, `.hpp` and the other usual C++ extensions
are parsed with Tree-sitter, one file at a time and without the preprocessor.
39 rules are implemented for C and 43 for C++ (see
[docs/rules.md](docs/rules.md#c-and-c)), including C-specific ones for
assignments that change nothing, temporaries that only relay a value, loops
without an effect, unused includes and definitions, and unbounded string
writes (`gets`, `sprintf`, `strcpy`, `scanf("%s")`), sizes larger than their buffer
and allocations used before a NULL check. Big-O estimates use the specified
costs of the C library and the C++ standard library (`strlen` is O(n),
`push_back` O(1), `std::set` lookups O(log n), `std::sort` O(n log n)), and say
`unknown` for macros, calls into other files, `while` loops and recursion.
Macros the grammar cannot read are listed in the report and skipped rather
than guessed at.

```bash
uv run codeslop analyze examples/sloppy.c examples/sloppy.cpp
```

## Java and Go

`.java` and `.go` files are parsed with Tree-sitter. 21 rules are implemented
for Java and 18 for Go (see [docs/rules.md](docs/rules.md#java)), including
their own: comparing strings with `==` (CS060) and `catch` blocks that only
print the stack trace (CS061) in Java, `defer` inside a loop (CS062) and
`errors.New(fmt.Sprintf(…))` (CS063) in Go. Rules the compiler already enforces
are left out (unreachable code in Java, unused variables and imports in Go).
Big-O estimates use the documented costs of the JDK collections
(`ArrayList.contains` O(n), `HashMap.get` O(1), `TreeMap` O(log n)) and of Go's
built-ins and standard library (`append` amortised O(1), `sort.Ints`
O(n log n)), and say `unknown` for calls into other files, `while` loops,
`range` over a channel and recursion.

```bash
uv run codeslop analyze examples/Sloppy.java examples/sloppy.go
```

The engine's core stays dependency-free: Tree-sitter parsing comes from the
optional extras `codeslop-engine[javascript]`, `[cpp]`, `[java]` and `[go]`,
which the CLI and API install.

## Quick start

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run codeslop analyze examples/sloppy.py             # terminal report
uv run codeslop analyze examples/sloppy.py --explain   # with evidence, rationale and fixes
uv run codeslop analyze examples/sloppy.c --fix        # repair what can be repaired safely (shows a diff first)
uv run codeslop analyze examples/sloppy.c --learn      # learning mode: the idea + an exercise per finding
uv run codeslop analyze src/ --format json             # JSON for tooling
uv run codeslop analyze src/ --fail-under 80           # quality gate for CI
uv run codeslop bench slow.py -F dedupe --against fast.py  # measure two versions in a sandbox
```

In VS Code, [apps/vscode](apps/vscode/README.md) shows the same ▶ and ✓ marks in the gutter, the findings as
squiggles and the safe fixes as quick fixes.
What `--fix` repairs, and when it refuses: [docs/fixes.md](docs/fixes.md).
Full CLI reference, exit codes and the JSON shape: [apps/cli/README.md](apps/cli/README.md).

The engine can also be used as a library:

```python
from codeslop_engine import analyze

report = analyze(open("main.py").read(), filename="main.py")
print(report.score.overall, [f.rule_id for f in report.findings])
```

A full JSON report for that file is in
[examples/sloppy.report.json](examples/sloppy.report.json).

Run the web app (two terminals):

```bash
uv run uvicorn codeslop_api.main:app --reload     # API on :8000, reference at /api/docs
cd apps/web && npm install && npm run dev         # web app on http://localhost:5173
```

The web app has a landing page with a live example analysis, an analyzer with a
Monaco editor and results dashboard, a full report page with JSON export, and
documentation rendered from the engine's own rule catalogue and scoring weights.
The Optimization Lab compares the current code with a proposed version
(written by you or by the AI) and reports syntax, interface, score, finding and
complexity changes. Security and privacy details: [docs/security.md](docs/security.md).

### Optional AI

Set a provider on the API to enable AI explanations and rewrite proposals:
Claude (`CODESLOP_AI_PROVIDER=anthropic`, then `ant auth login` or set
`ANTHROPIC_API_KEY`) or any OpenAI-compatible API, including local models
through Ollama or LM Studio. The AI receives the engine's findings, its claims
are checked against them, and proposals are validated by the engine. Code is
sent to a provider only after the user agrees. See [docs/ai.md](docs/ai.md).

### Benchmarks

`codeslop bench` and the Lab's **Measure it** panel run a function on
generated inputs in a separate, resource-limited, network-isolated process and
report median time, peak memory, whether both versions return the same output,
and the observed growth rate. The API ships with benchmarking off because it
runs submitted code. See [docs/benchmarking.md](docs/benchmarking.md).

## Deploy

### In the browser, on GitHub Pages (free, no server)

**Try it: https://dominati0.github.io/code-slop/**

The [Pages workflow](.github/workflows/pages.yml) publishes a static build of the web app on every push to
`main`. The engine itself runs in the visitor's browser: Python through [Pyodide](https://pyodide.org)
(CPython compiled to WebAssembly) and JavaScript, TypeScript, C, C++, Java and Go through web-tree-sitter with the same
grammar versions as the Python package. Code never leaves the page, and the results match the CLI and the API.
The static build has no AI and no benchmarks, and the first analysis downloads the engine (about 13 MB, then
cached). Build it locally with `cd apps/web && npm run build:pages`. One-time setup in a fork:
**Settings → Pages → Source: GitHub Actions**.

How it works: [apps/web/engine/codeslop_browser.py](apps/web/engine/codeslop_browser.py) provides the parts of
py-tree-sitter the engine uses, built from a tree that the browser flattens in one pass;
`apps/web/engine/check_shim.py` runs the whole engine test suite through that bridge in CI.

### One click, on Render (free plan)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Dominati0/code-slop)

[render.yaml](render.yaml) describes one free web service built from the
[Dockerfile](Dockerfile): the API serves the web app and `/api` from one HTTPS
URL. The public setup keeps AI off (no keys, no code sent to a third party),
keeps benchmarks off (they run submitted code), and keeps rate limiting on.
Free services sleep after 15 minutes without traffic, so the first visit after
that takes about a minute.

The same image runs anywhere Docker does:

```bash
docker build -t codeslop .
docker run -p 8000:8000 codeslop   # then open http://localhost:8000
```

Rate limits are per client IP as the app sees it. Behind Render's proxy that is
the proxy's address, so the limit is shared by all visitors; that is the safe
default, because `X-Forwarded-For` can be forged by clients.

### Manual

Build the web app once. The API then serves it and the `/api` routes from a
single origin:

```bash
cd apps/web && npm ci && npm run build && cd ../..
CODESLOP_ENV=production CODESLOP_WEB_DIST=apps/web/dist \
  uv run uvicorn codeslop_api.main:app --host 0.0.0.0 --port 8000
```

Put a reverse proxy with TLS in front, and set
`CODESLOP_TRUST_PROXY_HEADERS=true` so rate limits apply per client. AI and
benchmarks stay off unless you enable them. Every setting is listed in
[.env.example](.env.example), and the security notes are in
[docs/security.md](docs/security.md).

## Development

```bash
uv run pytest            # engine + API tests
uv run ruff check .      # lint
cd apps/web && npm test  # web tests
```

Architecture and design decisions: [docs/architecture.md](docs/architecture.md).
Panduan pemula berbahasa Indonesia: [docs/panduan.md](docs/panduan.md).
Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | Foundation: monorepo, engine package, API, web shell, tests, CI | done |
| 2 | Python static analysis: parsing, complexity, redundancy, findings, scoring | done |
| 3 | CLI: `codeslop analyze`, terminal reports, JSON output | done |
| 4 | Web app: landing page, Monaco analyzer, dashboard, reports | done |
| 5 | AI integration: provider adapter, explanations, optimization proposals | done |
| 6 | Benchmarking: sandboxed runtime and memory comparison | done |
| 7 | Release v0.1.0 | done |
| 8 | JavaScript, TypeScript, C and C++ through Tree-sitter (v0.2.0) | done |

Next: the Optimization Lab, AI features and benchmarks for the new languages,
and publishing to PyPI.

## Principles

* Never fake results. Every number in a report is computed from your code.
* Heuristics are labelled as heuristics, with confidence.
* AI-style pattern detection is a separate, uncertain assessment of stylistic
  signals, never a claim about authorship and never part of the quality score.
* AI output is checked by the engine and labelled; static analysis never needs it.
* Your code is never executed by the analyzer. Benchmarks run it only on request, in a sandboxed process.

## License

MIT. See [LICENSE](LICENSE).

*Less code. Less complexity. Better engineering.*
