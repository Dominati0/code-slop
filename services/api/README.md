# codeslop-api

The Code Slop HTTP API (FastAPI). It calls the shared engine and contains no
analysis logic of its own.

```bash
uv run uvicorn codeslop_api.main:app            # http://localhost:8000, reference at /api/docs
```

Configuration is by environment variables (`CODESLOP_*`): see `.env.example`,
[docs/security.md](../../docs/security.md), [docs/ai.md](../../docs/ai.md) and
[docs/benchmarking.md](../../docs/benchmarking.md).
