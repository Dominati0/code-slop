# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-10

First release. Python is the only supported language.

### Added
- **Engine** (`codeslop-engine`, no dependencies):
  - Python parsing with structured syntax errors.
  - 17 static rules (CS001–CS017), each with a rationale.
  - Metrics: lines of code, cyclomatic complexity, nesting, Halstead volume and maintainability index.
  - Conservative time and space complexity estimates, reported as `unknown` when the evidence is insufficient.
  - A transparent seven-dimension quality score in which every deduction is traced.
  - `compare()`: diff, score and finding changes, per-function complexity, and validation of syntax and the public interface.
- **CLI** (`codeslop`):
  - `analyze` for files, directories and stdin, with text or JSON output, `--explain`, and the `--fail-under` and `--fail-on` quality gates.
  - `rules`.
  - `bench`, for sandboxed benchmarks.
  - Documented exit codes 0–4.
- **API** (`codeslop-api`, FastAPI):
  - `/analyze`, `/compare`, `/methodology` and `/health`.
  - Optional `/explain` and `/optimize` (AI) and `/benchmark` (sandbox).
  - Rate limits, size limits, explicit third-party consent for AI, and an OpenAPI reference at `/api/docs`.
  - Can serve the built web app from the same origin (`CODESLOP_WEB_DIST`).
- **Web app** (React, TypeScript, Tailwind, Monaco):
  - Landing page with a live example.
  - Analyzer with editor, findings and metrics.
  - Report page with JSON export.
  - Optimization Lab: side-by-side comparison, accept, copy, reject, and a "Measure it" benchmark panel.
  - Optional AI explanation panel.
  - Documentation rendered from the engine.
- **AI** (`codeslop-ai`, optional):
  - Providers: Claude (Anthropic SDK, structured outputs, server-side refusal fallback) and any OpenAI-compatible API (OpenAI, Ollama, LM Studio).
  - Answers are grounded in the engine report, and complexity claims the engine did not make are flagged as unverified.
  - An AI-style pattern assessment with a fixed non-attribution disclaimer, kept separate from the score.
- **Benchmarks** (`codeslop-bench`):
  - Each benchmark runs in a separate process with memory, CPU, wall-clock and file limits, a network namespace where available, and an audit hook.
  - Reports median time, peak memory, output equality and observed growth.
  - Off by default in the API.
- **Docs**: architecture (ADR-1 to ADR-10), scoring, rules, AI, benchmarking and security.
- CI on Python 3.11–3.13 and Node 22, plus a tag-triggered release workflow that builds wheels, sdists and the web bundle.

### Fixed (found by running Code Slop on its own source before release)
- CS003 no longer reports an expression as duplicated when a name in it is changed in place between the two occurrences, for example by `hits.popleft()`.
- CS008 no longer flags membership tests on a list that is rebuilt on every loop iteration, since such a list does not grow with the loop.

[Unreleased]: https://github.com/Dominati0/code-slop/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Dominati0/code-slop/releases/tag/v0.1.0
