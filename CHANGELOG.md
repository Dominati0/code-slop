# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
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
