"""Regenerate the web test fixtures from the real API. Run: npm run fixtures"""

import json
from pathlib import Path

from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "apps/web/src/test/fixtures"

client = TestClient(create_app(Settings(rate_limit_per_minute=0)))
source = (ROOT / "examples/sloppy.py").read_text()
fixtures = {
    "sloppy.report.json": client.post("/api/v1/analyze", json={"source": source, "filename": "sloppy.py"}),
    "syntax-error.report.json": client.post("/api/v1/analyze", json={"source": "def f(:\n", "filename": "bad.py"}),
    "methodology.json": client.get("/api/v1/methodology"),
}
for name, response in fixtures.items():
    response.raise_for_status()
    (OUT / name).write_text(json.dumps(response.json(), indent=1) + "\n")
    print("wrote", OUT / name)
