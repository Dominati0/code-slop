"""File and function metrics for Tree-sitter languages, with the same definitions and formulas as Python."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any, Protocol

from ..metrics import maintainability_index
from ..models import ComplexityEstimate, FileMetrics, FunctionMetrics
from .nodes import Node, end_line_of, line_of, location_of, text, walk


@dataclass(frozen=True)
class TsFunction:
    """A function as the metrics and rules see it: its node, display names and owning class."""

    node: Node
    name: str
    qualified_name: str
    class_name: str | None


class Estimator(Protocol):
    def estimate(self, info: TsFunction) -> tuple[ComplexityEstimate, ComplexityEstimate]: ...


@dataclass(frozen=True)
class Dialect:
    """What the shared metrics need to know about one language family."""

    iter_functions: Callable[[Node], Iterator[TsFunction]]
    body_of: Callable[[Node], Node | None]
    parameters: Callable[[Node], list[Node]]
    cyclomatic_complexity: Callable[[Node], int]
    max_nesting_depth: Callable[[Node], int]
    class_types: frozenset[str]
    comment_types: frozenset[str]
    halstead_operators: frozenset[str]
    halstead_operands: frozenset[str]
    estimator: Callable[[Node], Estimator]


def compute_metrics(tree: Any, source: str, dialect: Dialect) -> FileMetrics:
    root = tree.root_node
    total, code_rows, comments, blank = line_counts(root, source, dialect.comment_types)
    estimator = dialect.estimator(root)

    functions: list[FunctionMetrics] = []
    for info in dialect.iter_functions(root):
        node = info.node
        body = dialect.body_of(node)
        cc = dialect.cyclomatic_complexity(node)
        start, end = line_of(node), end_line_of(node)
        sloc = sum(1 for n in range(start, end + 1) if n in code_rows)
        time_c, space_c = estimator.estimate(info)
        functions.append(FunctionMetrics(
            name=info.name,
            qualified_name=info.qualified_name,
            location=location_of(node),
            lines=end - start + 1,
            cyclomatic_complexity=cc,
            max_nesting_depth=dialect.max_nesting_depth(body) if body is not None else 0,
            parameters=len(dialect.parameters(node)),
            maintainability_index=maintainability_index(halstead_volume(node, dialect), cc, sloc),
            time_complexity=time_c,
            space_complexity=space_c,
        ))

    complexities = [f.cyclomatic_complexity for f in functions]
    module_cc = dialect.cyclomatic_complexity(root)
    total_cc = module_cc - 1 + sum(complexities) if complexities else module_cc
    volume = halstead_volume(root, dialect)
    code = len(code_rows)
    depths = [dialect.max_nesting_depth(root), *(f.max_nesting_depth for f in functions)]

    return FileMetrics(
        total_lines=total,
        code_lines=code,
        comment_lines=comments,
        blank_lines=blank,
        function_count=len(functions),
        class_count=sum(1 for n in walk(root) if n.type in dialect.class_types and _has_body(n)),
        max_nesting_depth=max(depths),
        average_cyclomatic_complexity=(sum(complexities) / len(complexities)) if complexities else float(module_cc),
        max_cyclomatic_complexity=max(complexities, default=module_cc),
        halstead_volume=volume,
        maintainability_index=maintainability_index(volume, total_cc, code),
        average_function_maintainability=(
            sum(f.maintainability_index for f in functions) / len(functions) if functions else None
        ),
        functions=functions,
    )


def _has_body(node: Node) -> bool:
    """`struct S;` / `class C;` forward declarations are not classes being defined; a Go `type_spec` counts
    when it defines a struct."""
    if node.type == "type_spec":
        type_node = node.child_by_field_name("type")
        return type_node is not None and type_node.type == "struct_type"
    return node.child_by_field_name("body") is not None


def line_counts(root: Node, source: str, comment_types: Iterable[str]) -> tuple[int, set[int], int, int]:
    """(total, 1-based code line numbers, comment-only lines, blank lines), from the token leaves."""
    lines = source.splitlines()
    blank = sum(1 for line in lines if not line.strip())
    code_rows: set[int] = set()
    comment_rows: set[int] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in comment_types:
            comment_rows.update(range(node.start_point[0] + 1, node.end_point[0] + 2))
        elif node.child_count == 0:
            if node.end_byte > node.start_byte:
                code_rows.update(range(node.start_point[0] + 1, node.end_point[0] + 2))
        else:
            stack.extend(node.children)
    return len(lines), code_rows, len(comment_rows - code_rows), blank


def halstead_volume(node: Node, dialect: Dialect) -> float:
    """Halstead volume V = N · log2(η), counting operators and operands as the Python metric does."""
    operators: list[str] = []
    operands: list[str] = []
    for child in walk(node):
        if child.type in dialect.halstead_operators:
            op = child.child_by_field_name("operator")
            operators.append(text(op) if op is not None
                             else next((text(c) for c in child.children if not c.is_named), "?"))
        elif child.type in dialect.halstead_operands:
            operands.append(text(child))
    vocabulary = len(set(operators)) + len(set(operands))
    length = len(operators) + len(operands)
    if vocabulary < 2:
        return 0.0
    return length * math.log2(vocabulary)
