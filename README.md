# Code Slop

> Your code works. But is it good?

An open-source code intelligence tool that detects code bloat, analyzes
algorithmic complexity, and helps developers write simpler, more efficient code.

Code Slop combines deterministic static analysis, AI reasoning grounded in
those findings, and measured benchmarks. Static analysis always works on its
own, without an AI API key.

**Status: early development (Phase 6 of 7).** The Python analysis engine, the
CLI, the API, the web app, the optional AI features and sandboxed benchmarking
work and are tested. The v0.1.0 release is next; see the roadmap.

## What it finds today (Python)

17 rules across seven quality dimensions, including unused variables,
unreachable code, duplicated expressions, excessive nesting, high cyclomatic
complexity, loop-invariant work, list membership tests inside loops,
single-method classes, trivial wrappers, bare `except:` and mutable default
arguments. See [docs/rules.md](docs/rules.md).

Every finding has a rule ID, severity, location, evidence, a confidence score
and a suggested fix. Every point deducted from the 0–100 quality score is
traced to a finding or a metric. See [docs/scoring.md](docs/scoring.md).

Time and space complexity are estimated only when static evidence supports it,
and reported as `unknown` with a reason otherwise.

## Quick start

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run codeslop analyze examples/sloppy.py             # terminal report
uv run codeslop analyze examples/sloppy.py --explain   # with evidence, rationale and fixes
uv run codeslop analyze src/ --format json             # JSON for tooling
uv run codeslop analyze src/ --fail-under 80           # quality gate for CI
uv run codeslop bench slow.py -F dedupe --against fast.py  # measure two versions in a sandbox
```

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

## Development

```bash
uv run pytest            # engine + API tests
uv run ruff check .      # lint
cd apps/web && npm test  # web tests
```

Architecture and design decisions: [docs/architecture.md](docs/architecture.md).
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
| 7 | Release v0.1.0 | planned |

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
