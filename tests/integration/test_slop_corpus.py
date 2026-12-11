"""The slop corpus (tests/fixtures/slop-corpus): every entry is complete, its listed rules fire on the slop
version and not on the clean rewrite, and the rewrite never scores worse."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from codeslop_engine import analyze

CORPUS = Path(__file__).parent.parent / "fixtures" / "slop-corpus"
MANIFEST = json.loads((CORPUS / "corpus.json").read_text())["entries"]
DETECTION = {"rule", "planned", "estimate", "heuristic"}
CATEGORIES = {"slop", "efficiency", "reliability"}


def _analyze(entry: dict, variant: str):
    path = CORPUS / entry["path"] / entry[variant]
    return analyze(path.read_text(), filename=path.name)


def test_manifest_is_consistent():
    ids = [e["id"] for e in MANIFEST]
    assert len(ids) == len(set(ids))
    for e in MANIFEST:
        assert e["detection"] in DETECTION, e["id"]
        assert e["category"] in CATEGORIES, e["id"]
        assert e["why"] and e["fix"], e["id"]
        for variant in ("slop", "clean"):
            assert (CORPUS / e["path"] / e[variant]).is_file(), (e["id"], variant)
        if e["detection"] == "rule":
            assert e["rules"], f"{e['id']} is detected by a rule but lists none"


def test_readme_is_generated_from_the_manifest():
    import importlib.util

    spec = importlib.util.spec_from_file_location("slop_corpus", CORPUS.parents[2] / "benchmarks" / "slop_corpus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = module.render_readme(MANIFEST)
    assert (CORPUS / "README.md").read_text() == expected, "run: uv run python benchmarks/slop_corpus.py --readme"


@pytest.mark.parametrize("entry", MANIFEST, ids=[e["id"] for e in MANIFEST])
def test_entry(entry):
    slop = _analyze(entry, "slop")
    clean = _analyze(entry, "clean")
    assert slop.parsed and clean.parsed
    slop_rules = {f.rule_id for f in slop.findings}
    clean_rules = {f.rule_id for f in clean.findings}
    assert set(entry["rules"]) <= slop_rules, f"missing on slop: {set(entry['rules']) - slop_rules}"
    assert not set(entry["rules"]) & clean_rules, f"fires on the clean rewrite: {set(entry['rules']) & clean_rules}"
    assert clean.score.overall >= slop.score.overall
