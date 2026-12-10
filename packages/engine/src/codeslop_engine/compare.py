"""Original-versus-proposed comparison: static validation, diff and metric deltas.

Used by the Optimization Lab for any proposed code, whether a person or an AI
model wrote it. Everything here is static. Behavioural equivalence is never
claimed: that needs tests or the benchmark sandbox.
"""

from __future__ import annotations

import ast
import difflib
from collections import Counter
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from .analyzer import analyze
from .config import EngineConfig
from .models import AnalysisReport, _jsonable
from .parser import UnsupportedLanguageError, detect_language


class ValidationStatus(StrEnum):
    INVALID_SYNTAX = "invalid_syntax"  # the proposal does not parse
    INTERFACE_CHANGED = "interface_changed"  # public functions/classes or signatures differ
    STATIC_CHECKS_PASSED = "static_checks_passed"  # parses and keeps the public interface


@dataclass(frozen=True)
class DiffLine:
    kind: str  # "equal" | "removed" | "added"
    text: str
    original_line: int | None
    proposed_line: int | None


@dataclass(frozen=True)
class FunctionDelta:
    qualified_name: str
    cyclomatic_before: int | None
    cyclomatic_after: int | None
    time_before: str | None  # notation, or "unknown"; None when the function does not exist on that side
    time_after: str | None
    space_before: str | None
    space_after: str | None


@dataclass(frozen=True)
class Validation:
    status: ValidationStatus
    parses: bool
    interface_preserved: bool
    interface_changes: list[str]
    behavior_verified: bool  # always False here: static analysis cannot prove equivalence
    notes: list[str]


@dataclass(frozen=True)
class Comparison:
    original: AnalysisReport
    proposed: AnalysisReport
    validation: Validation
    diff: list[DiffLine]
    lines_added: int
    lines_removed: int
    score_delta: float | None
    dimension_deltas: dict[str, float]
    findings_resolved: dict[str, int]  # rule id -> how many fewer
    findings_introduced: dict[str, int]  # rule id -> how many more
    functions: list[FunctionDelta] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["original"] = self.original.to_dict()
        data["proposed"] = self.proposed.to_dict()
        return _jsonable(data)


def compare(original: str, proposed: str, *, filename: str | None = None,
            config: EngineConfig | None = None) -> Comparison:
    """Python only for now: the interface check reads Python signatures. Raises ``UnsupportedLanguageError``
    when ``filename`` names another language."""
    language = detect_language(filename) if filename else "python"
    if language not in ("python", "unknown"):
        raise UnsupportedLanguageError(f"Comparison supports Python only for now (got '{language}').")
    before = analyze(original, filename=filename, language="python", config=config)
    after = analyze(proposed, filename=filename, language="python", config=config)
    diff, added, removed = _diff(original, proposed)
    validation = _validate(original, proposed, after)

    score_delta = None
    dimension_deltas: dict[str, float] = {}
    if before.score and after.score:
        score_delta = after.score.overall - before.score.overall
        after_dims = {d.dimension.value: d.score for d in after.score.dimensions}
        dimension_deltas = {d.dimension.value: after_dims[d.dimension.value] - d.score for d in before.score.dimensions}

    counts_before = Counter(f.rule_id for f in before.findings)
    counts_after = Counter(f.rule_id for f in after.findings) if after.parsed else Counter()
    resolved = dict(sorted((counts_before - counts_after).items())) if after.parsed else {}
    introduced = dict(sorted((counts_after - counts_before).items()))

    return Comparison(
        original=before,
        proposed=after,
        validation=validation,
        diff=diff,
        lines_added=added,
        lines_removed=removed,
        score_delta=score_delta,
        dimension_deltas=dimension_deltas,
        findings_resolved=resolved,
        findings_introduced=introduced,
        functions=_function_deltas(before, after),
    )


def _diff(original: str, proposed: str) -> tuple[list[DiffLine], int, int]:
    a, b = original.splitlines(), proposed.splitlines()
    out: list[DiffLine] = []
    added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [DiffLine("equal", a[i], i + 1, j1 + (i - i1) + 1) for i in range(i1, i2)]
            continue
        out += [DiffLine("removed", a[i], i + 1, None) for i in range(i1, i2)]
        out += [DiffLine("added", b[j], None, j + 1) for j in range(j1, j2)]
        removed += i2 - i1
        added += j2 - j1
    return out, added, removed


def _validate(original: str, proposed: str, after: AnalysisReport) -> Validation:
    notes = ["Behaviour is not verified by static analysis. Review the change, run your tests, "
             "or benchmark it before relying on it."]
    if not after.parsed:
        err = after.syntax_error
        where = f" on line {err.line}" if err and err.line else ""
        return Validation(ValidationStatus.INVALID_SYNTAX, False, False, [], False,
                          [f"The proposed code does not parse{where}: {err.message if err else 'syntax error'}."])
    try:
        before_api = _public_interface(ast.parse(original))
    except SyntaxError:
        before_api = {}
    after_api = _public_interface(ast.parse(proposed))
    changes = []
    for name in sorted(before_api.keys() - after_api.keys()):
        changes.append(f"removed `{name}`")
    for name in sorted(after_api.keys() - before_api.keys()):
        changes.append(f"added `{name}`")
    for name in sorted(before_api.keys() & after_api.keys()):
        if before_api[name] != after_api[name]:
            changes.append(f"`{name}` signature changed: ({before_api[name]}) → ({after_api[name]})")
    status = ValidationStatus.INTERFACE_CHANGED if changes else ValidationStatus.STATIC_CHECKS_PASSED
    return Validation(status, True, not changes, changes, False, notes)


def _public_interface(tree: ast.Module) -> dict[str, str]:
    """Top-level public functions and classes (with public methods) mapped to their parameter lists."""
    api: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            api[node.name] = ast.unparse(node.args)
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            api[node.name] = "class"
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    not item.name.startswith("_") or item.name == "__init__"
                ):
                    api[f"{node.name}.{item.name}"] = ast.unparse(item.args)
    return api


def _function_deltas(before: AnalysisReport, after: AnalysisReport) -> list[FunctionDelta]:
    b = {f.qualified_name: f for f in before.metrics.functions} if before.metrics else {}
    a = {f.qualified_name: f for f in after.metrics.functions} if after.metrics else {}

    def label(est) -> str:
        return est.notation if est.notation else "unknown"

    deltas = []
    for name in list(dict.fromkeys([*b, *a])):
        fb, fa = b.get(name), a.get(name)
        deltas.append(FunctionDelta(
            qualified_name=name,
            cyclomatic_before=fb.cyclomatic_complexity if fb else None,
            cyclomatic_after=fa.cyclomatic_complexity if fa else None,
            time_before=label(fb.time_complexity) if fb else None,
            time_after=label(fa.time_complexity) if fa else None,
            space_before=label(fb.space_complexity) if fb else None,
            space_after=label(fa.space_complexity) if fa else None,
        ))
    return deltas
