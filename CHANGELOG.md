# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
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
