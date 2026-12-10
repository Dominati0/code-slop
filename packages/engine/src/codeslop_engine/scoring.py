"""Transparent, deterministic quality scoring. Methodology: docs/scoring.md.

Every point deducted from a dimension is recorded as a :class:`Deduction` that
names the finding or metric that caused it. No LLM is involved.

The overall score is the lower of two numbers. The weighted average of the dimension scores shows how
balanced quality is, but each dimension can only cost its weight's share of the total, so findings that pile
up in two or three dimensions are diluted: a file with a problem every ten lines could still average 85.
The issue bound is 100 minus the findings' points per 100 lines of code, every finding counted in full, so
the amount of slop always shows, and a long file is judged by the same rate as a short one.
"""

from __future__ import annotations

import math
import re

from .models import Deduction, Dimension, DimensionScore, FileMetrics, Finding, QualityScore, Severity, ValueKind

WEIGHTS: dict[Dimension, float] = {
    Dimension.EFFICIENCY: 0.20,
    Dimension.COMPLEXITY: 0.15,
    Dimension.REDUNDANCY: 0.15,
    Dimension.READABILITY: 0.15,
    Dimension.MAINTAINABILITY: 0.15,
    Dimension.SIMPLICITY: 0.10,
    Dimension.RELIABILITY: 0.10,
}
SEVERITY_POINTS: dict[Severity, float] = {
    Severity.INFO: 2.0,
    Severity.LOW: 6.0,
    Severity.MEDIUM: 12.0,
    Severity.HIGH: 20.0,
}
AVG_COMPLEXITY_TARGET = 5.0
MI_TARGET = 65.0
LONG_LINE = 100

FORMULA = (
    "overall = min(dimension_average, issue_bound); "
    "dimension_average = Σ weight[d] × score[d]; "
    "score[d] = max(0, 100 − Σ deductions[d]); "
    "issue_bound = max(0, 100 − issue_density); "
    "issue_density = Σ severity_points × confidence over all findings × 100 ÷ max(100, code_lines); "
    "finding deduction = severity_points × confidence ÷ size_factor, "
    "size_factor = max(1, √(code_lines ÷ 100))"
)
LIMITATIONS = [
    "Scores reflect only what the static rules and metrics can see; a high score is not proof of good design.",
    "Rules are heuristics with stated confidence; some findings may be intentional in context.",
    "Time-complexity deductions use static estimates, not measurements, and some quadratic algorithms are "
    "unavoidable.",
    "The maintainability index is an empirical formula calibrated on other codebases.",
    "AI-style pattern assessment is never part of this score.",
]

assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9


def size_factor(code_lines: int) -> float:
    """Dampens per-finding deductions for larger files so scores reflect density, not raw counts."""
    return max(1.0, math.sqrt(code_lines / 100))


def finding_points(finding: Finding, code_lines: int) -> float:
    """Points one finding deducts from its dimension."""
    return SEVERITY_POINTS[finding.severity] * finding.confidence / size_factor(code_lines)


def score(findings: list[Finding], metrics: FileMetrics, source: str, *,
          extra_limitations: list[str] | None = None) -> QualityScore:
    factor = size_factor(metrics.code_lines)
    deductions: dict[Dimension, list[Deduction]] = {d: [] for d in WEIGHTS}

    for f in findings:
        points = finding_points(f, metrics.code_lines)
        deductions[f.dimension].append(
            Deduction(f.dimension, points, f"{f.rule_id} line {f.location.line}: {f.message}", f.rule_id,
                      line=f.location.line)
        )

    for d in _metric_deductions(metrics, source, factor):
        deductions[d.dimension].append(d)

    dimensions = [
        DimensionScore(
            dimension=dim,
            score=max(0.0, 100.0 - sum(d.points for d in deductions[dim])),
            weight=weight,
            deductions=deductions[dim],
        )
        for dim, weight in WEIGHTS.items()
    ]
    dimension_average = sum(d.score * d.weight for d in dimensions)
    density = issue_density(findings, metrics.code_lines)
    return QualityScore(overall=min(dimension_average, max(0.0, 100.0 - density)), dimensions=dimensions,
                        formula=FORMULA, limitations=[*LIMITATIONS, *(extra_limitations or [])],
                        dimension_average=dimension_average, issue_density=density)


def issue_density(findings: list[Finding], code_lines: int) -> float:
    """Finding points per 100 code lines (files under 100 lines count as 100): severity_points × confidence,
    summed over every finding whatever its dimension."""
    total = sum(SEVERITY_POINTS[f.severity] * f.confidence for f in findings)
    return total * 100.0 / max(100, code_lines)


def _metric_deductions(metrics: FileMetrics, source: str, factor: float) -> list[Deduction]:
    out: list[Deduction] = []

    if metrics.function_count and metrics.average_cyclomatic_complexity > AVG_COMPLEXITY_TARGET:
        excess = metrics.average_cyclomatic_complexity - AVG_COMPLEXITY_TARGET
        out.append(Deduction(
            Dimension.COMPLEXITY, min(40.0, excess * 4),
            f"average cyclomatic complexity {metrics.average_cyclomatic_complexity:.1f} exceeds "
            f"{AVG_COMPLEXITY_TARGET:.0f}", "metric:average_cyclomatic_complexity",
        ))

    # Function-level MI is used when available because file-level MI falls with file length alone.
    mi = metrics.average_function_maintainability
    label = "average function maintainability index"
    if mi is None:
        mi, label = metrics.maintainability_index, "maintainability index"
    if mi < MI_TARGET:
        out.append(Deduction(
            Dimension.MAINTAINABILITY, min(60.0, (MI_TARGET - mi) * 1.5),
            f"{label} {mi:.1f} is below {MI_TARGET:.0f}", "metric:maintainability_index",
        ))

    long_lines = sum(1 for line in source.splitlines() if len(line) > LONG_LINE)
    if long_lines:
        out.append(Deduction(
            Dimension.READABILITY, min(15.0, long_lines / factor),
            f"{long_lines} line(s) longer than {LONG_LINE} characters", "metric:long_lines",
        ))

    for fn in metrics.functions:
        estimate = fn.time_complexity
        if estimate.kind is not ValueKind.ESTIMATED or not estimate.notation:
            continue
        degree = _polynomial_degree(estimate.notation)
        if degree >= 2:
            out.append(Deduction(
                Dimension.EFFICIENCY, 4.0 * (degree - 1) / factor,
                f"`{fn.qualified_name}` is estimated at {estimate.notation} (static estimate, not measured)",
                "metric:time_complexity",
            ))
    return out


def _polynomial_degree(notation: str) -> int:
    match = re.search(r"n\^(\d+)", notation)
    if match:
        return int(match.group(1))
    return 1 if re.search(r"\bn\b", notation) else 0
