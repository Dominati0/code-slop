"""Data model shared by every Code Slop interface.

The engine deliberately uses standard-library dataclasses instead of a
validation library so it has zero runtime dependencies. Interfaces (CLI, API)
serialise reports with :meth:`AnalysisReport.to_dict`, which guarantees that
both produce the same JSON shape.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum, StrEnum
from typing import Any

SCHEMA_VERSION = "1"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Dimension(StrEnum):
    """The seven quality dimensions. See docs/scoring.md."""

    EFFICIENCY = "efficiency"
    COMPLEXITY = "complexity"
    REDUNDANCY = "redundancy"
    READABILITY = "readability"
    MAINTAINABILITY = "maintainability"
    SIMPLICITY = "simplicity"
    RELIABILITY = "reliability"


class ValueKind(StrEnum):
    """How a metric value was obtained. Never blur these together."""

    MEASURED = "measured"  # counted directly from the source
    ESTIMATED = "estimated"  # derived with a documented assumption
    UNKNOWN = "unknown"  # static evidence is insufficient


@dataclass(frozen=True)
class Location:
    line: int
    column: int
    end_line: int | None = None
    end_column: int | None = None


@dataclass(frozen=True)
class Finding:
    rule_id: str
    name: str
    severity: Severity
    dimension: Dimension
    message: str
    location: Location
    evidence: str
    confidence: float  # 0.0 – 1.0
    suggestion: str
    symbol: str | None = None  # enclosing function/class, if any


@dataclass(frozen=True)
class SyntaxErrorInfo:
    message: str
    line: int | None
    column: int | None
    text: str | None = None


@dataclass(frozen=True)
class ComplexityEstimate:
    kind: ValueKind
    notation: str | None  # e.g. "O(n^2)"; None when unknown
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FunctionMetrics:
    name: str
    qualified_name: str
    location: Location
    lines: int
    cyclomatic_complexity: int
    max_nesting_depth: int
    parameters: int
    maintainability_index: float  # 0–100, ESTIMATED
    time_complexity: ComplexityEstimate
    space_complexity: ComplexityEstimate


@dataclass(frozen=True)
class FileMetrics:
    total_lines: int
    code_lines: int
    comment_lines: int
    blank_lines: int
    function_count: int
    class_count: int
    max_nesting_depth: int
    average_cyclomatic_complexity: float
    max_cyclomatic_complexity: int
    halstead_volume: float
    maintainability_index: float  # 0–100, ESTIMATED (see docs/scoring.md)
    average_function_maintainability: float | None
    functions: list[FunctionMetrics] = field(default_factory=list)


@dataclass(frozen=True)
class Deduction:
    dimension: Dimension
    points: float
    reason: str
    source: str  # rule id or metric name that justifies the deduction
    line: int | None = None  # source line of the finding, for rule deductions


@dataclass(frozen=True)
class DimensionScore:
    dimension: Dimension
    score: float
    weight: float
    deductions: list[Deduction] = field(default_factory=list)


@dataclass(frozen=True)
class QualityScore:
    overall: float  # min(dimension_average, 100 − issue_density), floored at 0
    dimensions: list[DimensionScore]
    formula: str
    limitations: list[str]
    dimension_average: float = 100.0  # Σ weight × dimension score
    issue_density: float = 0.0  # finding points (severity × confidence) per 100 code lines, all dimensions


@dataclass(frozen=True)
class Strength:
    """A good practice the code verifiably follows, at a specific place (see docs/strengths.md).

    Strengths are reported next to findings so a reader sees what is already right, but they never change
    the quality score: the score only measures what is wrong, and a strength is not allowed to cancel a
    finding out.
    """

    check_id: str  # GPxxx
    name: str
    message: str
    location: Location
    evidence: str
    symbol: str | None = None  # enclosing function, if any


@dataclass(frozen=True)
class StyleSignal:
    """One stylistic pattern often seen in generated code, with the lines it was read from (docs/ai-style.md)."""

    signal_id: str  # AISxxx, or the id of a rule whose findings double as a signal
    name: str
    message: str
    lines: list[int]


@dataclass(frozen=True)
class StyleAssessment:
    """The AI-style heuristic: uncertain by design, never a claim of authorship, never part of the score."""

    assessment: str  # insufficient_evidence | few_signals | some_signals | many_signals
    signals: list[StyleSignal]
    disclaimer: str


@dataclass(frozen=True)
class AnalysisReport:
    schema_version: str
    engine_version: str
    language: str
    filename: str | None
    parsed: bool
    syntax_error: SyntaxErrorInfo | None
    findings: list[Finding]
    metrics: FileMetrics | None
    score: QualityScore | None
    strengths: list[Strength] = field(default_factory=list)  # never part of the score
    ai_style: StyleAssessment | None = None  # heuristic, never part of the score

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(asdict(self))


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value]
    if isinstance(value, float):
        return round(value, 2)
    return value
