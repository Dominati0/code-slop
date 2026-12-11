"""Rule registry and the context every rule receives."""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from ..astutil import FunctionInfo, iter_functions, location_of, snippet
from ..config import EngineConfig
from ..models import Dimension, Finding, Location, Severity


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
    filename: str | None = None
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

    def finding_at_line(self, spec: RuleSpec, line: int, *, severity: Severity, message: str, suggestion: str,
                        confidence: float, symbol: str | None = None) -> Finding:
        """A finding about a source line rather than a node (e.g. a comment)."""
        evidence = self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""
        return Finding(
            rule_id=spec.rule_id,
            name=spec.name,
            severity=severity,
            dimension=spec.dimension,
            message=message,
            location=Location(line=line, column=1),
            evidence=evidence,
            confidence=confidence,
            suggestion=suggestion,
            symbol=symbol,
        )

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


CheckFn = Callable[[Any], Iterable[Finding]]
#: Every rule's spec, by id, whichever languages implement it.
SPECS: dict[str, RuleSpec] = {}
#: Python implementations, in registration order. Every rule is defined (and has its spec) here first.
REGISTRY: list[tuple[RuleSpec, CheckFn]] = []
#: Implementations per language. A rule may be implemented for several languages under the same id and spec;
#: the check receives that language's context (``RuleContext`` for Python, ``TreeRuleContext`` for the
#: Tree-sitter languages).
IMPLEMENTATIONS: dict[str, list[tuple[RuleSpec, CheckFn]]] = {"python": REGISTRY}


def rule(
    rule_id: str, name: str, dimension: Dimension, description: str, *, rationale: str = ""
) -> Callable[[Callable], CheckFn]:
    """Register a rule. The decorated function receives ``(ctx, spec)``."""
    spec = define(rule_id, name, dimension, description, rationale=rationale)

    def decorator(fn: Callable[[RuleContext, RuleSpec], Iterable[Finding]]) -> CheckFn:
        def check(ctx: RuleContext) -> Iterable[Finding]:
            return fn(ctx, spec)

        check.spec = spec  # type: ignore[attr-defined]
        REGISTRY.append((spec, check))
        return check

    return decorator


def define(rule_id: str, name: str, dimension: Dimension, description: str, *, rationale: str = "") -> RuleSpec:
    """Define a rule without a Python implementation (languages register theirs with :func:`implements`)."""
    if rule_id in SPECS:
        raise ValueError(f"rule {rule_id} is already defined")
    spec = RuleSpec(rule_id, name, dimension, description, rationale)
    SPECS[rule_id] = spec
    return spec


def implements(rule_id: str, *languages: str) -> Callable[[Callable], CheckFn]:
    """Register another language's implementation of an already defined rule. Receives ``(ctx, spec)``."""
    spec = SPECS.get(rule_id)
    if spec is None:
        raise ValueError(f"unknown rule {rule_id}")

    def decorator(fn: Callable[[Any, RuleSpec], Iterable[Finding]]) -> CheckFn:
        def check(ctx: Any) -> Iterable[Finding]:
            return fn(ctx, spec)

        check.spec = spec  # type: ignore[attr-defined]
        for language in languages:
            IMPLEMENTATIONS.setdefault(language, []).append((spec, check))
        return check

    return decorator


def rules_for(language: str) -> list[tuple[RuleSpec, CheckFn]]:
    return IMPLEMENTATIONS.get(language, [])


def rule_languages(rule_id: str) -> list[str]:
    """Languages this installation supports that implement ``rule_id``, in a stable order."""
    from ..parser import SUPPORTED_LANGUAGES

    return [lang for lang in SUPPORTED_LANGUAGES
            if any(s.rule_id == rule_id for s, _ in IMPLEMENTATIONS.get(lang, []))]
