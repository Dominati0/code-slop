# Security and privacy

## What the service does with your code

* The API analyses submitted source **in memory** and discards it when the
  request ends. Nothing is written to disk or a database.
* Submitted code is **never executed**. Static analysis only parses it.
* The web app keeps the current session (editor contents and the latest report)
  in the browser's `sessionStorage`, which is cleared when the tab closes.
* Static analysis and the Lab comparison use no third-party service.
* AI features are off unless the operator sets `CODESLOP_AI_PROVIDER`. When on,
  `GET /api/v1/health` names the destination, the web app shows it and asks for
  agreement before the first AI request in a session, and the API refuses AI
  requests without `third_party_consent: true`. See [ai.md](ai.md).
* Benchmarks are the only feature that runs submitted code. They are off in the
  API unless `CODESLOP_BENCHMARKS_ENABLED=true`, and they run in a separate,
  resource-limited, network-isolated process. See [benchmarking.md](benchmarking.md).
* AI-proposed code is parsed and analysed, never executed by the analyzer, and never written to
  a file. "Accept" only replaces the editor contents in the browser.

## Controls in place

| Control | Where | Default |
|---------|-------|---------|
| Source size limit | Engine (`EngineConfig.max_source_bytes`), API (`CODESLOP_MAX_SOURCE_BYTES`), web upload check | 200 KB in the API, 1 MB in the engine and CLI |
| Request body limit | API middleware, checked from `Content-Length` before parsing | 2 × source limit + 4 KB |
| Input validation | Pydantic request schema (`language` is an enum, `filename` ≤ 255 chars) | – |
| Rate limiting | API middleware, per client IP, POST requests only | 60 per minute (`CODESLOP_RATE_LIMIT_PER_MINUTE`, 0 disables) |
| CORS | Explicit allow-list (`CODESLOP_CORS_ORIGINS`) | `http://localhost:5173` |
| AI rate limiting | Separate, stricter limit on `/explain` and `/optimize` | 10 per minute (`CODESLOP_AI_RATE_LIMIT_PER_MINUTE`) |
| Benchmark sandbox | Separate process: 512 MB memory, 20 s CPU, 30 s wall clock, no file writes, no network namespace, audit hook | Off in the API (`CODESLOP_BENCHMARKS_ENABLED`), 5 per minute, 1 at a time, n ≤ 100,000 |
| AI output | Strict JSON schema, then checked against the engine report; unverifiable claims are marked | – |
| Secrets | Environment variables only (AI keys included); `.env` is git-ignored; the frontend talks to `/api` and holds no keys | – |

## Deployment notes

* The rate limiter is in-memory, so it limits each API process separately. With
  several instances, enforce limits at the reverse proxy or move them to a
  shared store.
* Behind a reverse proxy, set `CODESLOP_TRUST_PROXY_HEADERS=true` so the limiter
  uses `X-Forwarded-For`. Leave it off otherwise, because clients can forge the header.
* Serve the web build and the API from the same origin, so no CORS
  configuration is needed in production. Either set `CODESLOP_WEB_DIST` so the
  API serves the build itself, or proxy `/api` from your web server. The static
  handler only serves files inside that directory.

## Reporting a vulnerability

Please open a private security advisory on GitHub rather than a public issue.
