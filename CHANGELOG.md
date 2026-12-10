# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `codeslop_bench`: sandboxed benchmarking (separate process with memory, CPU,
  wall-clock and file limits, network namespace, audit hook). Measures median
  time, peak memory, output equality and observed growth on deterministic
  generated inputs.
- CLI: `codeslop bench FILE -F NAME [--against OTHER] [--input KIND] [--sizes ...]`,
  exit code 4 for sandbox failures or differing outputs.
- API: `POST /api/v1/benchmark` (off by default), benchmark status in `/health`.
- Web: "Measure it" panel in the Optimization Lab.
- `docs/benchmarking.md`.
- `codeslop_ai`: optional AI layer with Claude (Anthropic SDK, structured
  outputs, server-side refusal fallback) and OpenAI-compatible providers
  (OpenAI, Ollama, LM Studio). Explanations and rewrite proposals are grounded
  in the engine report and validated against it; unverified complexity claims
  are flagged. AI-style pattern assessment with a fixed non-attribution disclaimer.
- Engine: `compare()` for diff, score and dimension deltas, resolved and
  introduced findings, per-function complexity changes and static validation
  (syntax, public interface).
- API: `POST /api/v1/compare`, `/explain`, `/optimize`; AI status in `/health`;
  explicit third-party consent; separate AI rate limit.
- Web: Optimization Lab (side-by-side editors and diff, validation, complexity
  comparison, accept, copy, reject; works without AI) and an AI explanation
  panel on the report page, both behind a disclosure and consent.
- `docs/ai.md`.
- Web app: landing page with a live example analysis, analyzer (Monaco editor,
  file upload, findings linked to editor lines, metrics), report page with
  score breakdown, rule rationale, complexity reasoning and JSON download, and
  documentation rendered from the API.
- API: `POST /api/v1/analyze`, `GET /api/v1/methodology`, per-client rate
  limiting, request size limits, OpenAPI reference at `/api/docs`.
- `docs/security.md`.
- `codeslop` CLI (Typer + Rich): `analyze` for files, directories and stdin;
  `--format json`, `--output`, `--explain`; `--fail-under` and `--fail-on`
  quality gates; documented exit codes; `rules`; `--version`.
- Engine: a rationale for every rule, `get_rule()`, `scoring.finding_points()`,
  and the source line on rule deductions.
- Monorepo layout: engine package, FastAPI service, React web app shell, tests, CI.
- `codeslop_engine`: Python parsing with structured syntax errors, 17 static
  rules (CS001–CS017), metrics (LOC, cyclomatic complexity, nesting, Halstead
  volume, maintainability index), conservative time/space complexity estimates,
  and a transparent seven-dimension quality score.
- `GET /api/v1/health`.
