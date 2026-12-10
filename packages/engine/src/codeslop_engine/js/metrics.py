"""Metrics for JavaScript / TypeScript, using the same definitions and formulas as the Python metrics.

Big-O estimation is not implemented for these languages yet, so every function's time and space
complexity is reported as unknown with that reason, never guessed.
"""

from __future__ import annotations

import math

from ..metrics import maintainability_index
from ..models import ComplexityEstimate, FileMetrics, FunctionMetrics, ValueKind
from . import syntax
from .syntax import Node

NO_BIG_O = ("Big-O estimation is implemented for Python only so far; JavaScript and TypeScript functions are "
            "reported as unknown rather than guessed.")
_UNKNOWN = ComplexityEstimate(kind=ValueKind.UNKNOWN, notation=None, reasons=[NO_BIG_O])

_HALSTEAD_OPERATOR_NODES = {"binary_expression", "unary_expression", "update_expression",
                            "augmented_assignment_expression"}
_HALSTEAD_OPERAND_NODES = {"identifier", "shorthand_property_identifier", "number", "string",
                           "true", "false", "null", "undefined", "regex"}


def compute_metrics(tree, source: str) -> FileMetrics:
    root = tree.root_node
    total, code_rows, comments, blank = line_counts(root, source)

    functions: list[FunctionMetrics] = []
    for info in syntax.iter_functions(root):
        node = info.node
        body = syntax.body_of(node)
        cc = syntax.cyclomatic_complexity(node)
        start, end = syntax.line_of(node), syntax.end_line_of(node)
        sloc = sum(1 for n in range(start, end + 1) if n in code_rows)
        functions.append(FunctionMetrics(
            name=info.name,
            qualified_name=info.qualified_name,
            location=syntax.location_of(node),
            lines=end - start + 1,
            cyclomatic_complexity=cc,
            max_nesting_depth=syntax.max_nesting_depth(body) if body is not None else 0,
            parameters=len(syntax.parameters(node)),
            maintainability_index=maintainability_index(halstead_volume(node), cc, sloc),
            time_complexity=_UNKNOWN,
            space_complexity=_UNKNOWN,
        ))

    complexities = [f.cyclomatic_complexity for f in functions]
    module_cc = syntax.cyclomatic_complexity(root)
    total_cc = module_cc - 1 + sum(complexities) if complexities else module_cc
    volume = halstead_volume(root)
    code = len(code_rows)
    depths = [syntax.max_nesting_depth(root), *(f.max_nesting_depth for f in functions)]

    return FileMetrics(
        total_lines=total,
        code_lines=code,
        comment_lines=comments,
        blank_lines=blank,
        function_count=len(functions),
        class_count=sum(1 for n in syntax.walk(root) if n.type in syntax.CLASS_TYPES),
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


def line_counts(root: Node, source: str) -> tuple[int, set[int], int, int]:
    """(total, 1-based code line numbers, comment-only lines, blank lines), from the token leaves."""
    lines = source.splitlines()
    blank = sum(1 for line in lines if not line.strip())
    code_rows: set[int] = set()
    comment_rows: set[int] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in {"comment", "html_comment"}:
            comment_rows.update(range(node.start_point[0] + 1, node.end_point[0] + 2))
        elif node.child_count == 0:
            if node.end_byte > node.start_byte:
                code_rows.update(range(node.start_point[0] + 1, node.end_point[0] + 2))
        else:
            stack.extend(node.children)
    return len(lines), code_rows, len(comment_rows - code_rows), blank


def halstead_volume(node: Node) -> float:
    """Halstead volume V = N · log2(η), counting operators and operands as the Python metric does."""
    operators: list[str] = []
    operands: list[str] = []
    for child in syntax.walk(node):
        if child.type in _HALSTEAD_OPERATOR_NODES:
            op = syntax.operator(child) or next((syntax.text(c) for c in child.children if not c.is_named), "?")
            operators.append(op)
        elif child.type in _HALSTEAD_OPERAND_NODES:
            operands.append(syntax.text(child))
    vocabulary = len(set(operators)) + len(set(operands))
    length = len(operators) + len(operands)
    if vocabulary < 2:
        return 0.0
    return length * math.log2(vocabulary)
