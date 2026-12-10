# Security and privacy

## What the service does with your code

* The API analyses submitted source **in memory** and discards it when the
  request ends. Nothing is written to disk or a database.
* Submitted code is **never executed**. Static analysis only parses it.
* The web app keeps the current session (editor contents and the latest report)
  in the browser's `sessionStorage`, which is cleared when the tab closes.
* Static analysis uses no third-party AI service. When AI features arrive
  (Phase 5), they will be opt-in and the UI will say clearly when code is sent
  to a third-party model provider.

## Controls in place

| Control | Where | Default |
|---------|-------|---------|
| Source size limit | Engine (`EngineConfig.max_source_bytes`), API (`CODESLOP_MAX_SOURCE_BYTES`), web upload check | 200 KB in the API, 1 MB in the engine and CLI |
| Request body limit | API middleware, checked from `Content-Length` before parsing | 2 × source limit + 4 KB |
| Input validation | Pydantic request schema (`language` is an enum, `filename` ≤ 255 chars) | – |
| Rate limiting | API middleware, per client IP, POST requests only | 60 per minute (`CODESLOP_RATE_LIMIT_PER_MINUTE`, 0 disables) |
| CORS | Explicit allow-list (`CODESLOP_CORS_ORIGINS`) | `http://localhost:5173` |
| Secrets | Environment variables only; `.env` is git-ignored; the frontend talks to `/api` and holds no keys | – |

## Deployment notes

* The rate limiter is in-memory, so it limits each API process separately. With
  several instances, enforce limits at the reverse proxy or move them to a
  shared store.
* Behind a reverse proxy, set `CODESLOP_TRUST_PROXY_HEADERS=true` so the limiter
  uses `X-Forwarded-For`. Leave it off otherwise, because clients can forge the header.
* Serve the web build and the API from the same origin (proxying `/api`), so no
  CORS configuration is needed in production.

## Reporting a vulnerability

Please open a private security advisory on GitHub rather than a public issue.
