"""Explanations and optimization proposals, validated against the engine before they are returned."""

from __future__ import annotations

import ast
import re
from typing import Any

from codeslop_engine import AnalysisReport, compare
from pydantic import ValidationError

from .prompts import explain_prompt, optimize_prompt
from .providers import Provider, ProviderError
from .schemas import ExplainOutput, OptimizeOutput, strict_schema

AI_STYLE_DISCLAIMER = (
    "This is a heuristic reading of stylistic signals, not a determination of authorship. Code Slop cannot tell "
    "whether code was written by a person or a model, and this assessment never affects the quality score."
)
_BIG_O = re.compile(r"O\(\s*[^()]*(?:\([^()]*\)[^()]*)*\)")


def _normalise(notation: str) -> str:
    return re.sub(r"\s+|\*", "", notation).replace("²", "^2").replace("³", "^3").lower()


def _known_notations(*reports: AnalysisReport) -> set[str]:
    known = set()
    for report in reports:
        for fn in report.metrics.functions if report.metrics else []:
            for est in (fn.time_complexity, fn.space_complexity):
                if est.notation:
                    known.add(_normalise(est.notation))
    return known


def _unverified(text: str, known: set[str]) -> list[str]:
    """Big-O claims in ``text`` that the engine did not report."""
    return sorted({m.group(0) for m in _BIG_O.finditer(text) if _normalise(m.group(0)) not in known})


def _call(provider: Provider, system: str, user: str, model: type, name: str):
    data = provider.generate_json(system=system, user=user, schema=strict_schema(model), schema_name=name)
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ProviderError("The model's answer did not match the expected structure.") from exc


def _parses(code: str | None) -> bool | None:
    if code is None:
        return None
    try:
        ast.parse(code)
        return True
    except SyntaxError:
        return False


def explain(source: str, report: AnalysisReport, provider: Provider) -> dict[str, Any]:
    if not report.parsed:
        raise ValueError("Cannot explain code that does not parse.")
    system, user = explain_prompt(source, report)
    out: ExplainOutput = _call(provider, system, user, ExplainOutput, "code_slop_explanation")

    line_count = len(source.splitlines())
    known = _known_notations(report)
    function_names = {fn.qualified_name for fn in report.metrics.functions} if report.metrics else set()
    dropped = 0

    findings = []
    seen: set[int] = set()
    for item in out.findings:
        if not 0 <= item.finding_id < len(report.findings) or item.finding_id in seen:
            dropped += 1
            continue
        seen.add(item.finding_id)
        finding = report.findings[item.finding_id]
        findings.append({
            "finding_id": item.finding_id,
            "rule_id": finding.rule_id,
            "line": finding.location.line,
            "explanation": item.explanation,
            "improved_snippet": item.improved_snippet,
            "snippet_parses": _parses(item.improved_snippet),
            "unverified_claims": _unverified(item.explanation + (item.improved_snippet or ""), known),
        })

    overengineering = []
    for item in out.overengineering:
        if not 1 <= item.line <= line_count:
            dropped += 1
            continue
        overengineering.append({**item.model_dump(),
                                "unverified_claims": _unverified(item.observation + item.simpler_alternative, known)})

    tradeoffs = []
    for item in out.tradeoffs:
        if item.function not in function_names:
            dropped += 1
            continue
        tradeoffs.append({**item.model_dump(), "unverified_claims": _unverified(item.discussion, known)})

    signals = [s.model_dump() for s in out.ai_style.signals if 1 <= s.line <= line_count]
    return {
        "provider": provider.name,
        "model": provider.model,
        "generated_by_ai": True,
        "summary": out.summary,
        "summary_unverified_claims": _unverified(out.summary, known),
        "findings": sorted(findings, key=lambda f: f["finding_id"]),
        "overengineering": overengineering,
        "tradeoffs": tradeoffs,
        "ai_style": {
            "assessment": out.ai_style.assessment,
            "signals": signals,
            "reasoning": out.ai_style.reasoning,
            "disclaimer": AI_STYLE_DISCLAIMER,
        },
        "dropped_items": dropped,
    }


def optimize(source: str, report: AnalysisReport, provider: Provider, *, filename: str | None = None) -> dict[str, Any]:
    if not report.parsed:
        raise ValueError("Cannot optimize code that does not parse.")
    system, user = optimize_prompt(source, report)
    out: OptimizeOutput = _call(provider, system, user, OptimizeOutput, "code_slop_optimization")

    comparison = compare(source, out.proposed_code, filename=filename)
    known = _known_notations(comparison.original, comparison.proposed)
    changes = [
        {"description": c.description,
         "finding_ids": [i for i in c.finding_ids if 0 <= i < len(report.findings)]}
        for c in out.changes
    ]
    return {
        "provider": provider.name,
        "model": provider.model,
        "generated_by_ai": True,
        "proposed_code": out.proposed_code,
        "summary": out.summary,
        "changes": changes,
        "expected_effects": out.expected_effects,
        "unverified_claims": _unverified(out.summary + out.expected_effects, known),
        "comparison": comparison.to_dict(),
    }
