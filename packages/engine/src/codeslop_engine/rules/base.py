"""Rule registry and the context every rule receives."""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

from ..astutil import FunctionInfo, iter_functions, location_of, snippet
from ..config import EngineConfig
from ..models import Dimension, Finding, Severity


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    name: str
    dimension: Dimension
    description: str
    rationale: str = ""  # why it matters; shown by `--explain` and the web report


@dataclass
class RuleContext:
    tree: ast.Module
    source: str
    config: EngineConfig
    lines: list[str] = field(init=False)
    functions: list[FunctionInfo] = field(init=False)
    _parents: dict[int, ast.AST] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.lines = self.source.splitlines()
        self.functions = list(iter_functions(self.tree))
        self._parents = {}
        for parent in ast.walk(self.tree):
            for child in ast.iter_child_nodes(parent):
                self._parents[id(child)] = parent

    def parent(self, node: ast.AST) -> ast.AST | None:
        return self._parents.get(id(node))

    def ancestors(self, node: ast.AST) -> Iterator[ast.AST]:
        current = self.parent(node)
        while current is not None:
            yield current
            current = self.parent(current)

    def enclosing_symbol(self, node: ast.AST) -> str | None:
        best = None
        for info in self.functions:
            fn = info.node
            if fn.lineno <= getattr(node, "lineno", 0) <= (fn.end_lineno or fn.lineno):
                best = info.qualified_name  # later entries are nested deeper
        return best

    def snippet(self, node: ast.AST, max_lines: int = 3) -> str:
        return snippet(self.lines, node, max_lines)

    def finding(
        self,
        spec: RuleSpec,
        node: ast.AST,
        *,
        severity: Severity,
        message: str,
        suggestion: str,
        confidence: float,
        evidence: str | None = None,
        symbol: str | None = None,
    ) -> Finding:
        return Finding(
            rule_id=spec.rule_id,
            name=spec.name,
            severity=severity,
            dimension=spec.dimension,
            message=message,
            location=location_of(node),
            evidence=evidence if evidence is not None else self.snippet(node),
            confidence=confidence,
            suggestion=suggestion,
            symbol=symbol if symbol is not None else self.enclosing_symbol(node),
        )


CheckFn = Callable[[RuleContext], Iterable[Finding]]
REGISTRY: list[tuple[RuleSpec, CheckFn]] = []


def rule(
    rule_id: str, name: str, dimension: Dimension, description: str, *, rationale: str = ""
) -> Callable[[Callable], CheckFn]:
    """Register a rule. The decorated function receives ``(ctx, spec)``."""
    spec = RuleSpec(rule_id, name, dimension, description, rationale)

    def decorator(fn: Callable[[RuleContext, RuleSpec], Iterable[Finding]]) -> CheckFn:
        def check(ctx: RuleContext) -> Iterable[Finding]:
            return fn(ctx, spec)

        check.spec = spec  # type: ignore[attr-defined]
        REGISTRY.append((spec, check))
        return check

    return decorator
