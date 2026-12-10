"""Metrics engine: size, structure, complexity and maintainability indicators."""

from __future__ import annotations

import ast
import io
import math
import tokenize

from .astutil import cyclomatic_complexity, iter_functions, location_of, max_nesting_depth
from .complexity import ComplexityEstimator
from .models import FileMetrics, FunctionMetrics


def compute_metrics(tree: ast.Module, source: str) -> FileMetrics:
    total, code_line_numbers, comments, blank = _line_numbers(source)
    code = len(code_line_numbers)
    estimator = ComplexityEstimator(tree)

    functions: list[FunctionMetrics] = []
    for info in iter_functions(tree):
        node = info.node
        time_c, space_c = estimator.estimate(node, info.class_name)
        args = node.args
        cc = cyclomatic_complexity(node)
        sloc = _code_lines_in(node, code_line_numbers)
        functions.append(
            FunctionMetrics(
                name=node.name,
                qualified_name=info.qualified_name,
                location=location_of(node),
                lines=(node.end_lineno or node.lineno) - node.lineno + 1,
                cyclomatic_complexity=cc,
                max_nesting_depth=max_nesting_depth(node.body),
                parameters=len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
                + (args.vararg is not None) + (args.kwarg is not None),
                maintainability_index=maintainability_index(halstead_volume(node), cc, sloc),
                time_complexity=time_c,
                space_complexity=space_c,
            )
        )

    complexities = [f.cyclomatic_complexity for f in functions]
    module_cc = cyclomatic_complexity(tree)
    total_cc = module_cc - 1 + sum(complexities) if complexities else module_cc
    volume = halstead_volume(tree)

    return FileMetrics(
        total_lines=total,
        code_lines=code,
        comment_lines=comments,
        blank_lines=blank,
        function_count=len(functions),
        class_count=sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree)),
        max_nesting_depth=max_nesting_depth_all(tree),
        average_cyclomatic_complexity=(sum(complexities) / len(complexities)) if complexities else float(module_cc),
        max_cyclomatic_complexity=max(complexities, default=module_cc),
        halstead_volume=volume,
        maintainability_index=maintainability_index(volume, total_cc, code),
        average_function_maintainability=(
            sum(f.maintainability_index for f in functions) / len(functions) if functions else None
        ),
        functions=functions,
    )


def count_lines(source: str) -> tuple[int, int, int, int]:
    """Return (total, code, comment-only, blank) line counts using the tokenizer."""
    total, code, comments, blank = _line_numbers(source)
    return total, len(code), comments, blank


def _code_lines_in(node: ast.AST, code_lines: set[int]) -> int:
    end = getattr(node, "end_lineno", None) or node.lineno
    return sum(1 for n in range(node.lineno, end + 1) if n in code_lines)


def _line_numbers(source: str) -> tuple[int, set[int], int, int]:
    lines = source.splitlines()
    total = len(lines)
    blank = sum(1 for line in lines if not line.strip())
    code_lines: set[int] = set()
    comment_lines: set[int] = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT:
                comment_lines.add(tok.start[0])
            elif tok.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
                                  tokenize.ENDMARKER, tokenize.ENCODING):
                code_lines.update(range(tok.start[0], tok.end[0] + 1))
    except (tokenize.TokenError, SyntaxError):
        # Only reached for sources that parsed with ast but confuse tokenize; fall back to a simple split.
        code_lines = {i for i, line in enumerate(lines, 1) if line.strip() and not line.strip().startswith("#")}
        comment_lines = {i for i, line in enumerate(lines, 1) if line.strip().startswith("#")}
    return total, code_lines, len(comment_lines - code_lines), blank


def max_nesting_depth_all(tree: ast.Module) -> int:
    depths = [max_nesting_depth(tree.body)]
    depths += [max_nesting_depth(info.node.body) for info in iter_functions(tree)]
    return max(depths)


def halstead_volume(tree: ast.AST) -> float:
    """Halstead volume V = N * log2(η) over AST operators and operands."""
    operators: list[str] = []
    operands: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.BinOp, ast.AugAssign, ast.UnaryOp)):
            operators.append(type(node.op).__name__)
        elif isinstance(node, ast.BoolOp):
            operators.extend([type(node.op).__name__] * (len(node.values) - 1))
        elif isinstance(node, ast.Compare):
            operators.extend(type(op).__name__ for op in node.ops)
        elif isinstance(node, ast.Name):
            operands.append(node.id)
        elif isinstance(node, ast.Constant):
            operands.append(repr(node.value))
    vocabulary = len(set(operators)) + len(set(operands))
    length = len(operators) + len(operands)
    if vocabulary < 2:
        return 0.0
    return length * math.log2(vocabulary)


def maintainability_index(volume: float, complexity: int, sloc: int) -> float:
    """Maintainability index on a 0–100 scale (the variant used by Visual Studio and Radon).

    MI = max(0, (171 − 5.2·ln(V) − 0.23·CC − 16.2·ln(SLOC)) · 100 / 171)
    """
    if sloc == 0:
        return 100.0
    raw = 171 - 5.2 * math.log(max(volume, 1)) - 0.23 * complexity - 16.2 * math.log(sloc)
    return max(0.0, min(100.0, raw * 100 / 171))
