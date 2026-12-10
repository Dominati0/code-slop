"""Regenerate the web test fixtures from the real API. Run: npm run fixtures

AI fixtures go through the real API and the real validation layer; only the model's raw answer is canned
(a fake provider stands in for the network call), so the shapes match what the server sends.
"""

import json
from pathlib import Path

from codeslop_ai import AIConfig
from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "apps/web/src/test/fixtures"

DEDUPE = (
    "def dedupe(items):\n    seen = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.append(x)\n    return seen\n"
)
FASTER = (
    "def dedupe(items):\n    seen = set()\n    out = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.add(x)\n            out.append(x)\n    return out\n"
)


class CannedProvider:
    name = "anthropic"
    model = "claude-opus-5-5"

    def generate_json(self, *, schema_name, **_):
        if schema_name == "code_slop_explanation":
            return {
                "summary": "The membership test on a list makes dedupe O(n^2); a set would make it O(n log n).",
                "findings": [{"finding_id": 0, "explanation": "`x not in seen` scans the list on every iteration.",
                              "improved_snippet": "seen = set()"}],
                "overengineering": [],
                "tradeoffs": [{"function": "dedupe", "discussion": "A set needs hashable items."}],
                "ai_style": {"assessment": "insufficient_evidence", "signals": [], "reasoning": "Too short to say."},
            }
        return {"proposed_code": FASTER, "summary": "Track seen items in a set.",
                "changes": [{"description": "Use a set for membership tests.", "finding_ids": [0]}],
                "expected_effects": "Linear time in the number of items."}


client = TestClient(create_app(Settings(rate_limit_per_minute=0)))
# "full" server: AI (canned model answer) and benchmarks enabled. Benchmark numbers are real measurements.
ai_client = TestClient(create_app(Settings(rate_limit_per_minute=0, ai_rate_limit_per_minute=0,
                                           bench_rate_limit_per_minute=0, benchmarks_enabled=True,
                                           ai=AIConfig(provider="anthropic")), provider=CannedProvider()))
source = (ROOT / "examples/sloppy.py").read_text()
js_source = (ROOT / "examples/sloppy.js").read_text()
cpp_source = (ROOT / "examples/sloppy.cpp").read_text()
ai_body = {"source": DEDUPE, "filename": "dedupe.py", "third_party_consent": True}
fixtures = {
    "sloppy.report.json": client.post("/api/v1/analyze", json={"source": source, "filename": "sloppy.py"}),
    "sloppy-js.report.json": client.post("/api/v1/analyze", json={"source": js_source, "filename": "sloppy.js"}),
    "sloppy-cpp.report.json": client.post("/api/v1/analyze", json={"source": cpp_source, "filename": "sloppy.cpp"}),
    "syntax-error.report.json": client.post("/api/v1/analyze", json={"source": "def f(:\n", "filename": "bad.py"}),
    "methodology.json": client.get("/api/v1/methodology"),
    "health.json": client.get("/api/v1/health"),
    "health-ai.json": ai_client.get("/api/v1/health"),
    "dedupe.report.json": client.post("/api/v1/analyze", json={"source": DEDUPE, "filename": "dedupe.py"}),
    "compare.json": client.post("/api/v1/compare", json={"original": DEDUPE, "proposed": FASTER}),
    "explain.json": ai_client.post("/api/v1/explain", json=ai_body),
    "optimize.json": ai_client.post("/api/v1/optimize", json=ai_body),
    "benchmark.json": ai_client.post("/api/v1/benchmark", json={
        "original": DEDUPE, "proposed": FASTER, "function": "dedupe", "sizes": [100, 1000, 10000]}),
}
for name, response in fixtures.items():
    response.raise_for_status()
    (OUT / name).write_text(json.dumps(response.json(), indent=1) + "\n")
    print("wrote", OUT / name)
(OUT / "dedupe.json").write_text(json.dumps({"original": DEDUPE, "proposed": FASTER}, indent=1) + "\n")
