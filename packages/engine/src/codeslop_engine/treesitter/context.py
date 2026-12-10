"""The context every Tree-sitter-based rule receives (the counterpart of ``rules.base.RuleContext``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config import EngineConfig
from ..models import Finding, Location, Severity
from ..rules.base import RuleSpec
from .metrics import TsFunction
from .nodes import Node, end_line_of, is_descendant, line_of, location_of, snippet, walk


@dataclass
class TreeRuleContext:
    tree: Any  # tree_sitter.Tree
    source: str
    config: EngineConfig
    language: str
    functions: list[TsFunction]
    filename: str | None = None
    lines: list[str] = field(init=False)

    def __post_init__(self) -> None:
        self.lines = self.source.splitlines()

    @property
    def root(self) -> Node:
        return self.tree.root_node

    def nodes(self) -> list[Node]:
        return list(walk(self.root))

    def enclosing_symbol(self, node: Node) -> str | None:
        best = None
        line = line_of(node)
        for info in self.functions:
            if line_of(info.node) <= line <= end_line_of(info.node) and is_descendant(node, info.node):
                best = info.qualified_name  # later entries are nested deeper
        return best

    def snippet(self, node: Node, max_lines: int = 3) -> str:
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
            location=location_of(node),
            evidence=evidence if evidence is not None else self.snippet(node),
            confidence=confidence,
            suggestion=suggestion,
            symbol=symbol if symbol is not None else self.enclosing_symbol(node),
        )
