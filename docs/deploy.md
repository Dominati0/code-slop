# Deploying Code Slop

Three ways to put the web app online. None of them needs an AI key.

## In the browser, on GitHub Pages (free, no server)

**Try it: https://dominati0.github.io/code-slop/**

The [Pages workflow](../.github/workflows/pages.yml) publishes a static build of the web app on every push to
`main`. The engine itself runs in the visitor's browser: Python through [Pyodide](https://pyodide.org)
(CPython compiled to WebAssembly) and JavaScript, TypeScript, C, C++, Java and Go through web-tree-sitter with the same
grammar versions as the Python package. Code never leaves the page, and the results match the CLI and the API.
The static build has no AI and no benchmarks, and the first analysis downloads the engine (about 13 MB, then
cached). Build it locally with `cd apps/web && npm run build:pages`. One-time setup in a fork:
**Settings → Pages → Source: GitHub Actions**.

How it works: [apps/web/engine/codeslop_browser.py](../apps/web/engine/codeslop_browser.py) provides the parts of
py-tree-sitter the engine uses, built from a tree that the browser flattens in one pass;
`apps/web/engine/check_shim.py` runs the whole engine test suite through that bridge in CI.

## One click, on Render (free plan)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Dominati0/code-slop)

[render.yaml](../render.yaml) describes one free web service built from the
[Dockerfile](../Dockerfile): the API serves the web app and `/api` from one HTTPS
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

## Manual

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
[.env.example](../.env.example), and the security notes are in
[docs/security.md](security.md).

