"""The context every JavaScript / TypeScript rule receives (the counterpart of ``rules.base.RuleContext``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config import EngineConfig
from ..models import Finding, Severity
from ..rules.base import RuleSpec
from . import syntax
from .syntax import JsFunction, Node


@dataclass
class JsRuleContext:
    tree: Any  # tree_sitter.Tree
    source: str
    config: EngineConfig
    language: str
    lines: list[str] = field(init=False)
    functions: list[JsFunction] = field(init=False)

    def __post_init__(self) -> None:
        self.lines = self.source.splitlines()
        self.functions = list(syntax.iter_functions(self.root))

    @property
    def root(self) -> Node:
        return self.tree.root_node

    def nodes(self) -> list[Node]:
        return list(syntax.walk(self.root))

    def enclosing_symbol(self, node: Node) -> str | None:
        best = None
        line = syntax.line_of(node)
        for info in self.functions:
            if syntax.line_of(info.node) <= line <= syntax.end_line_of(info.node) \
                    and syntax.is_descendant(node, info.node):
                best = info.qualified_name  # later entries are nested deeper
        return best

    def snippet(self, node: Node, max_lines: int = 3) -> str:
        return syntax.snippet(self.lines, node, max_lines)

    def finding(
        self,
        spec: RuleSpec,
        node: Node,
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
            location=syntax.location_of(node),
            evidence=evidence if evidence is not None else self.snippet(node),
            confidence=confidence,
            suggestion=suggestion,
            symbol=symbol if symbol is not None else self.enclosing_symbol(node),
        )
