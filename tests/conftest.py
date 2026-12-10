from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from codeslop_engine import AnalysisReport, analyze

FIXTURES = Path(__file__).parent / "fixtures"


def run(source: str, **kwargs) -> AnalysisReport:
    return analyze(textwrap.dedent(source), filename="snippet.py", **kwargs)


def rule_ids(report: AnalysisReport) -> list[str]:
    return [f.rule_id for f in report.findings]


@pytest.fixture
def fixture_source():
    def load(name: str) -> str:
        return (FIXTURES / "python" / name).read_text()

    return load
